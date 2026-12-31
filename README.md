# deepseek-guard

The Chinese name is 鱼八股守护者. The skill identifier, directory name, and frontmatter `name` are all deepseek-guard.

中文名为 “鱼八股守护者”。技能标识、目录名与 frontmatter 的 `name` 均为 deepseek-guard。

A writing-discipline skill for Chinese and English documents. It catches recurring writing defects with countable checks and rewrite examples; a script handles the counting.

面向中英文文档的写作纪律技能。它用可计数的检查与改写示例处理常见写作缺陷，计数交给脚本。

## Contents / 目录



* [Overview / 概述](#overview--概述)

* [Requirements / 环境要求](#requirements--环境要求)

* [Installation / 安装](#installation--安装)

* [Usage / 用法](#usage--用法)

* [Checks / 检查项](#checks--检查项)

* [Document profiles / 文档画像](#document-profiles--文档画像)

* [Report format / 诊断表与流程](#report-format--诊断表与流程)

* [Protected content / 保护规则](#protected-content--保护规则)

* [Model fit / 模型适配](#model-fit--模型适配)

* [Repository layout / 目录结构](#repository-layout--目录结构)

* [Self-check / 自检](#self-check--自检)

* [Known limitations / 边界](#known-limitations--边界)

* [License / 许可证](#license--许可证)

## Overview / 概述

Before drafting, use the skill as a checklist; after drafting, run it for a diagnostic report. Repairs wait for a ruling.

动笔前用它约束写法，成稿后用它出诊断报告。修复等裁定。

The checks run from sentence patterns to delivery hygiene (see [Checks / 检查项](#checks--检查项)). Most run on a regex or a structural detector; classes 5 (aphorism), 7 (translationese) and 27 (proofreading and layout defects) stay manual.

检查从句式一直覆盖到交付卫生（见[检查项](#checks--检查项)）。多数由正则或结构检测器处理，第 5 类（格言腔）、第 7 类（直译腔）与第 27 类（校对与版式硬伤）留给人工。

## Requirements / 环境要求

Python 3, tested on 3.13. Standard library only. Input is UTF-8 text; a decode failure falls back to GB18030.

Python 3，3.13 下测过，只用标准库。输入为 UTF-8，解码失败回退 GB18030。

## Installation / 安装

Drop the directory under the skills root; the folder name and the frontmatter `name` should agree.

目录放进技能根目录，目录名与 frontmatter 的 `name` 保持一致。



```
<skills-root>/deepseek-guard/
```

`SKILL.md` loads every time; the reference files and scripts are read on demand.

只有 `SKILL.md` 常驻，参考文件与脚本按需读取。

## Usage / 用法



* Before drafting: classify the document, take that profile's high-frequency list, and write under its constraints.

* Audit: run the script, fill the tables from its output, and mark what cannot be verified. A request without repair stops at the report.

* Quick check: make one pass over a short text with `--light`.

* 写作前：判文体，取该画像的高发清单，带着约束写。

* 审计：跑脚本，据输出填表，标出不可核实的部分；不要求修复就停在报告。

* 快检：单段或短材料走 `--light`。

Class numbers in the parameter table refer to [pattern_reference.md](references/pattern_reference.md).

下表中的条号对应 [pattern_reference.md](references/pattern_reference.md)。



| Parameter / 参数        | Description / 作用                                                                                                                                                         |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `--lang zh\|en\|auto` | Set or auto-detect the language; default: auto. 指定或自动判定语言，默认 auto。                                                                                                       |
| `--json`              | Emit JSON for agent consumption. 输出 JSON，供代理读取。                                                                                                                          |
| `--light`             | The five high-frequency classes, all subchecks of class 25, title-only checks for class 26, and the manual checklist for class 27. 五类高发项、第 25 条全分项、第 26 条仅标题、第 27 条人工清单。 |
| `--profile readme`    | Apply the README heading whitelist and waive classes 4, 6 and 21 per the profile matrix. README 惯例标题白名单，并按矩阵豁免第 4、6、21 条。                                                |



```
python scripts/text_stats.py draft.md
python scripts/text_stats.py draft.md --json
python scripts/text_stats.py draft.md --light
python scripts/text_stats.py README.md --profile readme
```

Text output opens with sentence length, paragraph length with fingerprints, and metaphor density, followed by the heading sequence with its table-of-contents verdict. It ends with the Table 1 screening table, optional class 25 role-word notes, pending terms for review, criterion warnings, and advisory indicators. A warning marked 判据 holds by definition and can be acted on; one marked 提示 comes from an uncalibrated threshold and asks for a second look.

文本输出先给句长、段长与指纹、比喻密度，再给标题序列与目录测试；末尾是表 1 预筛表、按需出现的第 25 条角色词备注、待核对术语、判据型预警与提示型指标。标 “判据” 的按定义成立，可直接处理；标 “提示” 的阈值未校准，只提示复核。

### Example / 示例

Running the script on `examples/bad_zh.md` produces output such as this excerpt:

对 `examples/bad_zh.md` 运行脚本，输出节选如下：



```
python scripts/text_stats.py examples/bad_zh.md
```



```
=== 表 1 预筛 ===
  8  元话语与无意义宣告句                3  节1 段1 句1｜本节介绍｜按节 3
 17  逻辑连接词误用与过载                3  节1 段1 句4｜因此｜按节 3
 21  节奏与段落同构化                  3  全文｜连续同句数 3 段
...
=== 判据型预警（同构按定义成立，命中即可判） ===
连续 ≥3 段句数相同，段落同构
```

## Checks / 检查项



| Group / 组                                 | Classes / 类 | Content / 内容                                                                                                                                             |
| ----------------------------------------- | ----------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A Sentence patterns / 句式                  | 1–7         | balanced pairs, corrective frames, repeated skeletons, dramatic rhythm, aphorism, disclaimer tails, translationese; 对偶过载、纠正式两句框架、同构连排、戏剧性节奏、格言腔、段尾免责、直译腔 |
| B Meta-discourse / 元话语                    | 8–10        | announcements about the text, colon lists, overt enumeration and count-summary patterns; 只宣告功能的元话语、冒号清单句、显式枚举与报数式总括                                        |
| C Lists and attribution / 列表与引用           | 11–13       | lists replacing argument, ordinal references, hollow attribution; 伪列表、无编号材料的序数索引、空洞归因                                                                    |
| D Endings and value / 结尾与价值               | 14–15       | forced uplift, inflated importance; 强行升华、强制上价值                                                                                                           |
| E Wording and format / 词语与格式              | 16–20       | nominalization, connector overload, register clash, unit inconsistency, repeated noun strings; 名词化堆叠、连接词过载、语域不一致、数字格式不统一、名词串复用                           |
| F Rhythm and terminology / 节奏与术语          | 21–24       | uniform rhythm, coined terms, impossible claims, metaphor overload; 节奏同构、术语来源不可辨识、现实性、比喻过载                                                               |
| G Delivery hygiene and register / 交付卫生与口吻 | 25–27       | production traces, teaching register, proofreading and layout defects; 工作流痕迹与来源污染、教学腔、校对与版式硬伤                                                            |

Class 22 asks whether a term was coined, not whether a reader would follow it. A coinage is allowed for a concept, declared at first use; derived packaging such as `××性` or `××化` gets no exemption. Class 25 governs deliverables only.

第 22 条只判 “是不是新造”，不判 “读者看不看得懂”。新造只许给概念并在首现声明；`××性`、`××化` 这类派生包装不适用声明豁免。第 25 条只管交付物，改动清单、诊断表、裁定记录不在其列。

## Document profiles / 文档画像

Profiles cover academic papers, technical reports, code comments, manuals and READMEs, slides and notes, proposals and plans, email and notices. Each matrix cell reads 适用 (applicable), 收紧 (tightened), 放宽 (relaxed) or 不适用 (not applicable); a relaxed cell states its width.

画像覆盖学术论文、技术报告、代码注释、说明书与 README、幻灯片与讲稿、方案与计划书、邮件与通知。矩阵每格取 “适用、收紧、放宽、不适用”，放宽处写明宽度。

The README profile whitelists conventional headings for class 26. Headings only; body text gets no exemption.

README 画像对第 26 条放行这些惯例标题：Getting started、Installation、Quick start、How it works、FAQ、Troubleshooting、Usage、安装、快速开始、常见问题、故障排查。白名单只管标题，正文不豁免。

## Report format / 诊断表与流程

The report contains the following tables:

报告包含以下表格：



| Table / 表 | Coverage / 内容                            |
| --------- | ---------------------------------------- |
| 1         | Class-by-class findings; 逐类检查            |
| 2         | Rhythm and paragraph statistics; 节奏与段落统计 |
| 3         | Terminology review; 术语核对                 |
| 4         | Reference integrity; 指称完整性               |
| 5         | Attribution check; 归因检查                  |
| 6         | Reality check; 现实性核验                     |
| 7         | Metaphor table; 比喻表                      |
| 8         | Ending check; 结尾检查                       |
| 9         | Protected-content check; 保护内容核对          |
| 10        | Marker summary; 标记汇总                     |
| 11        | Workflow-trace check; 工作流痕迹检查            |
| 12        | Headings and register check; 标题与口吻检查     |

Markers are `[SOURCE NEEDED]`, `[TERM]`, `[FACT CHECK]` and `[AMBIGUOUS]`. `[TERM]` and `[FACT CHECK]` stay in the record document and do not appear in the deliverable.

标记包括 `[SOURCE NEEDED]`、`[TERM]`、`[FACT CHECK]`、`[AMBIGUOUS]`。`[TERM]` 与 `[FACT CHECK]` 记在记录文档，不写进交付件。

The order is fixed: diagnose, summarize markers, take rulings, rewrite whole paragraphs, list before/after pairs, re-run the tables. A pure audit ends after diagnosing and summarizing markers. Material under 500 characters, a single paragraph, or a request for speed goes to the light track.

顺序固定：诊断、汇总标记、取裁定、整段重写、列 before/after、复跑表。纯审计止于诊断与汇总标记。材料短于 500 字、只有单段、或用户要快，走轻量档。

## Protected content / 保护规则

The rules below carry most violations:



* Numbers, units, dates, versions, commands and paths stay as written; mark anything doubtful without changing it.

* Qualifiers may move, and they do not vanish.

* Hedging keeps its strength: `may` does not become `will`.

* Citations, markers, numbering and their order stay put.

* A metaphor that carries the only mechanism explanation gets a plain statement first, then removal.

* Removing a production trace keeps the constraint it carried.

以下规则承担了大部分违规：



* 数字、单位、日期、版本、命令、路径照原样，可疑只标不改。

* 限定语可以移位，不可以消失。

* hedging 不漂强度，`may` 不改 `will`。

* 引用、标记、编号及其顺序不动。

* 承担唯一机制解释的比喻，先补直陈再删。

* 删生产痕迹时，把它承载的约束留下。

## Model fit / 模型适配

The rules are structural, not taste-based. That suits DeepSeek first: long Chinese documents under dense rules, where most classes reduce to a regex hit plus a context call.

规则写成结构判据，不靠品味。这个形态优先适配 DeepSeek：中文长文本加密集规则，是指令遵循最稳的场景；多数类别可归结为 “正则命中 + 上下文归类”。

Qwen-series local models also fit, including small-parameter versions. Each criterion is short and independent, work can be split by section, counting goes to the script, and the model handles only context calls and rewriting; a 7B to 14B model can produce a usable table offline.

Qwen 系列本地模型也适配，小参数量版本同样可用。每条判据短且独立，工作可按节切开，计数交给脚本，模型只做上下文判定与改写；7B 到 14B 离线能出可用的表。

Without the script, small models tend to miss class 21 (comparison across paragraphs) and class 23 (reality check). They also accept a confident source claim, so `[SOURCE NEEDED]` is mandatory output.

不跑脚本时，小模型容易漏掉第 21 条（需跨段比较）与第 23 条（需核对现实性）；它们同时容易接受听起来可信的来源说法，`[SOURCE NEEDED]` 列为必出项，不给省略。

## Repository layout / 目录结构



```
deepseek-guard/
├── SKILL.md
├── README.md
├── LICENSE                      MITNC-1.1
├── references/
│   ├── pattern_reference.md     class definitions, quotas, examples, protection rules / 类定义、配额、改写示例、保护规则
│   ├── doc_profiles.md          profiles, matrix, high-frequency lists / 画像、适用矩阵、高发清单
│   └── audit_checklist.md       table headers, output format, light track / 表头、输出格式、轻量档
├── scripts/
│   ├── text_stats.py            screening and statistics, JSON support / 预筛与统计，支持 JSON
│   └── calibrate.py             compare thresholds across two corpora / 两组材料比阈值
├── examples/
│   ├── bad_zh.md  good_zh.md    Chinese pair / 中文对照
│   ├── bad_en.md  good_en.md    English pair / 英文对照
│   ├── bad_trace_zh.md  good_trace_zh.md    class 25/26 pair / 第 25、26 条对照
│   └── 写作任务样例.md        writing prompts and self-check prompts / 写作提示词与自检提示词
└── tests/
    └── test_stats.py            fixture assertions / 材料断言
```

## Self-check / 自检



```
python tests/test_stats.py
```

The suite pins the Chinese and English bad/good pairs and the class 25/26 trace pair. It also pins the whitelist in both states, the class 8 and 26(b) de-duplication, the class 8 and class 10 de-duplication, class 10 count-summary patterns, both author structures, the compound-noun entries for 用户, the numbered-standard exemption, and the manual entry for class 27.

断言覆盖中文与英文的 bad/good 对照、第 25/26 条的 bad/good 对照。另固定白名单两种状态、第 8 条与第 26(b) 的句级去重、第 8 条与第 10 条的句级去重、第 10 条报数式总括的中英文候选与反例、“作者”的两结构、“用户”的复合名词、第 25(f) 编号标准例外与第 27 条人工项。

`calibrate.py` compares two labeled corpora. No corpus ships with the repo, so table thresholds stay advisory.

`calibrate.py` 拿两组同体裁材料比阈值，看某个指标能否分开。仓库不带语料，表里阈值只作复核提示。

## Known limitations / 边界



| Limitation (English)                                                                | 边界（中文）                                         |
| ----------------------------------------------------------------------------------- | ---------------------------------------------- |
| Variance thresholds are advisory, never a verdict.                                  | 句长方差、变异系数、段长极差未校准，只作提示，不判超限。                   |
| Role words are candidates; a bare 作者认为 stays undetermined.                          | 角色词 “用户”“作者” 只是候选，判定归人工；裸 “作者认为” 保持 “指向待定”。    |
| Term splitting can cut inside a word; fragments are listed, not counted.            | 术语切分可能切在词中间，出现 “池簇温度” 这类残片，只列不计数。              |
| Classes 5, 7 and 27 have no detector.                                               | 第 5、7 类没有检测器，需要一个懂文体的读者；第 27 类没有检测器，按六项清单人工核对。 |
| The standard-number exemption passes on structure, not truth.                       | 第 25 (f) 的编号标准例外按结构放行，不核真伪；伪造标准号归第 23 条。       |
| A bilingual file is scanned as one language; run each separately when terms matter. | 中英混排只按一种语言扫描，英文连字符词会整批进入第 22 条候选。              |

## License / 许可证

Source-available under the MIT + No Capture License (MITNC-1.1). See [LICENSE](LICENSE).

源码可用，采用 MIT + No Capture License（MITNC-1.1），见 [LICENSE](LICENSE)。