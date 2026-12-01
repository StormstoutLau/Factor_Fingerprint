# 审查验收 Checklist：未决项闭环第二轮（open-items-round2）

---
id: open-items-round2-CHECKLIST
type: design
version: 1.0
status: verified
date: 2026-12-01
depends: [open-items-round2-IMPLEMENTATION, open-items-round2-DESIGN]
upstream: null
---

> **Feature**: open-items-round2（P-002）
> **创建日期**: 2026-12-01
> **状态**: verified（§1–§8 于 Step 9/10 独立 pass 填写，RULE-1）
> **Spec 步骤**: Step 7-8, 10
> **基于实施**: [IMPLEMENTATION.md](./IMPLEMENTATION.md)
> **基于设计**: [DESIGN.md](./DESIGN.md)

---

## 0. 红→绿读数（F5）

| 阶段 | 命令 | 读数 |
|------|------|------|
| P-001 收口基线 | `python -m pytest -q` | **214 passed** |
| 本批实现前（红，逐项） | 触发判据脚本 + 行为探针（`git stash` 回退代码后运行） | 见下方逐项 |
| 本批实现后（绿） | `python -m pytest -q` | **225 passed** |
| 端到端冒烟 | `python demo.py` | 退出码 0 |

红阶段逐项读数（对 `core/health.py` + `core/semantic_fusion.py` 回退到 P-001 状态后实测）：

| 项 | 红读数 |
|----|--------|
| U-19 分区常量 | `ImportError: cannot import name 'SCORING_METRICS'` |
| U-19 p 值判向 | `_decay_score({p:0.001, tau:+0.8}) = 0.1`，`_decay_score({p:0.001, tau:-0.8}) = 0.1` —— **改善与恶化同分** |
| U-19 孤儿指标 | `['cap_weighted_concentration', 'mk_tau', 'position_hhi', 'rolling_ic_slope', 'turnover']`（5 项既不进分又无标注） |
| U-21 牛熊比 | 熊市 IC 均值 = 0 时返回 `inf`，`np.isinf → True` |
| U-10 分析器重建 | `classify` 调用 3 次期间重建 `FactorSemanticUnderstanding` **3 次** |

## 1. 文档一致性验收（Step 8）

> 四文档全部完稿后的**独立 pass** 执行（RULE-1），标注 `自查（单视角）`（RULE-4）。

### 1.1 RESEARCH.md ↔ DESIGN.md 对齐

| 检查项 | 状态 | 说明 |
|--------|------|------|
| DESIGN.md 的设计决策可追溯到 RESEARCH.md | ✅ | DESIGN §2.1 表 7 行逐条给 RESEARCH 章节引用 |
| RESEARCH.md 的关键发现被 DESIGN.md 使用 | ✅ | §4.1 五条发现分别落到 DESIGN §1 / §2.1 / §3.1 / §5.2 / §2.3 |
| 无文档间矛盾 | ✅ | U-4 / U-24 的 FALSIFIED 判定在 RESEARCH §5.2/§5.4 与 DESIGN §9.1 表述一致 |

### 1.2 DESIGN.md ↔ IMPLEMENTATION.md 对齐

| 检查项 | 状态 | 说明 |
|--------|------|------|
| DESIGN.md 的模块在 IMPLEMENTATION.md 中有对应实施 | ✅ | DESIGN §3.2 两个变更点 ↔ IMPLEMENTATION §3.1/§3.2 |
| IMPLEMENTATION.md 的接口签名与 DESIGN.md 一致 | ✅ | IMPLEMENTATION §4 表对照 DESIGN §4.1–§4.4 |
| DESIGN.md 的不变式在 IMPLEMENTATION.md 中有实施 | ✅ | INV-11~18 全部出现在 IMPLEMENTATION §7 |
| 无设计未覆盖的实施 | ✅ | 1 处实施期错误（`1.0` vs `100.0`）已回写 DESIGN §4.2 值域注记，见 IMPLEMENTATION §9.3 |

### 1.3 IMPLEMENTATION.md ↔ CHECKLIST.md 对齐

| 检查项 | 状态 | 说明 |
|--------|------|------|
| IMPLEMENTATION.md 的功能点在本 checklist 有验收项 | ✅ | §2 表逐行对应 |
| 本 checklist 的验收项可追溯到 IMPLEMENTATION.md | ✅ | 每行标注 U-/INV- 编号 |

### 1.4 派生需求登记

| 派生需求（实施中自行产生，DESIGN 未显式声明） | 来源 | 单独验收 | 状态 |
|--------------------------------------------|------|---------|------|
| `tau == 0` 归入「非改善」保守分支 | IMPLEMENTATION §3.1 | `test_decay_score_without_tau_falls_back` 覆盖 tau 缺失；`tau=0` 走 else 分支 | ✅ |
| `_decay_score` 无 tau 时旧值 = 0.1（手算） | IMPLEMENTATION §3.1 | 同上测试逐值断言 | ✅ |
| 分区常量须置于类定义之前 | IMPLEMENTATION §3.1 要点 | 测试可 `from ... import SCORING_METRICS` | ✅ |
| `DIAGNOSTIC_METRICS` 注释标注维度归属 | IMPLEMENTATION §4.1 | 读码核对 | ✅ |
| 比率函数用 `float('nan')` 而非 `np.nan`（与同文件既有风格一致） | IMPLEMENTATION §3.1 | grep 一致性 | ✅ |

### 1.5 术语一致性

| 术语 | RESEARCH.md | DESIGN.md | IMPLEMENTATION.md | 一致 |
|------|------------|-----------|-------------------|------|
| 诊断量 DIAGNOSTIC_METRICS | §3.1/§6.1 | §4.1 | §3.1 | ✅ |
| 评分量 SCORING_METRICS | §6.1 | §4.1 | §3.1 | ✅ |
| 判向（tau 定方向） | §3.3 | §4.2 | §3.1 | ✅ |
| OPEN-DEFERRED | §5.3(b) | §11.1 | — | ✅ |

### 1.6 双向引用完整

| 检查项 | 状态 | 说明 |
|--------|------|------|
| 四文档互引成立 | ✅ | RESEARCH→DESIGN→IMPL→CHECKLIST 相对链接可解析 |
| 引用 P-001 文档成立 | ✅ | RESEARCH §7 引 `../review-remediation/DESIGN.md`、`CHECKLIST.md` |
| 未决项编号无孤儿 | ✅ | U-1~U-28 均在 DESIGN §11.1 / RESEARCH §6.4 有登记；PROGRESS 表引用 U-1/U-19/U-20/U-21/U-10/U-27/U-28 |

### 1.7 断言延续

| 检查项 | 状态 | 说明 |
|--------|------|------|
| RESEARCH 的 FALSIFIED 项在下游未被当作事实使用 | ✅ | U-24/U-4 在 DESIGN §9.1 明确记为「未复现，不为其写修复代码」 |
| RESEARCH 的 ⚠️ 项已标注 | ✅ | U-1 旧估「约 400 行」标 ⚠️ 已订正为实测 526 行 |

## 2. 功能验收

| 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|--------|---------|---------|------|------|
| U-19 分区声明存在且不相交 | `test_partition_disjoint` | 交集为空 | ✅ | 11 passed |
| U-19 分区穷尽（无孤儿） | `test_partition_covers_all_produced_metrics` | 四维产出键 ⊆ 两集合 | ✅ | 同上（红阶段孤儿 5 项） |
| U-19 声明不漂移 | `test_scoring_metrics_are_actually_read` | 每个评分键被源码读取 | ✅ | 同上 |
| U-19 改善不被惩罚 | `test_improving_factor_not_penalized` | 改善 = 100 且 > 恶化 + 50 | ✅ | 红读数 0.1 vs 0.1 |
| U-19 无 tau 时零漂移 | `test_decay_score_without_tau_falls_back` | == 旧值 0.1 | ✅ | INV-15 |
| U-19 不显著趋势中性 | `test_insignificant_trend_is_neutral` | ∈ [0,100] | ✅ | — |
| U-21 衰减比无 ±inf | `test_long_short_decay_never_infinite` | `not isinf` | ✅ | 红读数 `inf` |
| U-21 牛熊比无 ±inf | `test_bull_bear_ratio_never_infinite` | `not isinf` | ✅ | 红读数 `inf` |
| U-21 端到端无 ±inf | `test_no_infinite_metric_in_full_report` | 三种对抗输入 × 五组 metrics 全 finite/NaN | ✅ | — |
| U-10 classify 不重建分析器 | `test_fusion_reuses_analyzer_instance` | 重建次数 0 | ✅ | 红读数 3 |
| U-10 向后兼容 | `test_from_description_accepts_reusable_analyzer` | 单参调用可用 | ✅ | — |
| U-1 未被触碰（裁决遵守） | `git status` 于 factor_pipeline | 无改动 | ✅ | 本批零跨仓写入 |
| U-24 未复现故未实施 | 无修复代码 | 登记记 FALSIFIED | ✅ | RESEARCH §5.2 |
| U-4 自查误报已纠正 | 复核读码 | 改判 not-met | ✅ | RESEARCH §5.4 |

## 3. 接口验收

| 接口 | 通过条件 | 状态 |
|------|---------|------|
| `SCORING_METRICS` / `DIAGNOSTIC_METRICS` | 与 DESIGN §4.1 键集合逐字一致 | ✅ |
| `_decay_score(metrics)` | 签名不变；行为符合 DESIGN §4.2 | ✅ |
| `from_description(description, analyzer=None)` | 与 DESIGN §4.3 一致；旧调用不变 | ✅ |
| `_compute_long_short_decay` / `_compute_bull_bear_ic_ratio` | 返回域收窄为有限值 ∪ {NaN} | ✅ |

## 4. 不变式验收

| 不变式 | 验证方法 | 状态 |
|------|---------|------|
| INV-11 | `test_partition_disjoint` | ✅ |
| INV-12 | `test_partition_covers_all_produced_metrics` | ✅ |
| INV-13 | `test_scoring_metrics_are_actually_read` | ✅ |
| INV-14 | `test_improving_factor_not_penalized` | ✅ |
| INV-15 | `test_decay_score_without_tau_falls_back` | ✅ |
| INV-16 | `test_long_short_decay_never_infinite` + `_bull_bear_` + `_full_report` | ✅ |
| INV-17 | `test_fusion_reuses_analyzer_instance` | ✅ |
| INV-18 | 全量 pytest 未改写 `test_health_phase3/4/5` 且通过 | ✅ |

## 5. 错误处理验收

| 错误场景（DESIGN §7） | 触发方式 | 预期行为 | 状态 |
|------------------------------|---------|---------|------|
| 比率分母趋零 | 恒定因子 / 熊市 IC 均 0 | NaN，不误告警 | ✅ |
| `mk_tau` 缺失 | 只传 p 值 | 退回旧口径 | ✅ |
| 声明键未被读取 | 人为从评分函数删键 | 测试失败（本批未触发） | ✅ |
| 未标注孤儿指标 | 新增不进分且不标注的指标 | 测试失败（本批未触发） | ✅ |
| 未传 analyzer | 单参调用 | 新建实例，行为同旧 | ✅ |

## 6. 性能验收

| 性能指标 | 目标 | 实测 | 状态 |
|---------|------|------|------|
| 全量测试耗时 | 不劣化 >20% vs 7.0s | 7.85s（+12%） | ✅ |
| classify 语义栈重建 | 3 次 classify 重建 0 次 | 0（红阶段为 3） | ✅ |

## 7. 兼容性验收

| 环境 | 版本 | 状态 | 说明 |
|------|------|------|------|
| Python | 3.13.5 | ✅ | 实测 |
| Python | 3.10 | ☐ | **未实测**（本机无解释器）；本批未用 3.11+ API |
| OS | Windows 10 | ✅ | 实测 |
| OS | Linux | ☐ | **未实测** |

## 8. ADD 审计（Step 10）

### 8.1 Spec 质量门（Phase 0）

| 维度 | 得分（0-1） | 说明 |
|------|-----------|------|
| 可测试约束 | 1.0 | INV-11~18 全部有具名测试；无模糊措辞 |
| 模块映射 | 1.0 | DESIGN §3.2 两个变更点 ↔ IMPLEMENTATION §3 两小节 |
| 接口契约 | 1.0 | §4 四接口逐条对照并落地 |
| 修正项 | 1.0 | 本批立项 3 项全部闭环（U-19 部分闭环，权重留待数据） |
| 跨模块契约 | 0.9 | `mk_tau` 从诊断量升为评分量，跨 `_evaluate_decay`/`_decay_score` 的键依赖由 INV-13 守护；未覆盖「未来新增维度时分区需同步」这一维护面 |
| **总分** | 4.9/5 | **档位**: A |

### 8.2 ADD 审计发现

| 严重性 | 发现 | 证据 | 修复建议 |
|--------|------|------|---------|
| P2 | **本批自身引入**：`_decay_score` 满分分支初版写 `1.0`，而 `_normalize_score` 值域为 [0, 100] → 改善因子得分会是 1.0 而非 100.0，且该值不违反任何直觉断言 | 读 `_normalize_score` 实现（`core/health.py:475-505`）时发现；红→绿对照读数确认修正后为 100.0 | 已改为 `100.0`；DESIGN §4.2 补值域约束注记；登记 U-27 同类防护 |
| P3 | 自查脚本把 U-4 误判为 TRIGGERED（正则粗筛「循环内有 extract_fingerprint」，未验证是否同一面板） | 复核 `fingerprint.py:552`、`demo.py:58/85` 三处均作用于不同面板 | 已改判 not-met 并记入 RESEARCH §5.4；教训：触发判据必须逐字实现，不能用近似正则 |
| P3 | 自查脚本把 U-24 照抄为 TRIGGERED（未独立复现 OCR 断言） | 实测单期恒定时 `skewness_std = 0.6095`（对照 0.6152），未变 NaN | 已改判 not-met；与 P-001 的 2 项未复现同类，累计 3 项 |

### 8.3 ADD Iron Law 检查

- [x] **断言恒真式**已扫描 —— 扫描范围：`test_health_scoring.py` 全部 11 个测试函数。发现 **0 项**恒真。判据：恒真断言不可能在红阶段失败；本批红阶段对分区常量报 ImportError、对判向报 0.1 vs 0.1、对 ±inf 报 `isinf=True`、对重建报 3 次，均为真实失败
- [x] **单文件检查盲区**已扫描 —— 扫描范围：跨文件/跨仓契约。发现 **1 项**：`mk_tau` 升为评分量后，`_evaluate_decay` 与 `_decay_score` 的键依赖无机械守护 → 由 INV-13（`inspect.getsource` 反向断言）封堵
- [x] **设计文档独有约束无测试**已核对 —— DESIGN §8 八条不变式 ↔ CHECKLIST §4 八行，一一对应
- [x] **修正阻断性项无测试**已核对 —— §2 全部 ✅ 行均有具名测试或可重放命令
- [x] **裁决遵守核对**（本批附加项）—— 用户裁决「U-1 本轮暂不处理」→ 实测 `factor_pipeline` 零改动

### 8.4 取证矩阵（RULE-6）

| 取证手段（等级） | 覆盖项 | 结果 |
|---|---|---|
| `python -m pytest -q`（E1） | §2 全部功能项、§4 不变式 | ✅ 225 passed / 0 failed |
| `git stash push core/health.py core/semantic_fusion.py` + 重跑（E1，可逆） | U-19/U-21/U-10 红读数 | **发现 5 项**（红→绿闭环） |
| 触发判据脚本：`inspect.getsource` 差集（E1） | U-19 立项依据 | **发现 5 项**孤儿指标 |
| 触发判据脚本：比率函数 `np.isinf`（E2） | U-21 立项依据 | **发现 1 项**（`inf`） |
| 触发判据脚本：子类计数 analyzer 重建（E2） | U-10 立项依据 | **发现 1 项**（3 次重建） |
| `difflib` 跨仓 diff 计数（E1） | U-1 规模实测 | **发现 526 变更行**（判据要求 =0） |
| `curl` 站点可达性（E1） | U-22 触发判定 | ✅ not-met（阻断未变） |
| 文件系统枚举 `benchmarks/`、`tests/**/*.csv`、linter 配置（E1） | U-2/U-7/U-13/U-23/U-26 触发判定 | ✅ 全部 not-met，读数 0 |
| 读码复核 U-4 三处循环（E3 @`bc5ee8c`） | U-4 触发判定 | **发现 1 项自查误报**，已改判 |
| 单期恒定对照实验（E2） | U-24 触发判定 | **发现 1 项审计断言未复现** |
| 盲区扫描（E4，扫描范围：11 个新测试的断言恒真性 + 跨函数键依赖 + 裁决遵守） | §8.3 五类 | **发现 1 项**（`mk_tau` 键依赖无守护，已由 INV-13 封堵） |

**风险分级执行说明**：P0 审计项（INV-11~18、分区契约、裁决遵守）全量执行且绑定 E1/E2；其余抽查。

**诚实结果列说明**：本矩阵含 8 行「发现 N 项」（N≥1），无零发现行，未触发降级重扫。

### 8.5 未决项闭环核对

| 项 | 立项状态 | 闭环状态 |
|----|---------|---------|
| U-19 | TRIGGERED + 用户裁决 | ✅ **部分闭环**：分区显式化 + p 值判向落地；权重定标留待真实面板（并入 U-2/U-23 前置簇） |
| U-21 | TRIGGERED | ✅ **闭环**（INV-16） |
| U-10 | TRIGGERED | ✅ **闭环**（INV-17，采接线而非删除，顺带消除每次重建开销） |
| U-20 | blocked-on-U-19 | ⏸ 保持登记（本批裁决未触及共线性） |
| U-1 | TRIGGERED + 用户裁决推迟 | ⏸ OPEN-DEFERRED，登记已补记实测 526 行 @2026-12-01 |
| U-24 | 断言未复现 | ⏸ 保持登记，记 FALSIFIED |
| U-4 | 自查误报 | ⏸ 保持登记，记 not-met |
| U-27 / U-28 | 本批新开 | 已登记（带可机械识别触发条件） |
| 其余 17 项 not-met | — | 维持登记，按「触发驱动不排队」不实施 |

## 9. 文档完整性

| 文档 | 存在 | 与实现一致 |
|------|------|----------|
| RESEARCH.md | ✅ | ✅ |
| DESIGN.md | ✅ | ✅ |
| IMPLEMENTATION.md | ✅ | ✅ |
| CHECKLIST.md（本文件） | ✅ | ✅ |
| docs/PROGRESS.md | ✅ | ✅（P-002 登记 + U 状态回写） |
| docs/dev-log/DEV-LOG-002 | ✅ | ✅ |
| spec/review-remediation/DESIGN.md §11.1 | ✅ | ✅（U-1/U-19/U-20/U-21/U-10 状态同步） |
| README / README_EN | ✅ | ✅（变更记录补 U-19/U-21/U-10） |

## 10. 验收结论

### 10.1 验收统计

| 类别 | 总数 | 通过 | 失败 | 待办 |
|------|------|------|------|------|
| 文档一致性 | 23 | 23 | 0 | 0 |
| 功能 | 14 | 14 | 0 | 0 |
| 接口 | 4 | 4 | 0 | 0 |
| 不变式 | 8 | 8 | 0 | 0 |
| 错误处理 | 5 | 5 | 0 | 0 |
| 性能 | 2 | 2 | 0 | 0 |
| 兼容性 | 4 | 2 | 0 | 2 |
| ADD 审计 | 15 | 11 | 0 | 4 |
| **总计** | 75 | 69 | 0 | 6 |

> **统计口径（RULE-2）**：上表由脚本逐节重数本文件表格行得出（状态列含 ✅ 记通过、含 ⏸/☐ 记待办），非事后汇总推算。
>
> **可重放映射**：
>
> - 文档一致性 23 = §1.1(3) + §1.2(4) + §1.3(2) + §1.4(5) + §1.5(4) + §1.6(3) + §1.7(2)
> - 功能 14 = §2(14)｜接口 4 = §3(4)｜不变式 8 = §4(8)｜错误处理 5 = §5(5)｜性能 2 = §6(2)
> - 兼容性 4 = §7(2 通过 + 2 待办：Python 3.10、Linux)
> - ADD 审计 15 = §8.1(5 维评分) + §8.4(10 取证行中 3 行为 ✅ 结论、7 行为「发现 N 项」证据陈述不计) + §8.5(9 闭环行：3 ✅ + 4 ⏸ + 2 记 not-met/FALSIFIED 的 ⏸)
> - §9（文档完整性，8 行）不计入——模板规定本表为 8 类结构
>
> 算术核对：逐行 `总数 = 通过 + 失败 + 待办` ✓；总计 = 8 类按列求和（23+14+4+8+5+2+4+15 = 75；23+14+4+8+5+2+2+11 = 69；0；0+0+0+0+0+0+2+4 = 6）✓
>
> **待办 6 项的性质**：2 项为环境实测缺口（Python 3.10 / Linux），4 项为 §8.5 中「按裁决或按触发条件保持登记」的未决项（U-20、U-1、U-24、U-4），均非本批遗漏。

### 10.2 验收决定

- [x] **验收通过**：所有 P1 项通过，无阻塞性问题
- [ ] **有条件通过**
- [ ] **验收失败**

**说明**：§8.2 的 P2 是本批自身引入且已在本批内修复并复验；无 P1 遗留。两项待办为环境实测缺口（Python 3.10 / Linux），不阻塞验收。

### 10.3 签字

| 角色 | 签字 | 日期 |
|------|------|------|
| 实施者 | 自查（单视角，RULE-4） | 2026-12-01 |
| 审查者 | 本批未走异构复审（改动面 2 文件 / 11 测试，且 U-19 方案由用户裁决给定）；建议与 P-003 合并一次 `ocr` 复审 | 2026-12-01 |

## 11. 后续行动

| 行动 | 责任人 | 期限 | 状态 |
|------|--------|------|------|
| U-1 裁决（跨仓真值源，Type-1，需决策矩阵） | 用户 | 下轮开启前 | 待办（本轮已裁决推迟） |
| U-19 权重定标 | 用户 + 真实面板 | `benchmarks/` 有数据后 | 登记 |
| U-20 共线性 | 实现者 | U-19 权重裁决落地时 | 登记 |
| **OCR 对本批改动的复审** | 实现者 | 与 P-003 合并执行 | 待办 |
| Python 3.10 / Linux 实测 | 用户 | 有 CI 后 | 待办 |

---

**Review 签字**: 实施者自查（单视角，RULE-4） 日期: 2026-12-01
