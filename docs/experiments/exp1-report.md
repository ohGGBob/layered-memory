# 实验一实测记录：计算机导论真实课件语料对照纯 RAG

> 记录日期：2026-12-30（Asia/Shanghai）；2026-12-31 按评审意见补充 Precision@5 分母口径与返回条数说明（指标数值未变）
> 语料来源标记：`external_corpus`（由用户提供的真实课程课件整理，非 `synthetic_smoke`）
> 本页指标表由 `layered-memory-eval --no-bench` 在隔离临时 SQLite 库中直接生成后原样摘录，未做任何人工修饰。原始语料按 [`docs/EXPERIMENTS-GUIDE.md`](../EXPERIMENTS-GUIDE.md) 红线只保存在本地私有目录，不随仓库提交。

## 一、结论速览

| 指标 | Naive Flat RAG 基线 | StudyLedger |
| --- | :---: | :---: |
| OCR 纠错后错误复发率（越低越好，n=24） | 1.0000 | 0.0000 |
| 勘误冲突最新证据命中率（越高越好，n=18） | 0.1111 | 1.0000 |
| 跨课干扰 Precision@5（越高越好，6 条查询；分母为实际返回条数，口径见第四节） | 0.3000 | 1.0000 |
| 衰减前 Prompt Token 数（n=8 条衰减笔记） | 377 | 377 |
| 90 天衰减后 Prompt Token 数 | 377 | 165 |

## 二、语料构成与来源

- **目标课程** `CS-INTRO-2026Fall`：计算机导论课件（第 1 / 2 / 5 章与「人工智能伦理」专题，4 个 `.pptx` 已解析；同目录旧版二进制 `.ppt` 未解析、未使用）。
- **干扰课程（2 门）**：`MATH-LA-2026Fall` 线性代数（4 个 `.pptx`）、`MATH-CALC-2026Fall` 高等数学（15 个 `.pptx`）。
- **抽取方式**：只读解析 `ppt/slides/slideN.xml` 的文本节点，过滤含邮箱、教师姓名、楼宇名或 ≥ 11 位数字的页面；语料不含姓名、学号、手机号、邮箱等个人信息。
- **语料文件**：`exp1_cs_intro_corpus.json`（本地私有，SHA-256 `e74f0c18df23cd972468ba1498d26fa2dd00be8076c2af15653fc5ac38816c8e`），按实验手册要求不入库。

| 字段 | 本次数量 | 方案 B 最低要求 |
| --- | ---: | ---: |
| `ocr_cases` | 24 | 20 |
| `errata_cases` | 18 | 15 |
| `target_course_notes` | 16 | 5 |
| `distractor_notes` | 110 | 100 |
| `distractor_courses` | 2 | 2 |
| `cross_course_queries` | 6 | 5 |
| `decay_notes` | 8（`permanent` 3 / 非 `permanent` 5） | 6（各至少 1） |
| `glossary` | 14 | — |

合规门禁：`--check-quotas` 返回 **READY**（退出码 0）；未替换占位符 0 处；隐私 / 密钥风险 0 项。

## 三、CLI 原样输出（`--no-bench --output`）

```markdown
# StudyLedger 可控对照评测报告

> **语料来源**：`external_corpus`  
> **诚实声明**：EXTERNAL CORPUS: Metrics reflect the exact user-supplied corpus run inside an isolated temporary database; verify provenance and sample sizes before citing.

- 运行环境：`Windows-11-10.0.26300-SP0` / Python `3.13.14`
- 样本规模：`{"ocr_cases": 24, "errata_cases": 18, "target_course_notes": 16, "distractor_notes": 110, "decay_notes": 8}`

## 一、对照指标（Naive Flat RAG vs StudyLedger）

| 指标 | Naive Flat RAG 基线 | StudyLedger |
| --- | :---: | :---: |
| OCR 纠错后错误复发率（越低越好） | 1.0000 | 0.0000 |
| 勘误冲突最新证据命中率（越高越好） | 0.1111 | 1.0000 |
| 跨课干扰 Precision@5（越高越好） | 0.3000 | 1.0000 |
| 衰减前 Prompt Token 数 | 377 | 377 |
| 90 天衰减后 Prompt Token 数 | 377 | 165 |
```

> 注：上表为 CLI 原样输出；其中「跨课干扰 Precision@5」的分母是**实际返回条数**（最多 5 条，返回 0 条时记 0），并非固定 5。本次 StudyLedger 每条查询仅返回 1 条，具体口径与换算见第四节 C 组。

## 四、分组口径与已知局限

- **A 组（OCR 纠错后错误复发率，n=24）**：每条样本先以错字摘要入库、再经 `correct_note` 修正为课件原文摘要；扁平基线同时保留「原始错字 chunk + 修正 chunk」，因此 top3 中仍会召回错字 chunk（24/24 复发）。StudyLedger 纠错后摘要被替换，L1 剥离摘要的命中视为不含错字（0/24 复发）。错字是基于真实课件文本构造的典型形近 / 同音错误，**并非学生真实拍摄或语音转写记录**。
- **B 组（勘误冲突最新证据命中率，n=18）**：新旧说法均来自课件文本与常见误解（含 MAC 地址 48 位 = 6 字节这一课件笔误的订正）；查询刻意不含术语表词形、且新旧说法词面相近，以隔离「证据裁决」而非「词面新颖性」。扁平基线无裁决机制、按先入为主命中旧说法（2/18）；StudyLedger 经 `submit_errata` 的证据版本覆盖后命中新证据（18/18）。
- **C 组（跨课干扰 Precision@5，6 条查询）**：查询围绕目标课真实笔记中与数学课共享词面的概念设计（矩阵并行计算、特征空间 / 线性变换、损失函数、批归一化、感知机 / 异或），属于**干扰压力测试而非随机抽样**。统计口径：`Precision@5 = 目标课命中数 / len(返回结果[:5])`，即分母为**实际返回条数（最多 5 条；返回 0 条时记 0）**，不是固定分母 5（实现见 `src/layered_memory/study_eval.py` 的 `run_controlled_eval`）。本次运行：扁平基线全局检索，每条查询均返回 5 条，6 条查询的目标课命中数分别为 1 / 1 / 1 / 3 / 1 / 2（合计 9/30），均值 **0.3000**；StudyLedger 在调用方 `Access.project` 作用域内检索，6 条查询**每条只返回 1 条**且均属于目标课（合计 6/6），因此均值 **1.0000** 是「返回结果的精确率」；若改用固定分母 5，则为 6/30 = **0.2000**。该数字只说明作用域隔离在这 6 条构造干扰查询上有效，**不代表每次返回 5 条命中，也不代表普遍排序性能提升或任意查询分布下的平均表现**。
- **D 组（Prompt Token 前后对比，n=8）**：3 条 `permanent: true`（经 `confirm_memory(include_summary=True)` 确认）与 5 条非永久笔记；查询「计算机」在 t0 两侧均命中 8 条、377 tokens。推进到 t0+91 天后 5 条非永久摘要被清空，StudyLedger 剩 3 条永久命中（165 tokens，减少约 56.2%），扁平基线不做衰减仍为 377 tokens。StudyLedger 侧被清空的卡片仍可被检索到但处于 L1（`summary=None`），不向 prompt 注入摘要。
- **总体局限**：单课程、单次运行、小样本（n 如上），无重复试验与显著性检验；实验三 `p_value` 保持 `null`。`examples/study_corpus_template.json` 未改动，仍按回归测试要求保持 `template_unfilled` / NOT READY。

## 五、复现命令

```powershell
layered-memory-eval --corpus exp1_cs_intro_corpus.json --check-quotas
layered-memory-eval --corpus exp1_cs_intro_corpus.json --no-bench --output exp1_report.md
```

- 运行环境：`Windows-11-10.0.26300-SP0` / Python `3.13.14`；记录分支 `my-feature`。
- CLI 生成的原始报告 `exp1_report.md`（本地私有）SHA-256：`06afe1a38b9f35bed3d713ec5d935fdec5be5f48891039832ba230ac47192ebc`。
- 尚未完成（红线）：实验二物理 OPPO 真机压测、实验三 10–15 名校园用户 48h 闭卷试点。
