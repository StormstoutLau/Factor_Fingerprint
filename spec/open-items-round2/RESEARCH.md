# 调研文档：未决项闭环第二轮（open-items-round2）

---
id: open-items-round2-RESEARCH
type: design
version: 1.0
status: verified
date: 2026-12-01
depends: [SPEC-PROCESS, review-remediation-CHECKLIST]
upstream: null
---

> **Feature**: open-items-round2（P-002）
> **创建日期**: 2026-12-01
> **状态**: verified
> **Spec 步骤**: Step 1-2
> **批次档位**: **T1**（改动命中 `core/`（运行时）+ 变更对外 `metrics` 契约语义 → Layer-1）

---

## 0. 本批定位：先做触发条件实测，再立项

SPEC_PROCESS §净收敛纪律要求每轮迭代**关闭 ≥1 项**或**新开 ≥1 项且带可机械识别的触发条件**；§批次档位 与 ADR-0010 三问要求「无触发即不实现（触发驱动不排队）」。

因此本批 Step 1 的主体工作**不是检索外部文献，而是对 P-001 遗留的 U-1~U-26 逐条执行其登记的触发条件判据**，用实测读数决定哪些可立项。这是本仓第一次把「触发驱动」从纪律条文落成可重放脚本。

## 1. 调研目标

1. U-1~U-26 中，哪些的**触发条件当前成立**（可立项）、哪些不成立（维持登记）、哪些被外部条件阻塞？
2. 触发成立者，其缺陷是否可用运行时读数**独立复现**（不照抄审计断言）？
3. 用户裁决的两项（U-1、U-19）落地形态是什么？

## 2. 调研方法

### 2.1 使用的工具

| 工具（能力类别） | 用途 | 查询 / 命令 | 结果 |
|------|------|------|------|
| `Read` / `Grep`（本仓检索） | 取回 U 清单与代码事实 | DESIGN §11.1 全量 | ✅ |
| `Bash` + `python`（运行时取证） | 逐条执行触发判据 | 触发检查脚本 ×3 | ✅ 读数见 §3 |
| `difflib`（跨仓比对） | U-1 副本差异规模 | 本仓 vs `factor_pipeline` 副本 | ✅ 526 变更行 |
| `inspect.getsource`（静态读码机械化） | U-19「不进分」判据 | 评分函数源码 vs metrics 键集合差集 | ✅ 5 项孤儿 |
| `curl`（末端通道） | U-22 站点可达性 | `en.wikipedia.org` | ❌ 仍不可达 |

**F3 降级链**：本批无需外部文献（全部判据为仓内可判定事实）→ 记「无降级」。U-22 自身的触发条件即「被阻断站点可达」，实测 `curl` 超时 → 该条 not-met，属**预期内不可用**而非通道故障。

**F1/F2**：本批全部来源为仓内文件，按规范 §契约取证字段形态「仓内 E1 以 F2 的文件版本 + 行号区间替代」：

| 来源 | 版本 / 行号 | 读取日 |
|------|------------|--------|
| `spec/review-remediation/DESIGN.md` §11.1 | P-001 产出，commit `b1661f6`，L11-L131 | 2026-12-01 |
| `core/health.py` | commit `bc5ee8c`，L566-575 / L1254-1264 / L1338-1365 / L1531-1553 | 2026-12-01 |
| `core/semantic_fusion.py` | commit `bc5ee8c`，L137-154 / L434-438 | 2026-12-01 |
| `F:/Coding/factor_pipeline/modules/factor_fingerprint/core/fingerprint.py` | 无版本声明 → 记「无版本」，951 行 | 2026-12-01 |

### 2.2 调研范围

- **纳入**：U-1~U-26 全部 26 项的触发判据实测
- **排除**：需要外部条件（真实面板数据 / PyPI 发布 / 常驻进程 / 实盘接入）的项只做「条件是否满足」的二值判定，不实施

## 3. 调研发现

### 3.1 触发条件实测读数（26 项全量）

| 状态 | 项 | 实测读数 |
|------|----|---------|
| **TRIGGERED** | U-1 | `F:/Coding/factor_pipeline` 存在且可写；副本 `modules/factor_fingerprint/core/fingerprint.py` = 951 行，与本仓 555 行 diff = **526 变更行**（判据要求 =0） |
| **TRIGGERED** | U-19 | `inspect.getsource` 对 `_crowding_score`/`_capacity_score`/`_decay_score`/`_regime_score` 取源码，与产出 metrics 键做差集：**未参与评分 = `position_hhi`, `turnover`, `cap_weighted_concentration`, `mk_tau`, `rolling_ic_slope`**（regime 干净） |
| **TRIGGERED** | U-21 | `_compute_bull_bear_ic_ratio(ic, mkt)` 在熊市 IC 均值 = 0 时返回 **`inf`**（`np.isinf → True`）；`-inf < 0.5 → True` 证明其会穿过阈值判定 |
| **TRIGGERED** | U-10 | `self.semantic_analyzer` 在 `semantic_fusion.py` 全文出现 **1 次**（仅赋值）；子类计数实测：`classify` 调用 3 次 → 重建 `FactorSemanticUnderstanding` **3 次** |
| not-met | U-2 / U-7 / U-23 | `benchmarks/` 文件数 = **0**（无真实面板） |
| not-met | U-3 | `FactorFingerprint._fields` 无 `ar1_dispersion`（14 字段） |
| not-met | U-4 | 首轮粗筛报 TRIGGERED 为**误报**：复核 `fingerprint.py:552`（`batch_extract` 遍历不同因子）与 `demo.py:58/85`（遍历不同 `ar1_strength` 生成的不同面板），均非「同一面板重复提取」 |
| not-met | U-5 | `entity_type` 取值集合 = `['factor','metric','operator']`，未扩大 |
| not-met | U-13 | `tests/**/*.csv` 文件数 = 0 |
| not-met | U-24 | OCR 复审 R#5 断言**未被复现**：单期整截面恒定时 `skewness_std = 0.6095`（对照无恒定期的 `0.6152`），未变 NaN；`half_life` 两侧同为 NaN 且因长度不足而非恒定 |
| not-met | U-25 | 全仓无调用方赋值 `static_ar1_threshold` / `dynamic_ar1_threshold`（hits = `[]`） |
| not-met | U-26 | 无 `.pre-commit-config.yaml` / `setup.cfg` / `.flake8` / `ruff.toml`；`pyproject.toml` 无 `[tool.ruff]`/`[tool.flake8]` |
| not-met | U-16 | 首轮 JS 崩溃与本轮 U-24 断言均未复现 → 无真实抛错场景 |
| not-met | U-22 | `curl https://en.wikipedia.org/wiki/Conjugate_prior` 超时（egress 阻断未变） |
| blocked | U-20 | 触发条件 = 「U-19 裁决落地时」；本批 U-19 落地采用「标为诊断量」，**未触及共线性本身** → U-20 保持登记，倾向不变 |
| blocked | U-11 / U-12 | 需 PyPI 发布决策 |
| blocked | U-18 | 依赖 U-1（本批用户裁决为「暂不处理」） |
| not-met | U-6 / U-8 / U-9 / U-14 / U-15 | 分别需：语义召回率成为验收指标 / 常驻进程 / 同进程 jieba 共存 / 外部调用方重复传入 / 实盘接入 |
| closed | U-17 | P-001 已关闭 |

**统计**：TRIGGERED 4 项（U-1、U-19、U-21、U-10）；not-met 17 项；blocked 3 项；closed 1 项（U-17）；U-20 计入 blocked-on-U-19。

### 3.2 用户裁决（本批输入）

| 项 | 裁决 | 对设计的影响 |
|----|------|-------------|
| U-1 | **本轮暂不处理**（跨仓、Type-1，另约时间专门处理） | 本批不得改动 `factor_pipeline`；U-1 继续登记，且**其登记须补记实测差异规模**（526 行），否则下轮仍按「约 400 行差异」的旧估判断 |
| U-19 | **标为诊断量 + 修 p 值方向** | 不删除指标、不改评分权重（健康分对正常数据不变），但：① 显式声明评分/诊断分区；② `mk_trend_pvalue` 改为按 `mk_tau` 判向 |

### 3.3 U-19 的缺陷实证（比审计描述更严重）

审计原文只说「`mk_trend_pvalue` 是双侧 p 值，`best=1.0/worst=0.0` 会惩罚显著改善的因子」。实测读数：

```
改善因子（tau=+0.8, p=0.001）衰减得分 = 0.1
恶化因子（tau=-0.8, p=0.001）衰减得分 = 0.1     ← 完全相同
```

即旧实现**对趋势方向完全不敏感**——不是「改善被惩罚」，而是「改善与恶化同分」。衰减维度（decay）的核心语义就是识别恶化，该维度在显著趋势下实际失效。[置信度: ★★★★★，E2 运行时]

## 4. 综合分析

### 4.1 关键发现总结

1. **26 项中仅 4 项触发成立**，且其中 1 项（U-1）被用户裁决推迟 → 本批实际可闭环 **3 项**（U-19、U-21、U-10）。[置信度: ★★★★★]
2. **两条审计断言未被复现**（U-24 的 skew NaN、首轮 U-16 的 JS 崩溃）；一条自查误报被复核纠正（U-4）。把「审计说的」当成「已验证的」会制造无效修复。[置信度: ★★★★★]
3. **U-19 的真实严重度高于审计描述**：decay 维度对趋势方向完全不敏感，而非仅惩罚改善。[置信度: ★★★★★]
4. **触发判据中「可机械识别」的比例很高**：26 项里 19 项可用仓内脚本二值判定，无需人工。这是 §未决项登记 要求「优先可机械识别」的收益面。[置信度: ★★★★☆]
5. **U-1 是依赖图的根**：它决定后续每个修复批是否需要在两个仓各做一遍。副本 951 行 vs 本仓 555 行、diff 526 行 ⇒ 分叉仍在扩大，推迟裁决的成本是单调的。[置信度: ★★★★☆]

### 4.2 技术 landscape

「计算了但不进分」是评分系统的典型腐化形态：指标进入 `metrics` 字典（对外可见、可触发告警），但评分函数的读取集合从未同步扩张。业界对策是把「评分输入」声明为一等公民（权重表 / schema），而非靠读码约定。本批采用最小可用形态：模块级 `frozenset` 声明 + 测试断言分区穷尽且不相交。

### 4.3 研究空白

U-19 的**权重分配**（诊断量该不该进分、各占多少）仍是空白，且本批按裁决**未触及**——它需要真实面板上的健康分分布做定标，属 U-2/U-23 同一前置条件簇。

## 5. 幻觉抑制审查（Step 2 Review）

> 本节在 §1–§4 完稿后的**独立 pass** 执行（RULE-1），标注 `自查（单视角）`（RULE-4）。

### 5.1 文献验证表（F4）

本批**外部引用 = 0 条**（全部判据为仓内可判定事实）→ 按 §契约取证字段形态「F4 只在存在外部引用时触发」，本节记 **N/A + 理由：无外部来源**，不建表。

### 5.2 技术声明验证

| 声明 | 来源 | 验证状态 |
|------|------|---------|
| 5 个指标计算了但不进分 | `inspect.getsource` 差集（E1 可重放） | ✅ 已验证 |
| `mk_trend_pvalue` 双侧计分使改善/恶化同分 | 运行时读数 0.1 / 0.1（E2） | ✅ 已验证 |
| 比率函数返回 `inf` | 运行时读数 `inf`，`np.isinf=True`（E2） | ✅ 已验证 |
| `semantic_analyzer` 建而未用 | 出现次数 1 + 子类计数 3 次重建（E2） | ✅ 已验证 |
| factor_pipeline 副本 diff 526 行 | `difflib` 计数（E1） | ✅ 已验证 |
| U-24「单期恒定毁掉 skew 指标」 | 运行时读数 0.6095 vs 0.6152（E2） | ❌ **FALSIFIED**（未复现） |
| U-4「循环内重复调用同一面板」 | 逐处读码复核（E3） | ❌ **FALSIFIED**（自查粗筛误报） |
| U-1 副本「约 400 行差异」 | P-001 评审报告转述 | ⚠️ **已订正为实测 526 行** |

### 5.3 Step 2 门禁

- [x] (a) FALSIFIED 断言已改写并记入修订记录 —— **2 项**：U-24 与 U-4 由 TRIGGERED 改判 not-met，理由见 §5.2；修订记录即本节
- [x] (b) CONFLICT / STEP_GAP_OPEN 已仲裁 —— 1 项 CONFLICT：U-1 触发成立但用户裁决推迟 → 状态记为 **OPEN-DEFERRED（用户裁决）**，并强制本批把实测差异规模写回登记（§6.3），避免下轮沿用旧估
- [x] (c) 阻断性断言双源满足 —— U-19 由「源码差集（E1）+ 运行时同分读数（E2）」双源；U-21 由「运行时 inf（E2）+ 阈值比较语义推演（E3）」；U-10 由「出现次数（E1）+ 重建计数（E2）」
- [x] (d) 假设区条目已转 A/B 或以 [待定] 显式携带 —— 无独立假设区；不确定项落在 §5.2 与 §6.4

### 5.4 待修正项

- [x] §3.1 初稿把 U-4 记为 TRIGGERED，复核后为自查误报 → 已改判并保留误报记录（教训：正则粗筛不等于判据达成）
- [x] §3.1 初稿把 U-24 记为 TRIGGERED（照抄 OCR 复审 R#5），实测未复现 → 已改判 not-met

## 6. 对设计的输入

### 6.1 可用的技术方案

| 问题 | 候选 |
|------|------|
| U-19 不进分指标 | (a) 从 `metrics` 删除；(b) 定权重纳入评分；(c) **保留计算与告警，显式声明为诊断量**（用户裁决） |
| U-19 p 值方向 | (a) 改单侧检验；(b) **用已有 `mk_tau` 判向**（零新增计算） |
| U-19 分区如何可见 | (a) 键名加 `diagnostic_` 前缀（破坏 6 个既有测试与对外键名）；(b) **模块级 `frozenset` 声明 + 穷尽性测试**（非破坏） |
| U-21 | 比率分母趋零 → 返回 NaN（与调用方 `isnan` guard 一致） |
| U-10 | (a) 删除 `semantic_analyzer` 字段；(b) **接线复用**（同时消除每次调用重建整套语义栈的开销） |

### 6.2 关键约束

1. **不得为闭环而扩大改动面**：U-1 已裁决推迟，本批不得触碰 `factor_pipeline`。
2. **健康分对正常数据不得漂移**：U-19 采裁决 (c)，故 `_decay_score` 只在「tau 可得且 tau > 0」分支改变行为；无 tau 时逐字退回旧口径。
3. **既有绿测试不得改写**：`test_health_phase3/4/5` 有 6 处 `assertIn('<诊断量名>', metrics)`，方案 (a)/(b) 之争必须保住它们。
4. **Python `>=3.10`**：`frozenset` 字面量、`math.inf` 均安全。

### 6.3 风险

| 风险 | 说明 | 缓解 |
|------|------|------|
| 分区声明与代码漂移 | 声明是静态集合，评分函数改动后可能失配 | `test_scoring_metrics_are_actually_read` 用 `inspect.getsource` 反向断言每个声明键真被读取 |
| U-1 推迟导致分叉继续扩大 | 526 行差异是**当前**值，下轮更大 | 把实测规模写回 U-1 登记，并把「diff 行数」设为可机械监控量 |
| `mk_tau` 判向依赖 tau 符号约定 | 若 Mann-Kendall 的 tau 符号定义相反，判向会反向 | 读 `_compute_mann_kendall` 确认 `S = Σ sign(x_j − x_i), j>i` → 递增为正；测试锁死「tau>0 = 改善」 |

### 6.4 未决项登记（四元块）

本批**承接** U-1~U-26，**新增**：

- **U-27 Mann-Kendall tau 符号约定的回归防护**
  - **判据**：存在测试断言「单调递增序列 → tau > 0」，且 `_decay_score` 的判向依赖该测试
  - **触发条件**：`_compute_mann_kendall` 的 S 统计量符号或排序被改动（可机械识别：`sign(series_clean[j] - series_clean[i])` 字面量变化）
  - **当前倾向**：本批已在测试中锁死，无需另批
  - **证据等级**：E2
- **U-28 U-1 推迟期间的吸收进度监控**
  - **判据**：`docs/PROGRESS.md` §7.3 吸收清单中，每行状态为「已吸收」或「明确不吸收（附理由）」，且清单带最近测量日期
  - **触发条件**：每次开启新批次时重测（可机械识别：清单日期距今 > 30 天）
  - **当前倾向**：监控量原写作「跨仓 diff 行数」——关系澄清后已更正为「**未吸收项数**」。diff 行数在「本仓实验 / 主线维护」模型下是正常态而非缺陷，把它当 KPI 会诱导错误行为（Goodhart）
  - **证据等级**：E1

**净收敛核对**：本阶段**关闭 0 项、新开 2 项（U-27、U-28，均带可机械识别触发条件）**，并把 3 项由登记推进到「触发成立待实施」（U-19/U-21/U-10）→ 满足 §净收敛纪律第 2 条。

## 7. 参考文献

1. [SPEC_PROCESS.md](../../SPEC_PROCESS.md) v1.7.2 §未决项登记（四元块）、§净收敛纪律、§批次档位与裁剪理由、§契约取证字段形态 F1-F5。
2. [review-remediation/DESIGN.md](../review-remediation/DESIGN.md) §11.1 —— U-1~U-26 登记原文。
3. [review-remediation/CHECKLIST.md](../review-remediation/CHECKLIST.md) §8.6 —— OCR 复审 R#5（本批 §5.2 判其 FALSIFIED 的对象）。
4. `factor_pipeline` 内化副本：`F:/Coding/factor_pipeline/modules/factor_fingerprint/core/fingerprint.py`（无版本声明）。

---

**Review 签字**: 实施者自查（单视角，RULE-4） 日期: 2026-12-01
