# deepseek-guard

中文名鱼八股守护者。技能标识、目录名与 frontmatter 的 `name` 均为 deepseek-guard。

A writing-discipline skill for Chinese and English documents. Twenty-seven defect classes, each with a counting rule and a repair example, plus a script that performs the counting.

面向中英文文档的写作纪律技能。二十七类缺陷各配计数规则与改写示例，机械计数交给脚本。

## Overview / 概述

The skill works at two points: a checklist before drafting, a report after. The report has twelve tables and four marker types; repairs wait for a ruling.

技能用在两个时点：动笔前当检查表，成稿后出报告。报告含十二张表与四类标记，修复等裁定。

The classes sit in seven groups: sentence pattern (1–7), meta-discourse (8–10), lists and attribution (11–13), endings and value claims (14–15), wording and format (16–20), rhythm and terminology (21–24), delivery hygiene and register (25–27). Twenty-four of them run on a regex or a structural detector. Classes 5, 7 and 27 stay manual.

二十七类分七组，编号连续。二十四类由正则或结构检测器处理，第 5 类（格言腔）、第 7 类（直译腔）与第 27 类（校对与版式硬伤）留给人工。

## Requirements / 环境要求

Python 3, tested on 3.13. Standard library only. Input is UTF-8 text; a decode failure falls back to GB18030.

Python 3，3.13 下测过，只用标准库。输入为 UTF-8，解码失败回退 GB18030。

## Installation / 安装

Drop the directory under the skills root; the folder name and the frontmatter `name` should agree.

目录放进技能根目录，目录名与 frontmatter 的 `name` 保持一致。

```
<skills-root>/deepseek-guard/
```

`SKILL.md` loads every time. The three reference files and the two scripts are read on demand.

只有 `SKILL.md` 常驻，参考文件与脚本按需读取。

## Usage / 用法

- Pre-draft: classify the document, take that profile's high-frequency list, write under it. 写作前：判文体，取该画像的高发清单，带着约束写。
- Audit: run the script, fill the tables from its output, mark what cannot be verified. A request without repair stops at the report. 审计：跑脚本，据输出填表，标出不可核实的部分；不要求修复就停在报告。
- Quick check: one pass over a short text with `--light`. 快检：单段或短材料走 `--light`。

| Parameter | 作用 |
|---|---|
| `--lang zh\|en\|auto` | 指定或自动判定语言，默认 auto |
| `--json` | JSON 输出，供代理读取 |
| `--light` | 五类高发项、25 条全分项、26 条仅标题、27 条人工清单 |
| `--profile readme` | README 惯例标题白名单，并按矩阵豁免第 4、6、21 条 |

```
python scripts/text_stats.py draft.md
python scripts/text_stats.py draft.md --json
python scripts/text_stats.py draft.md --light
python scripts/text_stats.py README.md --profile readme
```

Text output runs in eight sections. Sentence length, paragraph length with fingerprints, and metaphor density open it; the heading sequence with its table-of-contents verdict follows; the last block is the screening table, role-word notes, pending terms, and warnings. A warning marked 判据 holds by definition and can be acted on; one marked 提示 comes from an uncalibrated threshold and asks for a second look.

文本输出八段：先是句长、段长与指纹、比喻密度，其后是标题序列与目录测试，末尾是预筛表、角色词备注、待核对术语与两类预警。标“判据”的按定义成立，可直接处理；标“提示”的阈值未校准，只提示复核。

## Checks / 检查项

| Group | Classes | Content / 内容 |
|---|---|---|
| A 句式 | 1–7 | 对偶过载、纠正式两句框架、同构连排、戏剧性节奏、格言腔、段尾免责、直译腔；balanced pairs, corrective frames, repeated skeletons, dramatic rhythm, aphorism, disclaimer tails, translationese |
| B 元话语 | 8–10 | 只宣告功能的元话语、冒号清单句、显式枚举；announcements about the text, colon lists, overt enumeration |
| C 列表与引用 | 11–13 | 伪列表、无编号材料的序数索引、空洞归因；lists replacing argument, ordinal references, hollow attribution |
| D 结尾与价值 | 14–15 | 强行升华、强制上价值；forced uplift, inflated importance |
| E 词语与格式 | 16–20 | 名词化堆叠、连接词过载、语域不一致、数字格式不统一、名词串复用；nominalization, connector overload, register clash, unit inconsistency, repeated noun strings |
| F 节奏与术语 | 21–24 | 节奏同构、术语来源不可辨识、现实性、比喻过载；uniform rhythm, coined terms, impossible claims, metaphor overload |
| G 交付卫生与口吻 | 25–27 | 工作流痕迹与来源污染、教学腔、校对与版式硬伤；production traces, teaching register, proofreading and layout defects |

Class 22 asks whether a term was coined, not whether a reader would follow it. A coinage is allowed for a concept, declared at first use; derived packaging such as `××性` or `××化` gets no exemption. Class 25 governs deliverables only.

第 22 条只判“是不是新造”，不判“读者看不看得懂”。新造只许给概念并在首现声明；`××性`、`××化` 这类派生包装不适用声明豁免。第 25 条只管交付物，改动清单、诊断表、裁定记录不在其列。

## Document profiles / 文档画像

Seven profiles: academic papers, technical reports, code comments, manuals and READMEs, slides and notes, proposals and plans, email and notices. Each matrix cell reads 适用, 收紧, 放宽 or 不适用; a relaxed cell states its width.

七类画像：学术论文、技术报告、代码注释、说明书与 README、幻灯片与讲稿、方案与计划书、邮件与通知。矩阵每格取“适用、收紧、放宽、不适用”，放宽处写明宽度。

The README profile whitelists eleven conventional headings for class 26. Headings only; body text gets no exemption.

README 画像对第 26 条放行 11 个惯例标题：Getting started、Installation、Quick start、How it works、FAQ、Troubleshooting、Usage、安装、快速开始、常见问题、故障排查。白名单只管标题，正文不豁免。

## Report format / 诊断表与流程

Twelve tables cover class findings, rhythm, terminology, reference, attribution, reality, metaphor, endings, protected content, markers, workflow traces, headings and register. Markers are `[SOURCE NEEDED]`, `[TERM]`, `[FACT CHECK]`, `[AMBIGUOUS]`. `[TERM]` and `[FACT CHECK]` stay in the record document and do not appear in the deliverable.

十二张表覆盖逐类检查、节奏、术语、指称、归因、现实性、比喻、结尾、保护内容、标记、工作流痕迹、标题与口吻。四类标记：`[SOURCE NEEDED]`、`[TERM]`、`[FACT CHECK]`、`[AMBIGUOUS]`。`[TERM]` 与 `[FACT CHECK]` 记在记录文档，不写进交付件。

Six steps in fixed order: diagnose, summarize markers, take rulings, rewrite whole paragraphs, list before/after pairs, re-run the tables. A pure audit ends at step two. Material under 500 characters, a single paragraph, or a request for speed goes to the light track.

六步顺序固定：诊断、汇总标记、取裁定、整段重写、列 before/after、复跑表。纯审计在第二步结束。材料短于 500 字、只有单段、或用户要快，走轻量档。

## Protected content / 保护规则

十二条里，六条承担了大部分违规：

- 数字、单位、日期、版本、命令、路径照原样，可疑只标不改。
- 限定语可以移位，不可以消失。
- hedging 不漂强度，`may` 不改 `will`。
- 引用、标记、编号及其顺序不动。
- 承担唯一机制解释的比喻，先补直陈再删。
- 删生产痕迹时，把它承载的约束留下。

Numbers, units, dates, versions, commands and paths stay as written. Qualifiers may move, and they do not vanish. Hedging keeps its strength. Citations, markers and their order stay put. A metaphor that carries the only explanation gets a plain statement first. Removing a production trace keeps the constraint it carried.

## Model fit / 模型适配

规则写成结构判据，不靠品味。这个形态优先适配 DeepSeek：中文长文本加密集规则，是指令遵循最稳的场景；多数类别可归结为“正则命中 + 上下文归类”。

The rules are structural, not taste-based. That suits DeepSeek first: long Chinese documents under dense rules, where most classes reduce to a regex hit plus a context call.

Qwen 系列本地模型也适配，小参数量版本同样可用。每条判据短且独立，工作可按节切开，计数交给脚本，模型只做上下文判定与改写；7B 到 14B 离线能出可用的表。

Qwen-series local models fit for a different reason: short independent criteria, work split by section, counting delegated to the script. A 7B to 14B model offline can produce a usable table.

No script means two likely misses on small models: class 21 needs a comparison across paragraphs, class 23 needs a reality check. They also accept a confident source claim, so `[SOURCE NEEDED]` is mandatory output.

不跑脚本时，小模型容易漏掉第 21 条与第 23 条，这两项要跨句比较；它们同时容易接受听起来可信的来源说法，`[SOURCE NEEDED]` 列为必出项，不给省略。

## Repository layout / 目录结构

```
deepseek-guard/
├── SKILL.md
├── references/
│   ├── pattern_reference.md     27 类定义、配额、改写示例、12 条保护规则
│   ├── doc_profiles.md          7 类画像、适用矩阵、高发清单
│   └── audit_checklist.md       12 张表头、六步格式、轻量档
├── scripts/
│   ├── text_stats.py            预筛与统计，支持 JSON
│   └── calibrate.py             两组材料比阈值
├── examples/
│   ├── bad_zh.md  good_zh.md                        中文对照
│   ├── bad_en.md  good_en.md                        英文对照
│   ├── bad_trace_zh.md  good_trace_zh.md            第 25、26 条对照
│   └── 写作任务样例.md                               写作提示词与自检提示词
└── tests/
    └── test_stats.py            材料断言
```

## Self-check / 自检

```
python tests/test_stats.py
```

The suite pins both fixture pairs in Chinese and English, the class 25/26 pair, the whitelist in both states, the class 8 and 26(b) de-duplication, both author structures, the compound-noun entries for 用户, the numbered-standard exemption, and the manual entry for class 27.

断言覆盖四组对照材料：中文与英文的 bad/good 对、第 25/26 条的 bad/good 对。另有对白名单两种状态、第 8 条与第 26(b) 的句级去重、“作者”两结构、“用户”复合名词、第 25(f) 编号标准例外与第 27 条人工项的固定。

`calibrate.py` compares two labeled corpora. No corpus ships with the repo, so table thresholds stay advisory.

`calibrate.py` 拿两组同体裁材料比阈值，看某个指标能否分开。仓库不带语料，表里阈值只作复核提示。

## Known limitations / 边界

| Limitation | 边界 |
|---|---|
| Variance thresholds are advisory, never a verdict. | 句长方差、变异系数、段长极差未校准，只作提示，不判超限。 |
| Role words are candidates; a bare 作者认为 stays undetermined. | 角色词“用户”“作者”只是候选，判定归人工；裸“作者认为”保持“指向待定”。 |
| Term splitting can cut inside a word; fragments are listed, not counted. | 术语切分可能切在词中间，出现“池簇温度”这类残片，只列不计数。 |
| Classes 5, 7 and 27 have no detector. | 第 5、7 类没有检测器，需要一个懂文体的读者；第 27 类没有检测器，按六项清单人工核对。 |
| The standard-number exemption passes on structure, not truth. | 第 25(f) 的编号标准例外按结构放行，不核真伪；伪造标准号归第 23 条。 |
| A bilingual file is scanned as one language; run each separately when terms matter. | 中英混排只按一种语言扫描，英文连字符词会整批进入第 22 条候选。 |

## License / 许可证

Source-available under the MIT + No Capture License (MITNC-1.1). See [LICENSE](LICENSE).

源码可用，采用 MIT + No Capture License（MITNC-1.1），见 [LICENSE](LICENSE)。
