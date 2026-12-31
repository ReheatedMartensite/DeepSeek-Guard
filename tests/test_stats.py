#!/usr/bin/env python3
"""examples/ fixture 与脚本回归自检。运行：python tests/test_stats.py"""

import importlib.util
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "text_stats", ROOT / "scripts" / "text_stats.py")
ts = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ts)

EX = ROOT / "examples"
PASS, FAIL = 0, 0


def check(label, cond):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ok  {label}")
    else:
        FAIL += 1
        print(f"  FAIL {label}")


def run_file(path, *extra):
    argv = ["text_stats.py", str(path), "--json", *extra]
    old_argv, old_out = sys.argv, sys.stdout
    buf = io.StringIO()
    sys.argv, sys.stdout = argv, buf
    try:
        ts.main()
    finally:
        sys.argv, sys.stdout = old_argv, old_out
    return json.loads(buf.getvalue())


def run(name, *extra):
    return run_file(EX / name, *extra)


def prescreen(data, no):
    return [x for x in data["prescreen"] if x["no"] == no][0]


print("bad_zh：三条判据型预警")
bad = run("bad_zh.md")
check("连续同句数预警", any("句数相同" in w for w in bad["warnings"]))
check("段首同族预警", any("段首同构" in w for w in bad["warnings"]))
check("段尾同族预警", any("段尾同构" in w for w in bad["warnings"]))
check("判据型预警共 3 条", len(bad["warnings"]) == 3)

print("good_zh：判据型预警为 0")
good = run("good_zh.md")
check("good_zh 无预警", good["warnings"] == [])

print("第 8 条：命中 3 次且首现位置非 0")
r8 = prescreen(bad, 8)
check("第 8 条 count == 3", r8["count"] == 3)
check("首现 section 非 0", bool(r8["hits"]) and r8["hits"][0]["section"] != 0)

print("第 16 条：正常中文文本命中 ≤4，Before 句仍命中")
normal = (
    "本小节说明冷板式液冷改造的测量安排。测试在春秋两季各取连续七天的运行记录，"
    "记录内容包括供回水温度、机柜进风温度与风速。测点布置在 CDU 二次侧总管和每列"
    "机柜进风面，采集间隔为一分钟。原始数据先存入边缘网关，再同步到历史数据库。"
    "换热板更换后需重新核对水路接头，避免渗漏。风侧温度场由网格测点扫描得到，"
    "测点间距按机柜高度均分。运行人员每日核对告警日志，异常时段单独标记。"
    "改造前后的 PUE 按同一气象口径折算，避免把辐照变化计入机组效率。"
    "供回水温度设定值根据室外湿球温度分档调整，每档维持两小时以上再记录稳态数据。"
    "列间 CDU 的冗余泵按主备方式运行，单台检修时另一台承担全部流量。"
    "二次侧管路设有排气阀和过滤器，定期记录压差变化。机柜进风温度按四个测点取均值，"
    "偏差超过两摄氏度时排查盲风通道。数据处理保留原始时序，不做平滑插值。"
    "缺失时段标记为无效，不参与均值统计。气象参数取自园区屋顶气象站，"
    "与机组记录按时间戳对齐。改造收益按年运行小时数折算到同一口径，"
    "样本期内天气异常的月份单独列出。"
)
_, _, units = ts.build_units(normal, "zh")
spec16 = [s for s in ts.CLASS_SPECS if s["no"] == 16][0]
rx16 = re.compile("|".join(f"(?:{p})" for p in spec16["zh"]))
hits16 = sum(len(rx16.findall(u["text"])) for u in units)
check(f"正常文本第 16 条命中 {hits16}（≤4）", 0 <= hits16 <= 4)
before16 = "对用户行为日志进行了采集与清洗处理，并实现了特征维度的降维与归一化操作。"
check("第 16 条 Before 句仍命中", bool(rx16.search(before16)))

print("第 22 条：定义邻近豁免，断言引用不免检")


def terms_in(text):
    _, _, u = ts.build_units(text, "zh")
    return [t["term"] for t in ts.collect_terms(u, set(), set())]


a = terms_in("该模块具备语义弹性[3]，可支撑多业务场景的字段映射。")
check("语义弹性仍在清单", "语义弹性" in a)
b = terms_in("本文把这种能力称为“字段多映射”。")
check("字段多映射被豁免", "字段多映射" not in b)

print("第 22 条：非概念型不适用声明豁免")
c = terms_in("本文把这种状态称为“语义弹性”。")
check("声明也救不回派生包装词", "语义弹性" in c)
_, _, u2 = ts.build_units("本文把这种状态称为“语义弹性”。", "zh")
kinds = {t["term"]: t["kind"] for t in ts.collect_terms(u2, set(), set())}
check("语义弹性标为 derived", kinds.get("语义弹性") == "derived")

print("比喻密度单位：中文千字、英文千词")
check("中文单位 次/千字", bad["metaphor"]["unit"] == "次/千字")
en = run("bad_en.md")
check("英文单位 次/千词", en["metaphor"]["unit"] == "次/千词")
check("英文材料正常分句（句数 > 0）", en["sentence_count"] > 0)

print("D25：句中连接词不命中段尾族，句首连接词命中")
check("“数据因此具备可比性。”不命中 conclusion",
      ts.family_key("数据因此具备可比性。", "last", "zh") == "")
check("“因此，数据层具备可比性。”命中 conclusion",
      ts.family_key("因此，数据层具备可比性。", "last", "zh") == "conclusion")

print("第 25、26 条：fixture 两端对齐")
bad_trace = run("bad_trace_zh.md")
good_trace = run("good_trace_zh.md")
r25b, r26b = prescreen(bad_trace, 25), prescreen(bad_trace, 26)
r25g, r26g = prescreen(good_trace, 25), prescreen(good_trace, 26)
check(f"bad_trace 第 25 条命中 {r25b['count']}（≥6）", r25b["count"] >= 6)
check("bad_trace 第 25 条分项覆盖 a/b/c/d/e/f",
      len({h["kind"] for h in r25b["hits"]}) >= 5)
topic_user = [n for n in r25b["notes"] if "用户" in n["sample"] and "主题角色" in n["sample"]]
check("“终端用户登录监控平台”的“用户”标主题角色、不计入次数", bool(topic_user))
check("bad_trace 第 25 条生产角色计入（“用户希望”等）",
      any(h["kind"] == "d" and "生产角色候选" in h["sample"] for h in r25b["hits"]))
check("good_trace 第 25 条为 0", r25g["count"] == 0)
check(f"bad_trace 标题级第 26 条命中 {len(r26b['heading_hits'])}（≥3）",
      len(r26b["heading_hits"]) >= 3)
check("bad_trace 标题级含悬垂“的”", any(h["kind"] == "c" for h in r26b["heading_hits"]))
check("bad_trace 标题级含问号标题",
      any("？" in h["sample"] or "?" in h["sample"] for h in r26b["heading_hits"]))
check("good_trace 标题级第 26 条为 0", len(r26g["heading_hits"]) == 0)
check("headings 字段存在且按层级采集", bool(bad_trace["headings"]) and
      all({"level", "text", "line", "section"} <= set(h) for h in bad_trace["headings"]))

print("第 26 条：README 固定惯例标题白名单")
readme_raw = "# Tool\n\n## How it works\n\nThe parser reads tokens.\n\n## Installation\n\nRun it.\n"
readme_heads = ts.collect_headings(readme_raw)
plain = ts.detect_register(readme_heads, [], [], "en", "none")
rd = ts.detect_register(readme_heads, [], [], "en", "readme")
check("普通画像下 How it works 计入分项 a", len(plain["headings"]) == 1)
check("readme 画像下 How it works 不计入", rd["headings"] == [])

print("第 8 条与第 26(b) 同一句只计一次")
dup_path = EX / "_tmp_dup.md"
dup_path.write_text("下面分三点说明，接下来我们看看缓存结构。\n\n"
                    "缓存按访问频率决定保留哪些数据。\n", encoding="utf-8")
try:
    dup = run("_tmp_dup.md")
finally:
    dup_path.unlink()
dup8, dup26 = prescreen(dup, 8), prescreen(dup, 26)
check("第 8 条该句不计入 count", dup8["count"] == 0)
check("第 8 条命中列表标注已归入第 26 条",
      bool(dup8["hits"]) and "第 26 条" in dup8["hits"][0]["sample"])
check("第 26 条按分项 b 计 1", sum(1 for h in dup26["body_hits"] if h["kind"] == "b") == 1)

print("裁定 1：裸“作者认为”降级，自动计数只认两个结构")


def trace_of(text):
    _, _, u = ts.build_units(text, "zh")
    return ts.detect_trace(u)


t = trace_of("该文作者认为该方法有效。")
check("“该文作者认为”不计入", t["count"] == 0)
check("“该文作者认为”不进候选", t["candidates"] == [])
check("“本文作者认为”计入", trace_of("本文作者认为该方法有效。")["count"] == 1)
check("“作者按…修改”计入", trace_of("作者按用户意见修改了第三节。")["count"] == 1)
t = trace_of("作者认为该结果需要复核。")
check("裸“作者认为”降为指向待定且不计入", t["count"] == 0 and bool(t["candidates"]))
check("“作者提出”仍是主题角色", trace_of("作者提出两阶段训练流程。")["count"] == 0)

print("裁定 2：主题角色表只补无歧义复合名词")
for s in ("用户行为日志存在三类异常。", "用户画像覆盖三类客群。",
          "用户点击流记录了页面路径。", "用户会话超时后失效。"):
    t = trace_of(s)
    check(f"{s[:5]}…判为主题、不计入", t["count"] == 0 and not t["candidates"])
t = trace_of("根据用户数据整理。")
check("“根据用户数据整理”仍计入", t["count"] == 1)
check("“用户上传的数据”仍计入", trace_of("用户上传的数据缺少字段。")["count"] == 1)

print("裁定 3：带编号标准的依据句不计入")
check("“依据 GB/T 12325 编写”不计入", trace_of("本节依据 GB/T 12325 编写。")["count"] == 0)
check("“依据 ISO 9001 编写”不计入", trace_of("本节依据 ISO 9001 编写。")["count"] == 0)
check("“依据 DB44/T 1234 编写”不计入", trace_of("本节依据 DB44/T 1234 编写。")["count"] == 0)
check("“依据 Q/GDW 1234 编写”不计入", trace_of("本节依据 Q/GDW 1234 编写。")["count"] == 0)
check("“依据 T/CEC 1234 编写”不计入", trace_of("本节依据 T/CEC 1234 编写。")["count"] == 0)
check("“依据 JGJ 16 编写”不计入", trace_of("本节依据 JGJ 16 编写。")["count"] == 0)
check("“依据 CJJ 34 编写”不计入", trace_of("本节依据 CJJ 34 编写。")["count"] == 0)
check("“依据 CECS 102 编写”不计入", trace_of("本节依据 CECS 102 编写。")["count"] == 0)
check("无编号“依据行业规范编写”仍计入", trace_of("本节依据行业规范编写。")["count"] == 1)
check("无编号“参考企业标准整理”仍计入", trace_of("本节参考企业标准整理。")["count"] == 1)
check("“依据 需求文档.md 编写”仍计入", trace_of("本节依据 需求文档.md 编写。")["count"] == 1)

print("裁定 4：分项 f 扩到全句，配额不变")
check("段中“你会发现”被抓到（f 分项）",
      any(h["kind"] == "f" and "你会" in h["sample"] for h in r26b["body_hits"]))
check("bad_trace 正文级第 26 条为 3、总数 7",
      len(r26b["body_hits"]) == 3 and r26b["count"] == 7)
check("标题级计数不受正文扩界影响", len(r26b["heading_hits"]) == 4)

print("README 画像：按矩阵豁免第 4、6、21 条")
tmp = EX / "_tmp_profile.md"
tmp.write_text("# T\n\n甲句一。\n\n乙句一。\n\n丙句一。\n\n丁句一。\n\n"
               "这是一句足够长的句子用来凑够二十个字符以上的长度要求。这一句够短。\n",
               encoding="utf-8")
try:
    plain_p = run("_tmp_profile.md")
    readme_p = run("_tmp_profile.md", "--profile", "readme")
finally:
    tmp.unlink()
check("普通画像下第 21 条计 1", prescreen(plain_p, 21)["count"] == 1)
check("普通画像下第 4 条计 1", prescreen(plain_p, 4)["count"] == 1)
check("readme 画像下第 4、6、21 条均归零",
      all(prescreen(readme_p, n)["count"] == 0 for n in (4, 6, 21)))
check("readme 画像下不报段落同构预警",
      not any("句数相同" in w for w in readme_p["warnings"]))

print("第 25(c)：readme 画像放行仓库内真实文件")


def trace_of_p(text, profile):
    _, _, u = ts.build_units(text, "zh")
    return ts.detect_trace(u, profile)


inner = "用法见 scripts/text_stats.py 与 examples/bad_zh.md。"
check("非 readme 画像下仓库文件仍计入", trace_of_p(inner, "none")["count"] == 1)
t = trace_of_p(inner, "readme")
check("readme 画像下仓库文件不计入", t["count"] == 0)
check("放行项进 notes 并标仓库文件引用",
      any("仓库文件引用" in n["sample"] for n in t["notes"]))
check("readme 画像下不存在的文件仍计入",
      trace_of_p("参考需求文档.md 与上传的文件。", "readme")["count"] == 1)
check("readme 画像下无扩展名的生产短语仍计入",
      trace_of_p("这份稿子依据上一版整理。", "readme")["count"] >= 1)

print("R：同义族合并计数")


def class_hits(text, no):
    _, _, u = ts.build_units(text, "zh")
    spec = [s for s in ts.CLASS_SPECS if s["no"] == no][0]
    rx = re.compile("|".join(f"(?:{p})" for p in spec["zh"]))
    return sum(len(rx.findall(x["text"])) for x in u)


check("第 13 条族计数：研究显示 + 众所周知 = 2",
      class_hits("研究显示该方法更快。众所周知，缓存分层有效。", 13) == 2)
check("“数据表明（见表 3）”不计入", class_hits("数据表明（见表 3）该方案更稳。", 13) == 0)
check("“数据表明”无出处仍计入", class_hits("数据表明该方案更稳。", 13) == 1)
check("“换言之：缓存淘汰最久未用的条目”不计入",
      class_hits("换言之：缓存淘汰最久未用的条目。", 17) == 0)
check("“换言之，系统更稳定了”计入", class_hits("换言之，系统更稳定了。", 17) == 1)
check("第 17 条族计数：因此 / 由此可见 / 从而 = 3",
      class_hits("因此方案可行。由此可见成本可控。从而缩短交付周期。", 17) == 3)
check("“可见光”不误命中第 17 条", class_hits("可见光波段辐照稳定。", 17) == 0)
check("bad_zh 第 17 条族计数为 3", prescreen(bad, 17)["count"] == 3)

print("口径收尾：族表边界与单收词")
check("“数据显示（见表 2）”不计入", class_hits("数据显示（见表 2）该方案更稳。", 13) == 0)
check("“数据显示”无出处仍计入", class_hits("数据显示该方案更稳。", 13) == 1)
check("“数据表明（图 4 所示）”不计入", class_hits("数据表明（图 4 所示）该方案更稳。", 13) == 0)
check("“上文补充了第三个条件”计入第 8 条",
      class_hits("上文补充了第三个条件。", 8) == 1)
check("“下一节另有说明”计入第 8 条", class_hits("下一节另有说明。", 8) == 1)
check("“可见性”不误命中第 17 条", class_hits("系统可观测性包含日志可见性。", 17) == 0)
spec15 = [s for s in ts.CLASS_SPECS if s["no"] == 15][0]
rx15en = re.compile("|".join(f"(?:{p})" for p in spec15["en"]))
check("英文 Notably / Importantly 单收命中",
      len(rx15en.findall("Notably, the result holds. Importantly, it repeats.")) == 2)

print("第 27 条：校对与版式硬伤为人工项")
r27 = prescreen(bad, 27)
check("第 27 条在预筛表中，名称为校对与版式硬伤",
      r27["name"] == "校对与版式硬伤")
check("第 27 条标为人工、count 为 None",
      r27["count"] is None and "需人工" in r27["note"])
light = run("bad_zh.md", "--light")
check("轻量档包含第 27 条人工项",
      any(x["no"] == 27 and x["count"] is None for x in light["prescreen"]))

print("第 10 条：显式枚举与报数式总括")


def enum_count(text, lang="zh"):
    return ts.detect_enumeration(ts.build_units(text, lang)[2], lang)["count"]


for text in [
    "二十七类缺陷各配计数规则与改写示例。",
    "技能用在两个时点：动笔前当检查表。",
    "二十七类分七组。",
    "只有 SKILL.md 常驻，三份参考文件与两个脚本按需读取。",
    "七类画像：学术论文、技术报告。",
]:
    check(f"中文报数式总括命中：{text[:18]}", enum_count(text) == 1)

for text in [
    "报告含十二张表与四类标记，并覆盖三组对照材料。",
]:
    check("同句多个数量框架只计 1 处", enum_count(text) == 1)

for text in [
    "实验设置三组对照，每组 10 个样本。",
    "这个模型分三层，每层有四条分支。",
    "第 5 类、第 7 类与第 27 类留给人工。",
]:
    check(f"中文数量事实不误报：{text[:18]}", enum_count(text) == 0)

for text in [
    "The skill works at two points: a checklist before drafting.",
    "The report has twelve tables and four marker types.",
    "The three reference files and the two scripts are read on demand.",
    "Seven profiles: academic papers and technical reports.",
    "Six of the twelve rules carry most violations.",
]:
    check(f"英文报数式总括命中：{text[:28]}", enum_count(text, "en") == 1)

for text in [
    "Data comes from three sources and enters the same field schema.",
    "Python 3, tested on 3.13. Standard library only.",
]:
    check(f"英文数量事实不误报：{text[:28]}", enum_count(text, "en") == 0)

tmp_enum = EX / "_tmp_class10_enum.md"
tmp_enum.write_text("本节介绍三个步骤：清洗、编码与归一化。\n", encoding="utf-8")
try:
    data_enum = run_file(tmp_enum)
finally:
    if tmp_enum.exists():
        tmp_enum.unlink()
r8_enum = prescreen(data_enum, 8)
r10_enum = prescreen(data_enum, 10)
check("第 8 条同句归入第 10 条且不计数",
      r8_enum["count"] == 0
      and any("已归入第 10 条" in h["sample"] for h in r8_enum["hits"]))
check("第 10 条报数式总括计 1 处", r10_enum["count"] == 1)

print(f"\n结果：{PASS} 通过，{FAIL} 失败")
sys.exit(1 if FAIL else 0)
