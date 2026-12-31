#!/usr/bin/env python3
"""二十七类句式预筛与统计：句长、段长、指纹、比喻密度、待核对术语。

用法：
    python text_stats.py <文件> [--lang zh|en|auto] [--json] [--light] [--profile readme]

规则定义见 references/pattern_reference.md，本文件只做机械计数。纯标准库。
"""

import argparse
import json
import math
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------- 基础正则

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
WORD_RE = re.compile(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)*")

FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
FORMULA_BLOCK_RE = re.compile(r"\$\$.*?\$\$", re.DOTALL)
FORMULA_BRACKET_RE = re.compile(r"\\\[.*?\\\]", re.DOTALL)
FORMULA_LINE_RE = re.compile(r"^\s*\\\(.*$", re.MULTILINE)
TABLE_LINE_RE = re.compile(r"^\s*\|.*$", re.MULTILINE)
LIST_LINE_RE = re.compile(r"^\s*(?:[-*+]|\d+[.、)])\s+.*$", re.MULTILINE)
HEADING_LINE_RE = re.compile(r"^\s*#{1,6}\s.*$", re.MULTILINE)
BLOCKQUOTE_RE = re.compile(r"^\s*>.*$", re.MULTILINE)

HEADING_LINE_23 = re.compile(r"^(#{2,3})\s+(.+?)\s*$")
HEADING_LINE_16 = re.compile(r"^(#{1,6})\s+(.+?)\s*$")

ZH_SENT_RE = re.compile(r"(?<=[。！？])")
CLOSERS = "」』”’）)】》"

# 英文缩写：句点后不断句
EN_ABBREV = {
    "al", "e.g", "i.e", "cf", "vs", "etc", "resp", "approx", "fig", "figs",
    "eq", "eqs", "sec", "secs", "ref", "refs", "tab", "no", "nos", "vol",
    "vols", "pp", "p", "ch", "chap", "dr", "mr", "mrs", "ms", "prof", "st",
    "inc", "ltd", "corp", "co", "jr", "sr", "ph.d", "u.s", "u.k", "u.n",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct",
    "nov", "dec", "a.m", "p.m", "e.g", "viz", "ca", "est", "min", "max",
}

# ---------------------------------------------------------------- 通行术语初值表
# 命中这两个集合的词不进入第 22 条候选；按领域增补。

EN_ABBREV_STOP = set("""
API HTTP HTTPS HTML CSS JS JSON YAML XML SQL CSV TSV PDF URL URI URI SDK CLI
GUI IDE OS CPU GPU RAM ROM SSD HDD USB LAN WAN TCP UDP IP DNS SSL TLS SSH
FTP SFTP REST GRPC RPC UUID ID UI UX IO AI ML DL NLP CV LLM RAG GPT BERT
LSTM CNN RNN GAN OCR ASR TTS FPS IOU MAP BM25 PCA SVM KNN SGD ADAM EMA BLEU
ROUGE PPL TPU NPU FPGA ASIC ARM AWS GCP K8S CI CD ETL ORM CRUD ACID CAP
RBAC JWT OAUTH CORS CDN VPC SLA SLO SRE KPI OKR ROI PUE UPS HVAC PV CFD MPPT
COP SOC BMS EMS SCADA PID MPC ANN PINN LCOE GHG CO2 VOC NOX SOX IGBT
TODO FIXME NOTE WARNING README LICENSE CHANGELOG MAKEFILE NOTICE SEE ALSO
GB TB MB KB MS NS US MS HZ KHZ MHZ GHZ KW MW GW KV MAH
OK NA NDA TBD TBA RFC ISO IEC IEEE W3C IETF
""".split())

# 中文通行词与标准术语，不构成“新造词”候选。
ZH_GENERIC_TERMS = set("""
可能性 重要性 一致性 可靠性 必要性 有效性 准确性 稳定性 完整性 合理性
可行性 灵活性 适用性 通用性 规范性 严谨性 复杂性 敏感性 鲁棒性 及时性
安全性 可扩展性 可维护性 可解释性 可复现性 均匀性 唯一性 多样性 相似性
相关性 独立性 连续性 离散性 周期性 随机性 确定性 不确定性 显著性 稀缺性
前瞻性 系统性 结构性 语义性 时序性 局部性 全局性 可观测性 可测试性 可移植性
可追溯性 可读性 可用性 可比性 可操作性 可适配性 可控性 可复现性 一致性
优化 量化 标准化 规范化 自动化 模块化 系统化 常态化 可视化 数字化
智能化 规模化 精细化 结构化 语义化 向量化 归一化 轻量化 扁平化 本地化
在线化 平台化 服务化 云化 硬化 软化 活化 老化 简化 细化 深化 强化
效率 概率 温度 速度 密度 强度 力度 精度 灵敏度 复杂度 粒度 尺度
分辨率 覆盖率 命中率 准确率 召回率 错误率 增长率 利用率 吞吐率 转化率
生产力 想象力 注意力 记忆力 理解力 执行力 凝聚力 竞争力 影响力 驱动力
""".split())

# 文档自带的术语表／缩写表／符号表：表内词视为已对全文声明，不逐条判定
GLOSSARY_HEADING_RE = re.compile(
    r"(术语|缩写|缩略|符号表|命名|Glossary|Nomenclature|Abbreviation|Notation|Symbols)",
    re.IGNORECASE)

# 术语首现处邻接的定义标记与出处标记：命中即不再作为候选
DEF_MARK_RE = re.compile(r"(是指|指的是|称为|叫做|定义为|特指|本文术语|简称)")
CITE_MARK_RE = re.compile(r"(\[\d+\]|et al\.|参见|见参考文献|来源[：:]|出处|转引自)")

# “相当于”只在非量级语境计数（后面不紧跟数量词）；“所谓”不计数，仅作人工提示。
METAPHOR_ZH_RE = re.compile(
    r"(就像|如同|好比|仿佛|宛如|犹如|可以理解为|说白了|打个比方|相当于(?!\s*\d))"
)
METAPHOR_EN_RE = re.compile(
    r"(\blike a\b|\bas if\b|\bas though\b|\bimagine\b|"
    r"think of it as|is essentially|akin to|the equivalent of|"
    r"a kind of|loosely speaking)",
    re.IGNORECASE,
)

# ---------------------------------------------------------------- 二十七类预筛
# sections=True 表示该条配额按“节”计，输出按节分布。

CLASS_SPECS = [
    {"no": 1, "name": "对偶句过载", "sections": True,
     "zh": [r"而不是", r"而非", r"与其说[^。！？]{0,20}?不如说"],
     "en": [r"\bnot\b[^.]{0,60}?\bbut\b", r"\brather than\b", r"\binstead of\b"]},
    {"no": 2, "name": "纠正式两句框架", "sections": True, "scope": "paragraph",
     "zh": [r"问题不在于", r"关键不在于", r"不在于[^。！？]{0,30}?而在于"],
     "en": [r"\bIt(?:'s| is) not\b[^.]{0,60}?\.\s*It(?:'s| is)\b"]},
    {"no": 3, "name": "同构句式连排", "sections": True, "detector": "parallel"},
    {"no": 4, "name": "戏剧性节奏", "detector": "drama"},
    {"no": 5, "name": "格言／警句腔", "manual": "需人工判定：可脱离上下文独立成格言的断言句"},
    {"no": 6, "name": "段尾免责句模板化",
     "zh": [r"当然[，,]?这(?:只|仅)是", r"这仅仅是", r"需要指出的是"],
     "en": [r"\bOf course[,]? this is only\b", r"\bThese are [^.]{1,40}, not [^.]+\.\b"]},
    {"no": 7, "name": "直译腔与搭配错误", "manual": "需人工判定：母语者不会这样说的搭配"},
    {"no": 8, "name": "元话语与无意义宣告句", "sections": True,
     "zh": [r"下面(?:分|我们|将)?[^。！？]{0,8}(?:说明|介绍|分析|讨论)",
            r"本(?:段|节|章|文|小节|部分)(?:介绍|说明|讨论|分析|将)",
            r"接下来(?:我们)?(?:介绍|说明|讨论|分析)",
            r"以下(?:分|将)[^。！？]{0,6}(?:说明|介绍|讨论|分析)",
            r"兹介绍", r"需要先行说明的是",
            r"(?:上文|前文|上一?节|作者)补充了", r"(?:下文|下一?节|后文)另有"],
     "en": [r"\bThis section (?:presents|describes|outlines)\b",
            r"\bWe now turn to\b", r"\bIn what follows\b", r"\bBelow we\b",
            r"\bThe following\b",
            r"\bTwo (?:actions|things|steps) follow\b", r"\bhas a separate effect\b"]},
    {"no": 9, "name": "冒号清单句", "detector": "colon_list"},
    {"no": 10, "name": "显式枚举与报数式总括", "detector": "enumeration"},
    {"no": 11, "name": "伪列表与列表滥用", "detector": "lists"},
    {"no": 12, "name": "对无编号材料的序数索引",
     "zh": [r"如上?所述?的?第[一二三四五六七八九十]", r"前面第[一二三四五六七八九十]",
            r"上一?段提到的", r"上述", r"前述"],
     "en": [r"\bthe (?:first|second|third|fourth) (?:\w+ )?above\b",
            r"\bthe above (?:point|section|item|case)\b",
            r"\bthe latter of the two\b"]},
    {"no": 13, "name": "空洞归因",
     "zh": [r"研究表明", r"研究显示", r"有研究(?:指出|表明)", r"专家认为",
            r"业内人士", r"业内普遍", r"众所周知", r"实践证明",
            r"数据(?:表明|显示)(?!\s*(?:[（(]\s*)?(?:见\s*)?(?:表|图|附录|参考文献|来源|\[\d+\]))",
            r"不少人认为", r"学界普遍"],
     "en": [r"\bIt is widely (?:acknowledged|known|accepted|believed)\b",
            r"\bIt is generally (?:accepted|believed)\b",
            r"\bstudies (?:show|suggest|indicate)\b", r"\bExperts agree\b",
            r"\bpractice shows\b", r"\bIt is well known\b",
            r"\bcommonly understood\b", r"\bprevailing view\b"]},
    {"no": 14, "name": "强行升华结尾",
     "zh": [r"这不仅[^。！？]{0,20}更", r"具有深远的?意义", r"为[^。！？]{0,20}奠定了基础",
            r"这仅仅是开始", r"意义重大", r"谱写[^。！？]{0,10}新篇章"],
     "en": [r"\bAs we move into an era of\b", r"\bthis is just the beginning\b",
            r"\blay(?:s|ing)? the foundation for\b"]},
    {"no": 15, "name": "强制上价值与虚假重要性",
     "zh": [r"值得注意的是", r"重要的是", r"需要强调的是", r"需要指出的是",
            r"至关重要", r"不容忽视", r"关键在于", r"尤为重要", r"必须看到"],
     "en": [r"\bIt is (?:important|worth|necessary) (?:to note|noting) that\b",
            r"\bIt should be noted that\b", r"\bIt must be emphasized\b",
            r"\bNotably\b", r"\bImportantly\b", r"\bCritically\b"]},
    {"no": 16, "name": "名词化与名词串堆叠", "per_kilo": True,
     "zh": [r"对[^，。！？；]{1,12}进行[^，。！？；]{0,8}",
            r"进行[^，。！？；]{0,6}(?:处理|操作|工作|分析|优化|管理|评估|研究)",
            r"实现(?:了)?[^，。！？；]{1,10}的[^，。！？；]{0,6}(?:管理|控制|处理|维护)"],
     "en": [r"\b\w{4,}(?:tion|ment|ness|ance|ency|ization|isation)\b",
            r"\bthe \w+ of (?:the )?\w+ of\b"]},
    {"no": 17, "name": "逻辑连接词误用与过载", "per_kilo": True,
     "zh": [r"由此可见", r"可见(?![光度性])", r"这就意味着", r"换言之(?![：:][^。；\n]{8,})",
            r"因此", r"所以", r"于是", r"从而", r"进而"],
     "en": [r"\btherefore\b", r"\bconsequently\b", r"\bthus\b", r"\bhence\b",
            r"\bas a result\b", r"\baccordingly\b", r"\bwhich means that\b"]},
    {"no": 18, "name": "语域不一致",
     "zh": [r"说白了", r"谁懂啊", r"简直", r"一键", r"神级", r"这个强大的",
            r"妥妥的", r"yyds", r"拉满"],
     "en": [r"\bDo we even need this\?", r"\bgame[- ]changer\b"]},
    {"no": 19, "name": "数字、单位与格式不统一", "detector": "format"},
    {"no": 20, "name": "名词串排比复用",
     "zh": [r"(?:[\u4e00-\u9fff]{2,6}、){3,}[\u4e00-\u9fff]{2,6}"],
     "en": [r"(?:\b\w+, ){3,}\w+ (?:and|or) \w+"]},
    {"no": 21, "name": "节奏与段落同构化", "detector": "stats"},
    {"no": 22, "name": "术语来源不可辨识", "detector": "terms"},
    {"no": 23, "name": "现实常识与可行性", "detector": "reality"},
    {"no": 24, "name": "比喻过载与用力过猛", "per_kilo": True,
     "zh": [METAPHOR_ZH_RE.pattern], "en": [METAPHOR_EN_RE.pattern]},
    {"no": 25, "name": "工作流痕迹与来源污染", "detector": "trace", "sections": True},
    {"no": 26, "name": "教学腔", "detector": "register", "sections": True},
    {"no": 27, "name": "校对与版式硬伤",
     "manual": "需人工判定：错别字、拼写、语法、排版、格式、字体逐项过清单"},
]

# 第 10 条：显式枚举与报数式总括。报数式总括只报候选，是否承载必要事实由上下文判定。
_ENUMERATION_ZH = re.compile(r"其一|其二|其三")
_ENUMERATION_EN = re.compile(
    r"\b(?:First|Second|Third),\s|\bFirst,\s[^.]{5,80}\.\s*Second,", re.I)

_ZH_COUNT_NUM = r"(?:[零一二三四五六七八九十百千万两几]|\d+)+"
_ZH_COUNT_MEASURE = r"(?:类|种|项|个|份|张|条|步|组|层|级|页|章|节|部分|方面)"
_COUNT_PATTERNS_ZH = [
    rf"(?<!第)(?<!第 )(?<!\d){_ZH_COUNT_NUM}\s*{_ZH_COUNT_MEASURE}"
    rf"[^，。！？；:：\n]{{0,12}}?(?:分为|分成|分(?=\s*(?:为|成|[零一二三四五六七八九十百千万两几\d]))"
    rf"|各配|组成|构成|包括|包含|涵盖|覆盖|共有|共含|对应)",
    rf"(?:含|含有|包括|包含|涵盖|覆盖|共有|共计|总计|分为|分成)\s*"
    rf"[^，。！？；:：\n]{{0,4}}?(?<!第)(?<!第 )(?<!\d){_ZH_COUNT_NUM}\s*{_ZH_COUNT_MEASURE}",
    rf"(?<!第)(?<!第 )(?<!\d){_ZH_COUNT_NUM}\s*{_ZH_COUNT_MEASURE}"
    rf"[\u4e00-\u9fffA-Za-z0-9_`]{{0,6}}?\s*(?:与|和|及)\s*[^，。！？；:：\n]{{0,4}}?"
    rf"(?<!第)(?<!第 )(?<!\d){_ZH_COUNT_NUM}\s*{_ZH_COUNT_MEASURE}",
    rf"(?<!第)(?<!第 )(?<!\d){_ZH_COUNT_NUM}\s*{_ZH_COUNT_MEASURE}(?:[^，。！？；:：\n]{{0,8}})?[：:]",
]

_EN_COUNT_NUM = (
    r"(?:twenty[- ](?:one|two|three|four|five|six|seven|eight|nine)|thirty|forty|"
    r"fifty|sixty|seventy|eighty|ninety|ten|eleven|twelve|thirteen|fourteen|fifteen|"
    r"sixteen|seventeen|eighteen|nineteen|one|two|three|four|five|six|seven|eight|nine|zero|\d+)")
_EN_COUNT_HEAD = (
    r"(?:classes?|types?|kinds?|groups?|categories?|items?|parts?|sections?|steps?|"
    r"stages?|phases?|points?|ways?|reasons?|things?|tables?|marker types?|markers?|"
    r"rules?|profiles?|headings?|files?|scripts?|pairs?|misses?|checks?|entries?|rows?|"
    r"columns?|fields?|levels?|layers?|modules?|components?|chapters?|pages?|words?|"
    r"sentences?|paragraphs?|examples?)")
_EN_COUNT_PHRASE = (
    rf"(?:the\s+)?{_EN_COUNT_NUM}\s+(?:[a-z][a-z-]*\s+){{0,2}}{_EN_COUNT_HEAD}")
_COUNT_PATTERNS_EN = [
    rf"\b(?:at|in|into|across|from|with)\s+{_EN_COUNT_PHRASE}\b",
    rf"\b(?:has|have|had|contains?|includes?|covers?|uses?|whitelists?|pins?|lists?|"
    rf"comprises?|means?|consists\s+of|comes?\s+in)\s+{_EN_COUNT_PHRASE}\b",
    rf"(?:^|(?<=[.!?])\s*){_EN_COUNT_PHRASE}\b\s*"
    rf"(?::|,\s*each\b|\b(?:are|is|follow|remain|sit|fit|carry|cover|include|in)\b)",
    rf"\b{_EN_COUNT_NUM}\s+of\s+the\s+{_EN_COUNT_NUM}\s+(?:[a-z][a-z-]*\s+){{0,2}}{_EN_COUNT_HEAD}\b",
    rf"\b{_EN_COUNT_PHRASE}\s+(?:and|or)\s+{_EN_COUNT_PHRASE}\b",
]

_COUNT_RES = {
    "zh": tuple(re.compile(p) for p in _COUNT_PATTERNS_ZH),
    "en": tuple(re.compile(p, re.I) for p in _COUNT_PATTERNS_EN),
}


def detect_enumeration(units: list, lang: str) -> dict:
    """第 10 条：序次枚举、角色三分句与报数式总括；同一句只计 1 处。"""
    enum_re = _ENUMERATION_EN if lang == "en" else _ENUMERATION_ZH
    count_res = _COUNT_RES[lang]
    hits = []
    for u in units:
        text = u["text"]
        matches = list(enum_re.finditer(text))
        for rx in count_res:
            matches.extend(rx.finditer(text))
        if not matches:
            continue
        matches.sort(key=lambda m: (m.start(), -(m.end() - m.start())))
        hits.append({"section": u["section"], "paragraph": u["para"],
                     "sentence": u["sent"], "sample": matches[0].group(0)[:60]})
    return {"hits": hits, "count": len(hits)}


# 第 19 条格式层检查：两种变体同时出现才算不统一
FORMAT_VARIANT_PAIRS = [
    ("倍数符号 x／× 混用", re.compile(r"\d\s*[xX]\s"), re.compile(r"\d\s*×\s")),
    ("数字与单位间距不一致", re.compile(r"\d\s+(?:ms|s|sec|min|h|hr|GB|MB|TB|KB)\b"),
     re.compile(r"\d(?:ms|GB|MB|TB|KB)\b")),
    ("单位大小写混用", re.compile(r"\b(?:GB|MB|TB|KB|MS)\b"), re.compile(r"\b(?:gb|mb|tb|kb|ms)\b")),
    ("日期格式混用", re.compile(r"\d{4}-\d{2}-\d{2}"), re.compile(r"\d{4}/\d{2}/\d{2}")),
    ("全角与半角数字混用", re.compile(r"[\uff10-\uff19]"), re.compile(r"\d")),
]

# 第 23 条候选（八类为唯一分类轴；只报候选，判定靠九问与表 6）
REALITY_CHECKS = [
    ("数量", re.compile(r"\d+(?:\.\d+)?\s?(?:ms|s|sec|min|h|hr|GB|TB|MB|KB|%|×|x)\b")),
    ("工具", re.compile(r"\b(?:npm|pip|curl|git|docker|kubectl|apt|brew)\s+\S+")),
    ("步骤", re.compile(r"(首先|然后|接着|最后|First|Then|Next|Finally|Step\s\d)")),
    ("人物", re.compile(r"(?:工程师|评审人|运维|用户|客户|甲方|领导)(?:只|一定|必然|总是|从不)")),
    ("时间", re.compile(r"(?:\d+\s*(?:天|周|个月|小时|分钟)|一周内|三天内|当月)")),
    ("成本", re.compile(r"(?:\d+\s*(?:元|万元|美元)|零成本|免费)")),
    ("引用", re.compile(r"(?:\[\d+\]|et al\.|参考文献)")),
    ("承诺", re.compile(r"(?:任何|所有|每个|绝不|不可能|永远|always|never|无需任何|完全|零成本|无缝|一次成功|必然|一定)")),
]

# 表 9 机械支撑：只出清单与位置，不做判定
IDENTIFIER_RE = re.compile(
    r"\d+(?:\.\d+)?\s*(?:ms|s|GB|TB|MB|KB|%|×)|"
    r"\b[A-Z]{2,6}\b|"
    r"`[^`]+`|"
    r"/[a-z0-9_/.-]+"
)
QUALIFIER_RE = re.compile(
    r"(?:仅|只在|除非|在…条件下|single|only|measured|under the condition)"
)

# ---------------------------------------------------------------- 第 25 条 工作流痕迹
# 六个分项；角色词只给候选，生产/主题由上下文标签区分，只有生产角色计入次数。

TRACE_PATTERNS = [
    ("a", "版本与修改痕迹", re.compile(
        r"(?:\bv\d+(?:\.\d+)?\b|第[一二三四五六七八九十\d]+版|修订说明|"
        r"本次(?:改动|修改|调整)|根据反馈|"
        r"已(?:按|根据)[^，。]{0,8}(?:修改|调整|删除|补充))")),
    ("b", "工作流用语", re.compile(
        r"(本轮|这一轮|上一轮|下一轮|本次处理|阶段\s*[一二三123]|诊断显示|预筛|按裁定|轻量档|修复模式|交付说明)")),
    ("c", "文件引用", re.compile(
        r"(?:[\w\-./\\\u4e00-\u9fa5]+\.(?:md|txt|docx?|pdf|xlsx?|pptx?|json|csv)|"
        r"(?:提示词|原始文档|需求文档|上传的文件|历史版本|上一版))")),
    ("d", "角色称呼", re.compile(
        r"(甲方|乙方|委托方|受托方|代理|助手|评审人员|审稿人|老师|同学|用户|作者)")),
    ("e", "日期与状态标签", re.compile(
        r"(?:\d{4}\s*[-/年]\s*\d{1,2}\s*[-/月]\s*\d{1,2}\s*日?(?:\s*(?:整理|生成|更新|创建|修订))?|"
        r"最后更新于?|生成(?:时间|日期)|"
        r"【(?:初稿|待审|草稿|内部|终稿)】|#(?:草稿|待审|WIP)|\[WIP\])")),
    ("f", "来源声明", re.compile(
        r"(?:根据|基于|依据|参考)[^。，；]{1,20}(?:编写|整理|生成|改写|输出|制作)")),
]

# 角色词的上下文线索：指向文档生产还是指向主题。
# 入表判据：该搭配不可能出现在描述生产过程的句子里；两边都通的（“用户数据”）留给人工。
ROLE_PROD_AFTER = {
    "用户": ("要求", "提供", "指出", "反馈", "提到", "希望", "上传的"),
}
ROLE_PROD_BEFORE = {"用户": ("根据",), "作者": ("本文",)}
ROLE_TOPIC_BEFORE = {
    "用户": ("软件", "系统", "终端", "最终", "普通"),
    "作者": ("被引", "原文", "该文", "文献"),
    "审稿人": ("被引", "作为研究", "调查"),
}
ROLE_TOPIC_AFTER = {
    "用户": ("登录", "点击", "访问", "注册", "使用",
             "行为日志", "画像", "点击流", "会话"),
    "作者": ("提出", "发现", "报告"),
}
# “作者”的生产角色只认两个结构：前缀“本文作者”，以及“作者按／根据…修改|调整|补充|删除”
AUTHOR_PROD_STRUCT = re.compile(r"作者(?:根据|按)[^，。；]{0,12}?(?:修改|调整|补充|删除)")

# 第 25(f) 例外：编号标准视为内容出处。只按结构放行，前缀后必须紧跟编号。
STANDARD_NO_RE = re.compile(
    r"(?:GB/?T?|ISO|IEC|IEEE|RFC|YD/?T?|JB/?T?|DB\d+/?T?|"
    r"T/[A-Z]{2,10}|Q/[A-Z]{2,10}|SL(?:/T)?|DL(?:/T)?|NB(?:/T)?|HB(?:/T)?|"
    r"JJG|JGJ/?T?|CJJ/?T?|CECS|JT(?:/T)?|SH/T|HG/T)\s*\d+")

# 第 25(c) 例外：readme 画像下点名仓库内真实存在的文件，判为内容出处。
SKILL_ROOT = Path(__file__).resolve().parent.parent


def _repo_file_names() -> set:
    if not SKILL_ROOT.is_dir():
        return set()
    return {p.name for p in SKILL_ROOT.rglob("*") if p.is_file()}


def _is_repo_file(sample: str, names: set) -> bool:
    return re.split(r"[\\/]", sample.strip())[-1] in names

# ---------------------------------------------------------------- 第 26 条 教学腔
# 标题级只看采集到的标题；正文 b 只扫段首句，e、f 扫全文。

HEADING_QUESTION_ZH = re.compile(
    r"(?:[？?]\s*$|^(?:什么是|为什么|怎么|如何|何时|何地|谁来|谁在|哪里|什么情况下)|"
    r"^.{1,10}是什么$)")
HEADING_QUESTION_EN = re.compile(r"^(?:What|Why|How|When|Where|Who)\b", re.I)
HEADING_DANGLING_DE = re.compile(r"^[\u4e00-\u9fa5，、：]{1,14}的$")
HEADING_LISTICLE = re.compile(
    r"(?:^[一两三四五六七八九十\d]+[个点件样种][^，。]{0,8}(?:要知道|需要知道|该知道|要留意|搞懂|看懂)|"
    r"一文读懂|分钟(?:看懂|读懂)|小白|避坑|手把手|全攻略|干货|保姆级)")
HEADING_LISTICLE_EN = re.compile(
    r"^(?:A few things|Things to (?:know|note)|What's (?:going on|next)|"
    r"How we did it|Where we are|Under the hood|Behind the scenes)\b", re.I)

PROCESS_OPEN_ZH = re.compile(
    r"(?:(?:现在|接下来|下面|这里|这一节|这一部分|咱们|我们)?(?:来)?"
    r"(?:看看|聊聊|说说|讲讲|谈谈|理解一下|梳理一下|对齐一下|捋一捋|盘一盘|拆开)|"
    r"先把[^，。]{0,8}放一边|说回正题|言归正传|划重点|敲黑板|上干货)")
PROCESS_OPEN_EN = re.compile(
    r"\b(?:Let's (?:take a look|dive in|explore)|Now (?:we'll|let's)|"
    r"Here's (?:what|how|why)|What we did|Where we are)\b", re.I)
INTIMATE_ZH = re.compile(
    r"(?:(?:稳稳|牢牢|妥妥|轻轻)?(?:接住|接上|兜住|兜底|扛住|撑住|拿捏|吃透|捋一捋|掰开|揉碎|拉满)|"
    r"长什么样|是什么样子|跑出来的样子|(?:漂亮|丝滑|真香))")
SECOND_PERSON_ZH = re.compile(r"(?:你(?:会|可以|只需|需要|发现|有没有)|让我们|咱们)")
SECOND_PERSON_EN = re.compile(r"\b(?:You'll|Imagine|Picture this|Have you ever)\b", re.I)

# README 固定惯例标题白名单：只在 --profile readme 时生效，不扩展到正文
README_HEADING_WHITELIST = {
    "getting started", "installation", "quick start", "how it works", "faq",
    "troubleshooting", "usage", "安装", "快速开始", "常见问题", "故障排查",
}


# ---------------------------------------------------------------- 文本结构

def _indented(line: str) -> bool:
    return bool(re.match(r"^(?:    |\t)", line))


def strip_indent_code(text: str) -> str:
    """只删代码块式缩进：缩进行紧跟空行，或连续 ≥2 行缩进；手工换行的单段缩进保留。"""
    lines = text.split("\n")
    keep = [True] * len(lines)
    i = 0
    while i < len(lines):
        if not _indented(lines[i]):
            i += 1
            continue
        prev_blank = i == 0 or lines[i - 1].strip() == ""
        j = i
        while j < len(lines) and _indented(lines[j]):
            j += 1
        if prev_blank or j - i >= 2:
            for k in range(i, j):
                keep[k] = False
        i = j
    return "\n".join(ln for ln, k in zip(lines, keep) if k)


def preprocess(text: str) -> str:
    """剔除代码块、公式、表格行、列表项、标题行、块引用。"""
    text = FENCE_RE.sub("", text)
    text = FORMULA_BLOCK_RE.sub("", text)
    text = FORMULA_BRACKET_RE.sub("", text)
    text = FORMULA_LINE_RE.sub("", text)
    text = strip_indent_code(text)
    text = TABLE_LINE_RE.sub("", text)
    text = LIST_LINE_RE.sub("", text)
    text = HEADING_LINE_RE.sub("", text)
    text = BLOCKQUOTE_RE.sub("", text)
    return text


def split_paragraphs(text: str) -> list:
    """空行分隔；没有空行时按单个换行分段。"""
    parts = re.split(r"\n\s*\n", text)
    if len(parts) == 1:
        parts = text.split("\n")
    return [p.strip() for p in parts if p.strip()]


def detect_lang(text: str, forced: str) -> str:
    if forced != "auto":
        return forced
    cjk = len(CJK_RE.findall(text))
    words = len(WORD_RE.findall(text))
    total = cjk + words
    if total == 0:
        return "en"
    return "zh" if cjk / total >= 0.10 else "en"


def _is_false_boundary(text: str, idx: int) -> bool:
    """idx 处的句点是缩写或小数，不是句界。"""
    if idx > 0 and text[idx - 1].isdigit() and idx + 1 < len(text) and text[idx + 1].isdigit():
        return True
    m = re.search(r"([A-Za-z][A-Za-z.\-]*)\.$", text[: idx + 1])
    if not m:
        return False
    token = m.group(1).lower()
    if token in EN_ABBREV:
        return True
    return len(token) == 1 and token.isalpha()


def split_sentences(paragraph: str, lang: str) -> list:
    """按语言分句：中文按。！？断句（分号不断，与第 9 条口径一致），英文按 .!? 加缩写保护。"""
    if lang == "zh":
        pieces = [p for p in ZH_SENT_RE.split(paragraph) if p.strip()]
        merged = []
        for piece in pieces:
            lead = re.match(r"[%s]+" % re.escape(CLOSERS), piece.strip())
            if merged and lead:
                merged[-1] += lead.group(0)
                rest = piece.strip()[lead.end():]
                if rest.strip():
                    merged.append(rest)
            else:
                merged.append(piece)
        return [s.strip() for s in merged if s.strip()]

    cuts = []
    for m in re.finditer(r"[.!?]+(?=\s|$)", paragraph):
        if _is_false_boundary(paragraph, m.start()):
            continue
        cuts.append(m.end())
    out, start = [], 0
    for cut in cuts:
        seg = paragraph[start:cut].strip()
        if seg:
            out.append(seg)
        start = cut
    tail = paragraph[start:].strip()
    if tail:
        out.append(tail)
    return out


def sent_length(sentence: str, lang: str) -> int:
    """中文按汉字数，英文按词数；混合文本取两者之和。"""
    cjk = len(CJK_RE.findall(sentence))
    words = len(WORD_RE.findall(sentence))
    if lang == "zh":
        return cjk + (words if cjk == 0 else 0)
    return words + (cjk if words == 0 else 0)


def longest_run(values: list) -> tuple:
    """最长等值连续段：返回（长度，起始下标）。空值各自独处，不参与同构判定。"""
    if not values:
        return 0, -1
    keys = [v if v else f"__none_{i}" for i, v in enumerate(values)]
    best = run = 1
    best_start = start = 0
    for i in range(1, len(keys)):
        if keys[i] == keys[i - 1]:
            run += 1
            if run > best:
                best, best_start = run, start
        else:
            run, start = 1, i
    return best, best_start


# ---------------------------------------------------------------- 指纹
# 三层：2 字/2 词字面、4 字/2 词字面、规则族。族指纹是主判据。

# 规则族：返回族标签而非命中变体，we will / we first / we then 归为一族
FAMILY_PREFIX_ZH = [
    ("本节族", re.compile(r"^(?:本|该)(?:文|节|章|段|书)")),
    ("枚举族", re.compile(r"^(?:首先|其次|再次|最后)")),
    ("总结族", re.compile(r"^(?:综上|总之)")),
    ("我们族", re.compile(r"^我们")),
]
FAMILY_PREFIX_EN = [
    ("this-section", re.compile(r"^(?:this|these)\s+(?:section|paper|chapter|study|work)\b", re.I)),
    ("we-modal", re.compile(r"^we\s+(?:will|first|then|next|further|also|furthermore)\b", re.I)),
    ("there-be", re.compile(r"^there\s+(?:is|are|were|was)\b", re.I)),
    ("enumer", re.compile(r"^(?:first|second|third|finally|next)\b", re.I)),
    ("in-this", re.compile(r"^(?:in|for)\s+this\s+(?:section|paper|chapter)\b", re.I)),
]
FAMILY_SUFFIX = [
    ("conclusion", re.compile(
        r"^(?:因此|所以|于是|总之|综上所述|总而言之|可见)[，,]?[^。！？]{0,30}[。！？]?$"
        r"|[^。！？，,]{0,15}[，,](?:因此|所以|于是|总之|综上所述|总而言之|可见)"
        r"[^。！？]{0,15}[。！？]?$")),
    ("disclaimer", re.compile(
        r"(?:当然|不过)[，,].{0,20}(?:只是|仅是|仅此)[^。！？]{0,10}[。！？]?$")),
    ("en-conclusion", re.compile(
        r"^(?:in summary|overall|thus|therefore)\b[^.!?]{0,40}[.!?]?$"
        r"|[^.!?;,]{0,15}[,;]\s*(?:in summary|overall|thus|therefore)"
        r"\b[^.!?]{0,20}[.!?]?$", re.I)),
    ("en-disclaimer", re.compile(r"\bof course[,]? this is only\b[^.!?]*[.!?]?$", re.I)),
    ("en-contrast", re.compile(r"\bthese are [^.]+, not [^.]+\.$", re.I)),
]


def fingerprint(sentence: str, side: str, width: int) -> str:
    text = sentence.strip().lower()
    if not text:
        return ""
    cjk = CJK_RE.findall(text)
    if cjk:
        return "".join(cjk[:width]) if side == "first" else "".join(cjk[-width:])
    words = WORD_RE.findall(text)
    if not words:
        return ""
    return " ".join(words[:2]) if side == "first" else " ".join(words[-2:])


def family_key(sentence: str, side: str, lang: str) -> str:
    """族指纹：命中即以族标签参与连续判定，变体归为一族。"""
    text = sentence.strip()
    if side == "first":
        for label, pattern in (FAMILY_PREFIX_ZH if lang == "zh" else FAMILY_PREFIX_EN):
            if pattern.search(text):
                return label
        return ""
    for label, pattern in FAMILY_SUFFIX:
        if pattern.search(text):
            return label
    return ""


# ---------------------------------------------------------------- 待核对术语词条

FUNC_CHARS = set("的了着过与和及或在对把被为是也都就才还又很更最则而且并但其之此该等将这那")
# 量词与序号字：常出现在“第四步归一化”这类结构里，不能当作术语首字
NO_TERM_START = FUNC_CHARS | set("步项类条个种层组点批轮节章套件张支份额次期版第")
# 高频动宾搭配的动词：它后面的词才是术语主体，回看窗口要少取一个字
COMMON_VERB2 = set("""
具备 具有 提高 提升 降低 增加 减少 保证 保持 体现 反映 形成 达到 存在 出现
产生 带来 构成 属于 成为 拥有 获得 显示 表明 说明 影响 决定 缺乏 需要 依赖
""".split())


def zh_suffix_terms(sentence: str) -> list:
    """中文后缀术语：向 suffix 回看 2–3 个汉字。

    规则：优先长窗；长窗内出现虚词、或被高频动词的尾字截断时，退到短窗。
    返回 (term, start, end)。
    """
    out = []
    for m in re.finditer(r"(性|化|度|力|率)", sentence):
        i = m.start()
        for width in (3, 2):
            if i - width < 0:
                continue
            window = sentence[i - width:i]
            if not all("\u4e00" <= ch <= "\u9fff" for ch in window):
                continue
            if any(ch in NO_TERM_START for ch in window):
                continue
            if width == 3 and i - width - 1 >= 0 and \
                    sentence[i - width - 1:i - width + 1] in COMMON_VERB2:
                continue
            out.append((window + m.group(1), m.start(), m.end()))
            break
    return out


def hyphen_terms(sentence: str) -> list:
    """连字符复合词：2 段以上一律整词匹配，不截断。返回 (term, start, end)。"""
    return [(m.group(0), m.start(), m.end())
            for m in re.finditer(r"\b[a-z]+(?:-[a-z]+)+\b", sentence)]


def acronym_terms(sentence: str) -> list:
    """全大写缩写：方括号内的编号与标记（[12]、[FACT CHECK]）不算术语。"""
    masked = re.sub(r"\[[^\]]*\]", " ", sentence)
    return [(m.group(0), m.start(), m.end()) for m in re.finditer(r"\b[A-Z]{2,6}\b", masked)]


def quoted_terms(sentence: str) -> list:
    return [(m.group(0), m.start(), m.end()) for m in re.finditer(r"“[^”]{2,12}”", sentence)]


def _defined_near(sentence: str, start: int, end: int, window: int = 15) -> bool:
    """定义标记出现在候选词前后 ±window 字以内才豁免。

    引用标记支撑的是断言出处，不替术语声明身份；紧邻术语的 [3] 类引用不免检。
    """
    lo, hi = max(0, start - window), min(len(sentence), end + window)
    ctx = sentence[lo:hi]
    return bool(DEF_MARK_RE.search(ctx))


def collect_declared(sections: list) -> set:
    """文档自带术语表／缩写表／符号表：表内词条视为已对全文声明。"""
    declared = set()
    for sec in sections:
        if not sec.get("glossary"):
            continue
        body = sec.get("raw", "")
        for extractor in (zh_suffix_terms, hyphen_terms, acronym_terms, quoted_terms):
            for term, _, _ in extractor(body):
                declared.add(term.strip("“”").lower())
    return declared


def collect_terms(units: list, glossary_sections: set = frozenset(),
                  declared: set = frozenset()) -> list:
    """待核对词条：查不到出处、文中也没认领的词。

    依次扣除术语表小节、通行术语初值表、首现 ±15 字内已有定义。
    concept 可经声明认领；derived（中文后缀派生）不因贴身定义豁免。
    """
    seen = set()
    out = []
    for item in units:
        if item["section"] in glossary_sections:
            continue
        sentence = item["text"]
        candidates = [(t, s, e, "derived") for t, s, e in zh_suffix_terms(sentence)]
        candidates += [(t, s, e, "concept") for t, s, e in hyphen_terms(sentence)]
        candidates += [(t, s, e, "concept") for t, s, e in acronym_terms(sentence)]
        candidates += [(t, s, e, "concept") for t, s, e in quoted_terms(sentence)]
        candidates.sort(key=lambda x: x[1])
        for term, start, end, kind in candidates:
            key = term.strip("“”").lower()
            if key in seen:
                continue
            if key in declared:
                continue
            if term in ZH_GENERIC_TERMS or term.strip("“”").upper() in EN_ABBREV_STOP:
                continue
            if len(key) < 2:
                continue
            if kind == "concept" and _defined_near(sentence, start, end):
                continue
            seen.add(key)
            out.append({"term": term, "kind": kind, "section": item["section"],
                        "paragraph": item["para"], "sentence": item["sent"],
                        "snippet": sentence[:60]})
    return out


# ---------------------------------------------------------------- 结构装配

def split_sections(raw: str) -> list:
    """按二、三级标题切节；无标题材料按段落累积切到约 600 字 / 400 词。"""
    lines = raw.split("\n")
    sections, head, buf, in_fence = [], None, [], False
    for line in lines:
        if line.strip().startswith("```"):
            in_fence = not in_fence
        m = None if in_fence else HEADING_LINE_23.match(line)
        if m:
            if buf:
                sections.append({"heading": head, "body": "\n".join(buf)})
            head, buf = m.group(2), []
        else:
            buf.append(line)
    if buf:
        sections.append({"heading": head, "body": "\n".join(buf)})
    sections = [s for s in sections if s["body"].strip()]

    if len(sections) > 1 or (sections and sections[0]["heading"]):
        return sections

    # 无标题：按段落累积切块
    body = sections[0]["body"] if sections else raw
    chunks, cur, size = [], [], 0
    limit = 600 if detect_lang(body, "auto") == "zh" else 400
    for para in split_paragraphs(body):
        cur.append(para)
        size += sent_length(para, "zh") if limit == 600 else len(WORD_RE.findall(para))
        if size >= limit:
            chunks.append("\n\n".join(cur))
            cur, size = [], 0
    if cur:
        chunks.append("\n\n".join(cur))
    return [{"heading": f"第 {i + 1} 节", "body": c} for i, c in enumerate(chunks)] or \
           [{"heading": None, "body": body}]


def collect_headings(raw: str) -> list:
    """在 preprocess 删除标题行之前采集全部 1–6 级标题，供第 26 条与表 12 使用。

    1 级标题视为文档标题，section 记 0；2 级及以下按出现顺序递增，与节编号对齐。
    """
    out, in_fence, sec_idx = [], False, 0
    for line_no, line in enumerate(raw.split("\n"), start=1):
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = HEADING_LINE_16.match(line)
        if not m:
            continue
        level = len(m.group(1))
        if level >= 2:
            sec_idx += 1
        out.append({"level": level, "text": m.group(2).strip(),
                    "line": line_no, "section": sec_idx if level >= 2 else 0})
    return out


def build_units(raw: str, lang: str) -> tuple:
    """返回（sections, paragraphs, sentence units）。术语表小节标记 glossary。"""
    sections, paragraphs, units = [], [], []
    for s_idx, sec in enumerate(split_sections(raw), start=1):
        cleaned = preprocess(sec["body"])
        paras = split_paragraphs(cleaned)
        heading = sec["heading"] or ""
        sections.append({"index": s_idx, "heading": sec["heading"],
                         "paragraphs": len(paras), "clean": cleaned,
                         "raw": sec["body"],
                         "glossary": bool(GLOSSARY_HEADING_RE.search(heading))})
        if not paras:
            continue
        for p_idx, para in enumerate(paras, start=1):
            sents = split_sentences(para, lang)
            if not sents:
                continue
            paragraphs.append({"section": s_idx, "index": p_idx, "sentences": sents})
            for q_idx, sent in enumerate(sents, start=1):
                units.append({"text": sent, "section": s_idx,
                              "para": p_idx, "sent": q_idx})
    return sections, paragraphs, units


# ---------------------------------------------------------------- 各类检测


def detect_parallel(units: list, sections: list, lang: str) -> list:
    """第 3 条：连续 ≥3 句语法骨架相同。"""
    found = []
    for sec in sections:
        sents = [u for u in units if u["section"] == sec["index"]]
        keys = []
        for u in sents:
            text = u["text"].strip()
            if lang == "zh":
                cjk = CJK_RE.findall(text)
                keys.append("".join(cjk[:2]) if len(cjk) >= 2 else "")
            else:
                words = WORD_RE.findall(text.lower())
                keys.append(words[0] if words and words[0] in
                            {"we", "there", "this", "these", "it"} else "")
        i = 0
        while i < len(keys):
            if not keys[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(keys) and keys[j + 1] == keys[i]:
                j += 1
            if j - i + 1 >= 3:
                found.append({"section": sec["index"], "sentence": sents[i]["sent"],
                              "paragraph": sents[i]["para"], "length": j - i + 1,
                              "sample": sents[i]["text"][:40]})
            i = j + 1
    return found


def detect_drama(units: list, lang: str) -> list:
    """第 4 条：长句后紧跟 4–8 字（中文）或 4–7 词（英文）短句。"""
    found = []
    long_at = 20 if lang == "zh" else 12
    for a, b in zip(units, units[1:]):
        if a["para"] != b["para"]:
            continue
        la = sent_length(a["text"], lang)
        lb = sent_length(b["text"], lang)
        if la >= long_at and 4 <= lb <= 8:
            found.append({"section": b["section"], "paragraph": b["para"],
                          "sentence": b["sent"], "sample": b["text"][:40]})
    return found


def detect_colon_list(units: list) -> list:
    """第 9 条：冒号后接三个以上分号项的句子。"""
    found = []
    for u in units:
        text = u["text"]
        if "：" not in text and ": " not in text:
            continue
        tail = re.split(r"[：:]", text, maxsplit=1)
        if len(tail) < 2:
            continue
        if tail[1].count("；") >= 3 or tail[1].count(";") >= 3:
            found.append({"section": u["section"], "paragraph": u["para"],
                          "sentence": u["sent"], "sample": text[:60]})
    return found


def detect_lists(raw: str) -> dict:
    """第 11 条：列表行统计（列表行已被剔除，单独扫描原文）。"""
    lines = [ln for ln in raw.split("\n") if LIST_LINE_RE.match(ln)]
    indents = [len(ln) - len(ln.lstrip()) for ln in lines]
    depth = 0
    if indents:
        depth = len({i for i in indents if i > 0}) + 1
    fragments = sum(1 for ln in lines
                    if sent_length(re.sub(r"^\s*(?:[-*+]|\d+[.、)])\s+", "", ln), "zh") <= 6)
    return {"count": len(lines), "max_depth": min(depth, 9), "short_items": fragments}


def detect_format(clean: str) -> list:
    """第 19 条：两种变体同时出现才判为不统一。"""
    out = []
    for name, a, b in FORMAT_VARIANT_PAIRS:
        ca, cb = len(a.findall(clean)), len(b.findall(clean))
        if ca and cb:
            out.append({"section": 0, "paragraph": 0, "sentence": 0,
                        "sample": f"{name}（{ca} : {cb}）"})
    return out


def detect_reality(clean: str) -> tuple:
    """第 23 条：可疑断言的机械候选。返回（命中列表，候选总数）。"""
    out, total = [], 0
    for name, pattern in REALITY_CHECKS:
        matches = pattern.findall(clean)
        if matches:
            total += len(matches)
            note = "（需核对是否真实存在）" if name == "引用" else ""
            out.append({"section": 0, "paragraph": 0, "sentence": 0,
                        "sample": f"{name}：{str(matches[0])[:30]}{note}（{len(matches)} 处）"})
    return out, total


def _role_label(sentence: str, start: int, end: int, word: str) -> str:
    """角色词指向：production / topic / unknown。

    线索取命中词前后 8 字窗口；“作者”只认“本文作者”与“作者按…修改”两个结构。
    """
    before = sentence[max(0, start - 8):start]
    after = sentence[end:end + 8]
    if word == "作者":
        for cue in ROLE_TOPIC_BEFORE.get(word, ()):
            if cue in before:
                return "topic"
        if before.endswith("本文"):
            return "production"
        if AUTHOR_PROD_STRUCT.search(sentence[max(0, start - 2):end + 14]):
            return "production"
        for cue in ROLE_TOPIC_AFTER.get(word, ()):
            if after.startswith(cue):
                return "topic"
        return "unknown"
    for cue in ROLE_PROD_BEFORE.get(word, ()):
        if before.endswith(cue):
            return "production"
    for cue in ROLE_TOPIC_BEFORE.get(word, ()):
        if cue in before:
            return "topic"
    for cue in ROLE_PROD_AFTER.get(word, ()):
        if after.startswith(cue):
            return "production"
    for cue in ROLE_TOPIC_AFTER.get(word, ()):
        if after.startswith(cue):
            return "topic"
    if word in ("用户", "作者"):
        return "unknown"
    return "production"


def detect_trace(units: list, profile: str = "none") -> dict:
    """第 25 条：交付物正文里的生产过程信息。

    按句去重，一句只计 1；topic 进 notes，unknown 进 candidates，两者都不计次。
    readme 画像下，正文点名的文件若真实存在于技能目录，判为仓库文件引用，不计次。
    """
    repo_files = _repo_file_names() if profile == "readme" else set()
    hits, notes, candidates = [], [], []
    count = 0
    for u in units:
        text = u["text"]
        per_kinds = []
        for kind, label, pattern in TRACE_PATTERNS:
            for m in pattern.finditer(text):
                if kind == "f" and STANDARD_NO_RE.search(m.group(0)):
                    continue
                if kind == "c" and repo_files and _is_repo_file(m.group(0), repo_files):
                    notes.append({"section": u["section"], "paragraph": u["para"],
                                  "sentence": u["sent"], "kind": kind,
                                  "sample": f"{m.group(0)}（仓库文件引用）"})
                    continue
                if kind == "d":
                    role = _role_label(text, m.start(), m.end(), m.group(0))
                    tag = {"production": "生产角色候选",
                           "topic": "主题角色上下文",
                           "unknown": "指向待定，需人工判定"}[role]
                    if role == "production":
                        per_kinds.append((kind, label, m.group(0), tag))
                    else:
                        entry = {"section": u["section"], "paragraph": u["para"],
                                 "sentence": u["sent"], "kind": kind, "role": role,
                                 "sample": f"{m.group(0)}（{tag}）"}
                        notes.append(entry)
                        if role == "unknown":
                            candidates.append(entry)
                    continue
                per_kinds.append((kind, label, m.group(0), ""))
                break
        if per_kinds:
            count += 1
            for kind, label, sample, tag in per_kinds:
                hits.append({"section": u["section"], "paragraph": u["para"],
                             "sentence": u["sent"], "kind": kind,
                             "sample": f"{kind}·{label}：{sample}{('｜' + tag) if tag else ''}"})
    return {"hits": hits, "count": count, "notes": notes, "candidates": candidates}


def _heading_kind(text: str, lang: str, profile: str) -> str:
    """标题级分项判定：a 疑问 / c 悬垂的 / d 清单体；白名单标题豁免 a。"""
    key = text.strip().strip("*_#").strip()
    if profile == "readme" and key.lower() in README_HEADING_WHITELIST:
        return ""
    if lang == "en":
        if HEADING_QUESTION_EN.search(key):
            return "a"
    else:
        if HEADING_QUESTION_ZH.search(key):
            return "a"
        if HEADING_DANGLING_DE.match(key):
            return "c"
    if HEADING_LISTICLE.search(key) or HEADING_LISTICLE_EN.search(key):
        return "d"
    return ""


def detect_register(headings: list, paragraphs: list, units: list,
                    lang: str, profile: str) -> dict:
    """第 26 条：教学腔。标题级看 a/c/d；正文 b 只扫每段首句，f 与 e 扫全文。"""
    head_hits = []
    for h in headings:
        kind = _heading_kind(h["text"], lang, profile)
        if kind:
            label = {"a": "疑问式标题", "c": "悬垂的字标题", "d": "清单体或悬念标题"}[kind]
            head_hits.append({"section": h["section"], "paragraph": 0, "sentence": 0,
                              "kind": kind, "level": h["level"], "line": h["line"],
                              "sample": f"{kind}·{label}：{h['text']}"})
    body_hits = []
    first_sents = {(p["section"], p["index"], 1) for p in paragraphs}
    for u in units:
        key = (u["section"], u["para"], u["sent"])
        is_first = key in first_sents
        recorded = set()
        if is_first:
            for pattern, kind, label in ((PROCESS_OPEN_ZH, "b", "过程叙述开头"),
                                         (PROCESS_OPEN_EN, "b", "过程叙述开头")):
                m = pattern.search(u["text"])
                if m:
                    body_hits.append({"section": u["section"], "paragraph": u["para"],
                                      "sentence": u["sent"], "kind": kind,
                                      "sample": f"{kind}·{label}：{m.group(0)[:30]}"})
                    recorded.add(kind)
                    break
        # 分项 f 与位置无关：段落任何位置的第二人称引导都算；同一句已记 b 则不重复计
        if "b" not in recorded:
            for pattern in (SECOND_PERSON_ZH, SECOND_PERSON_EN):
                m = pattern.search(u["text"])
                if m:
                    body_hits.append({"section": u["section"], "paragraph": u["para"],
                                      "sentence": u["sent"], "kind": "f",
                                      "sample": f"f·第二人称引导：{m.group(0)[:30]}"})
                    recorded.add("f")
                    break
        for pattern, kind, label in ((INTIMATE_ZH, "e", "亲昵动词或评价词"),):
            m = pattern.search(u["text"])
            if m:
                body_hits.append({"section": u["section"], "paragraph": u["para"],
                                  "sentence": u["sent"], "kind": kind,
                                  "sample": f"{kind}·{label}：{m.group(0)[:30]}"})
                break
    return {"headings": head_hits, "body": body_hits,
            "count": len(head_hits) + len(body_hits)}


# ---------------------------------------------------------------- 主流程

def main() -> int:
    parser = argparse.ArgumentParser(description="句长、段长、指纹、比喻密度、待核对术语与二十七类预筛")
    parser.add_argument("path", help="待统计的文本文件路径")
    parser.add_argument("--lang", choices=["zh", "en", "auto"], default="auto")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--light", action="store_true", help="轻量档：基础统计、五类高发项与第 25–27 条")
    parser.add_argument("--profile", default="none",
                        help="文档画像：readme 时启用 README 固定惯例标题白名单（默认 none）")
    args = parser.parse_args()

    path = Path(args.path)
    if not path.exists():
        print(f"错误：文件不存在：{args.path}", file=sys.stderr)
        return 2
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        try:
            raw = path.read_text(encoding="gb18030")
        except UnicodeDecodeError:
            print(f"错误：无法解码文件，请转为 UTF-8：{args.path}", file=sys.stderr)
            return 2
    if not raw.strip():
        print("错误：文件为空", file=sys.stderr)
        return 2

    lang = detect_lang(preprocess(raw), args.lang)
    sections, paragraphs, units = build_units(raw, lang)
    headings = collect_headings(raw)
    if not units:
        print("错误：剔除代码块、公式、表格、列表、标题、引用后没有可统计内容", file=sys.stderr)
        return 2

    lengths = [sent_length(u["text"], lang) for u in units]
    lengths = [x for x in lengths if x > 0] or [0]
    n = len(lengths)
    mean = sum(lengths) / n
    std = math.sqrt(sum((x - mean) ** 2 for x in lengths) / n)
    cv = std / mean if mean else 0.0

    para_counts = [len(p["sentences"]) for p in paragraphs]
    para_mean = sum(para_counts) / len(para_counts)
    para_range = max(para_counts) - min(para_counts)
    para_rom = para_range / para_mean if para_mean else 0.0

    first2 = [fingerprint(p["sentences"][0], "first", 2) for p in paragraphs]
    first4 = [fingerprint(p["sentences"][0], "first", 4) for p in paragraphs]
    last2 = [fingerprint(p["sentences"][-1], "last", 2) for p in paragraphs]
    last4 = [fingerprint(p["sentences"][-1], "last", 4) for p in paragraphs]
    fkey = [family_key(p["sentences"][0], "first", lang) for p in paragraphs]
    lkey = [family_key(p["sentences"][-1], "last", lang) for p in paragraphs]

    runs = {
        "same_count": longest_run(para_counts),
        "first2": longest_run(first2), "first4": longest_run([x for x in first4]),
        "last2": longest_run(last2), "last4": longest_run([x for x in last4]),
        "first_family": longest_run(fkey), "last_family": longest_run(lkey),
    }

    total_units = sum(lengths)
    metaphor_count = len(METAPHOR_ZH_RE.findall(preprocess(raw))) + \
                     len(METAPHOR_EN_RE.findall(preprocess(raw)))
    density = metaphor_count / (total_units / 1000) if total_units else 0.0
    density_unit = "次/千字" if lang == "zh" else "次/千词"

    # 判据型：定义上就是同构，不需要分布阈值（三层取最大值）
    first_run = max(runs["first2"][0], runs["first4"][0], runs["first_family"][0])
    last_run = max(runs["last2"][0], runs["last4"][0], runs["last_family"][0])
    warnings = []
    if runs["same_count"][0] >= 3:
        warnings.append("连续 ≥3 段句数相同，段落同构")
    if first_run >= 3:
        warnings.append("连续 ≥3 段段首同构")
    if last_run >= 3:
        warnings.append("连续 ≥3 段段尾同构")

    # 提示型：阈值未经校准，只能提示复核，不能据此判超限
    advisories = []
    if lang == "en":
        if std < 5:
            advisories.append("句长标准差 < 5 词（参考值）：多数句子一样长，人工确认是否真的节奏单一")
        if cv < 0.35:
            advisories.append("句长变异系数 < 0.35（参考值）：句长分布偏窄，人工确认")
    else:
        if std < 8:
            advisories.append("句长标准差 < 8 字（参考值）：多数句子一样长，人工确认是否真的节奏单一")
        if cv < 0.30:
            advisories.append("句长变异系数 < 0.30（参考值）：句长分布偏窄，人工确认")
    if para_rom < 0.30:
        advisories.append("段长极差/均值 < 0.30（参考值）：每段句数接近，人工确认是否模板化")

    # 二十七类预筛
    clean_all = "\n\n".join(s["clean"] for s in sections)
    glossary_sections = {s["index"] for s in sections if s["glossary"]}
    declared = collect_declared(sections)
    terms = collect_terms(units, glossary_sections, declared)

    # 表 9：数字与标识符清单、限定句候选（只出清单与位置，不判定）
    protected = {"identifiers": [], "qualifiers": []}
    for u in units:
        for m in IDENTIFIER_RE.finditer(u["text"]):
            protected["identifiers"].append(
                {"section": u["section"], "paragraph": u["para"],
                 "sentence": u["sent"], "sample": m.group(0)[:40]})
        for m in QUALIFIER_RE.finditer(u["text"]):
            protected["qualifiers"].append(
                {"section": u["section"], "paragraph": u["para"],
                 "sentence": u["sent"], "sample": m.group(0)[:40]})

    # 第 25、26 条先算，第 8 条要用第 26(b) 的命中句做去重；
    # 第 10 条也要先算，第 8 条与报数式总括同句时归第 10 条。
    trace = detect_trace(units, args.profile)
    register = detect_register(headings, paragraphs, units, lang, args.profile)
    b_sentences = {(h["section"], h["paragraph"], h["sentence"])
                   for h in register["body"] if h["kind"] == "b"}
    enumeration = detect_enumeration(units, lang)
    enum_sentences = {(h["section"], h["paragraph"], h["sentence"])
                      for h in enumeration["hits"]}

    by_no = {}
    for spec in CLASS_SPECS:
        no = spec["no"]
        entry_count = None
        if spec.get("manual"):
            by_no[no] = {"no": no, "name": spec["name"], "count": None,
                         "note": spec["manual"], "hits": []}
            continue
        det = spec.get("detector")
        extra_fields = {}
        if det == "parallel":
            hits = detect_parallel(units, sections, lang)
        elif det == "drama":
            hits = detect_drama(units, lang)
        elif det == "colon_list":
            hits = detect_colon_list(units)
        elif det == "lists":
            info = detect_lists(raw)
            hits = [{"section": 0, "paragraph": 0, "sentence": 0,
                     "sample": f"列表行 {info['count']} 行，最大嵌套 {info['max_depth']} 层，"
                               f"短碎片项 {info['short_items']} 项"}] if info["count"] else []
            entry_count = info["count"]
        elif det == "format":
            hits = detect_format(clean_all)
            entry_count = len(hits)
        elif det == "reality":
            hits, entry_count = detect_reality(clean_all)
        elif det == "stats":
            hits = []
            for key, label in (("same_count", "连续同句数"), ("first_family", "段首同族"),
                               ("last_family", "段尾同族")):
                if runs[key][0] >= 3:
                    hits.append({"section": 0, "paragraph": runs[key][1] + 1, "sentence": 0,
                                 "sample": f"{label} {runs[key][0]} 段"})
        elif det == "terms":
            hits = [{"section": t["section"], "paragraph": t["paragraph"],
                     "sentence": t["sentence"], "sample": t["term"]} for t in terms]
        elif det == "trace":
            hits = trace["hits"]
            entry_count = trace["count"]
            extra_fields["notes"] = trace["notes"]
            extra_fields["candidates"] = trace["candidates"]
        elif det == "register":
            hits = register["headings"] + register["body"]
            entry_count = register["count"]
            extra_fields["heading_hits"] = register["headings"]
            extra_fields["body_hits"] = register["body"]
        elif det == "enumeration":
            hits = enumeration["hits"]
            entry_count = enumeration["count"]
        else:
            pats = spec.get(lang, [])
            rx = re.compile("|".join(f"(?:{p})" for p in pats), re.I) if pats else None
            hits, per, counted = [], {}, 0
            if rx:
                if spec.get("scope") == "paragraph":
                    for p in paragraphs:
                        text = " ".join(p["sentences"])
                        for m in rx.finditer(text):
                            hits.append({"section": p["section"], "paragraph": p["index"],
                                         "sentence": 1, "sample": m.group(0)[:40]})
                            per[p["section"]] = per.get(p["section"], 0) + 1
                            counted += 1
                else:
                    for u in units:
                        for m in rx.finditer(u["text"]):
                            key = (u["section"], u["para"], u["sent"])
                            if no == 8 and key in b_sentences:
                                hits.append({"section": u["section"], "paragraph": u["para"],
                                             "sentence": u["sent"],
                                             "sample": m.group(0)[:40] + "｜已归入第 26 条"})
                                continue
                            if no == 8 and key in enum_sentences:
                                hits.append({"section": u["section"], "paragraph": u["para"],
                                             "sentence": u["sent"],
                                             "sample": m.group(0)[:40] + "｜已归入第 10 条"})
                                continue
                            hits.append({"section": u["section"], "paragraph": u["para"],
                                         "sentence": u["sent"], "sample": m.group(0)[:40]})
                            per[u["section"]] = per.get(u["section"], 0) + 1
                            counted += 1
            entry = {"no": no, "name": spec["name"], "count": counted, "hits": hits[:5]}
            if spec.get("sections") or spec.get("per_kilo"):
                entry["per_section"] = per
            by_no[no] = entry
            continue
        if entry_count is None:
            entry_count = len(hits)
        entry = {"no": no, "name": spec["name"], "count": entry_count, "hits": hits[:5]}
        entry.update(extra_fields)
        by_no[no] = entry

    # README 画像按 doc_profiles 矩阵豁免第 4、6、21 条：步骤结构本身是合法骨架
    if args.profile == "readme":
        for no in (4, 6, 21):
            row = by_no.get(no)
            if row is not None:
                row["count"] = 0
                row["hits"] = []
                row["profile_note"] = "画像不适用（README 的步骤结构本身是合法骨架）"
        warnings = [w for w in warnings if "句数相同" not in w]

    light_nos = {1, 13, 14, 15, 16, 25, 26, 27}
    if args.light:
        table = []
        for k in sorted(light_nos):
            row = by_no[k]
            if k == 26:
                row = dict(row)
                row["count"] = len(register["headings"])
                row["hits"] = register["headings"][:5]
                row["scope_note"] = "轻量档只报标题级，正文口吻不查"
            table.append(row)
    else:
        table = [by_no[k] for k in sorted(by_no)]

    result = {
        "lang": lang,
        "unit": "字" if lang == "zh" else "词",
        "sentence_count": n,
        "sentence_length": {"mean": round(mean, 2), "std": round(std, 2),
                            "cv": round(cv, 2),
                            "min": min(lengths), "max": max(lengths)},
        "paragraph": {"count": len(paragraphs),
                      "mean_sentences": round(para_mean, 2),
                      "range_over_mean": round(para_rom, 2),
                      "longest_same_count_run": runs["same_count"][0],
                      "longest_same_first_run": first_run,
                      "longest_same_last_run": last_run,
                      "first_run_by_layer": {"char2": runs["first2"][0],
                                             "char4": runs["first4"][0],
                                             "family": runs["first_family"][0]},
                      "last_run_by_layer": {"char2": runs["last2"][0],
                                            "char4": runs["last4"][0],
                                            "family": runs["last_family"][0]}},
        "metaphor": None if args.light else {"count": metaphor_count,
                     "density": round(density, 2), "unit": density_unit},
        "prescreen": table,
        "pending_terms": [] if args.light else terms,
        "protected_checklist": protected,
        "headings": headings,
        "warnings": warnings,
        "advisories": advisories,
        "sections": [{"index": s["index"], "heading": s["heading"],
                      "paragraphs": s["paragraphs"]} for s in sections],
    }

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    unit = result["unit"]
    print("=== 句长 ===")
    print(f"语言判定：{lang}（单位：{unit}）")
    print(f"句数：{n}")
    print(f"均值：{result['sentence_length']['mean']}")
    print(f"标准差：{result['sentence_length']['std']}")
    print(f"变异系数：{result['sentence_length']['cv']}")
    print(f"最短句：{result['sentence_length']['min']}")
    print(f"最长句：{result['sentence_length']['max']}")
    print("=== 段长与指纹 ===")
    print(f"段落数：{len(paragraphs)}")
    print(f"段长均值（句数）：{result['paragraph']['mean_sentences']}")
    print(f"段长极差/均值：{result['paragraph']['range_over_mean']}")
    print(f"连续同句数段落最长连续：{runs['same_count'][0]}"
          + ("（README 画像下不判，步骤结构本身是合法骨架）" if args.profile == "readme" else ""))
    print(f"段首同构最长连续（2字/4字/族）："
          f"{runs['first2'][0]} / {runs['first4'][0]} / {runs['first_family'][0]}")
    print(f"段尾同构最长连续（2字/4字/族）："
          f"{runs['last2'][0]} / {runs['last4'][0]} / {runs['last_family'][0]}")
    if not args.light:
        print("=== 比喻 ===")
        print(f"命中次数：{metaphor_count}")
        print(f"密度：{result['metaphor']['density']} {density_unit}")
    if not args.light:
        print("=== 标题序列（表 12 目录测试） ===")
        if headings:
            for h in headings:
                print(f"{'  ' * (h['level'] - 1)}{'#' * h['level']} {h['text']}")
            deep = [h for h in headings if h["level"] >= 2]
            print("目录测试：" + ("据标题可重建全文骨架，需人工确认是否像教案"
                               if len(deep) >= 3 else "标题层级或数量不足，无法机械确认骨架"))
        else:
            print("无标题（本材料不适用表 12 的标题检查）")
    print("=== 表 1 预筛 ===")
    if args.profile != "none":
        print(f"画像：{args.profile}（README 固定惯例标题白名单"
              f"{'生效' if args.profile == 'readme' else '未生效'}）")
    print(f"{'条':>3}  {'类别':<22}{'次数':>5}  位置/例句")
    for row in table:
        if row["count"] is None:
            print(f"{row['no']:>3}  {row['name']:<22}{'人工':>5}  {row['note']}")
            continue
        pos = "—"
        if row["hits"]:
            h = row["hits"][0]
            if h.get("line"):
                where = f"第{h['line']}行"
            else:
                where = f"节{h['section']} 段{h['paragraph']} 句{h['sentence']}" \
                    if h["section"] else "全文"
            pos = f"{where}｜{h['sample']}"
        extra = ""
        if row.get("per_section"):
            extra = "｜按节 " + " / ".join(str(v) for _, v in sorted(row["per_section"].items()))
        print(f"{row['no']:>3}  {row['name']:<22}{row['count']:>5}  {pos}{extra}")
    if not args.light:
        trace_row = next((r for r in table if r["no"] == 25), None)
        notes = (trace_row or {}).get("notes") or []
        if notes:
            print("=== 第 25 条角色词备注（不计入次数，供人工核对） ===")
            for n in notes:
                tag = "指向待定" if n.get("role") == "unknown" else "主题角色"
                print(f"{n['sample']}：节{n['section']} 段{n['paragraph']} "
                      f"句{n['sentence']}｜{tag}")
        print("=== 待核对术语（已扣除领域通行术语与文中术语表；只判是否新造） ===")
        if terms:
            for item in terms:
                tag = "派生型·不适用声明豁免" if item["kind"] == "derived" else "概念型"
                print(f"{item['term']}（{tag}）：节{item['section']} 段{item['paragraph']} "
                      f"句{item['sentence']}")
        else:
            print("无")
    print("=== 判据型预警（同构按定义成立，命中即可判） ===")
    if args.light:
        print("检测到节奏同构，建议转完整审计" if warnings else "无")
    else:
        print("\n".join(warnings) if warnings else "无")
    print("=== 提示型指标（阈值未校准，仅提示复核，不判超限） ===")
    print("\n".join(advisories) if advisories else "无")
    return 0


if __name__ == "__main__":
    sys.exit(main())