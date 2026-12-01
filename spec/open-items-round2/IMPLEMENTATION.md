# 实施文档：未决项闭环第二轮（open-items-round2）

---
id: open-items-round2-IMPLEMENTATION
type: design
version: 1.0
status: verified
date: 2026-12-01
depends: [open-items-round2-DESIGN, open-items-round2-RESEARCH]
upstream: null
---

> **Feature**: open-items-round2（P-002）
> **创建日期**: 2026-12-01
> **状态**: verified（Step 6 Review 已执行，见 §9）
> **Spec 步骤**: Step 5-6
> **基于设计**: [DESIGN.md](./DESIGN.md)
> **基于调研**: [RESEARCH.md](./RESEARCH.md)

---

## 1. 实施概述

三项改动，全部落在 `core/health.py`（U-19 分区声明 + p 值判向、U-21 比率 NaN 化）与 `core/semantic_fusion.py`（U-10 analyzer 接线），新增 1 个测试文件 `tests/test_health_scoring.py`（11 个测试）。

## 2. 工程细节

### 2.1 技术栈

| 组件 | 技术 | 版本（本环境实测） | 验证状态 |
|------|------|------|---------|
| 语言 | Python | 3.13.5（下限 3.10） | ✅ |
| `inspect.getsource` | stdlib，用于「声明不漂移」反向断言 | 3.x 起 | ✅ |
| `frozenset` 字面量 | stdlib | 3.x 起 | ✅ |
| 三方依赖 | 本批**零新增** | numpy 2.1.3 / pandas 2.2.3 / scipy 1.15.3 / statsmodels 0.14.4 / jieba 0.42.1 | ✅ |

### 2.2 依赖版本验证

本批未引入任何新依赖，也未改动依赖声明 → **N/A + 理由：零依赖变更**（按 §契约取证字段形态「不适用时写 N/A + 理由，不得省略」）。

### 2.3 stdlib API 下限检查（Step 6 强制项）

| API | 引入处 | 最低可用 | 在 `>=3.10` |
|------|-------|---------|-----------|
| `inspect.getsource` | `test_health_scoring.py` | 2.x | ✅ |
| `frozenset({...})` | `core/health.py` 模块级 | 2.x | ✅ |
| `float('nan')` / `np.isinf` | `core/health.py` | — | ✅ |
| `dict.get(k, default)` | `_decay_score` | 2.x | ✅ |
| `Optional[...]` 参数默认值 | `from_description` | 3.5 | ✅ |

### 2.4 文件结构（变更面）

```
core/health.py                    改：SCORING_METRICS / DIAGNOSTIC_METRICS 声明、
                                    _decay_score 判向、两处比率 NaN 化
core/semantic_fusion.py           改：from_description 增 analyzer 参数、
                                    fusion.classify 传入实例字段
tests/test_health_scoring.py      新增：11 个测试（INV-11~18）
spec/open-items-round2/           本四文档
docs/PROGRESS.md                  改：P-002 登记、U 状态回写
docs/dev-log/DEV-LOG-002          新增
```

## 3. 模块实施

### 3.1 `core/health.py`

#### 职责（DESIGN §3.2）

评分口径显式化 + 比率返回值收窄。

#### 接口签名

```python
SCORING_METRICS: frozenset[str]        # 9 键
DIAGNOSTIC_METRICS: frozenset[str]     # 4 键
def _decay_score(self, metrics: Dict[str, float]) -> float: ...
```

与 DESIGN §4.1 / §4.2 一致 ✅

#### 实施要点

- 分区常量置于 `FactorHealthMonitor` 类定义**之前**（模块级），测试可直接 `from ... import SCORING_METRICS`。
- `_decay_score`：`tau = metrics.get('mk_tau', nan)`；`not isnan(tau) and tau > 0` → `append(100.0)`；否则 `append(_normalize_score(p, 1.0, 0.0))`（旧口径逐字保留）。
- 两处比率分母趋零分支：`float('inf')`/`float('-inf')` → `float('nan')`，并注释说明「调用方只 guard isnan，±inf 会穿过阈值判定」。

#### 低效操作排除

| 潜在低效 | 排除措施 |
|---------|---------|
| 判向需重算 Mann-Kendall | 否——`mk_tau` 已在 metrics 中，零新增计算（这正是方案 D 被否决的原因） |

### 3.2 `core/semantic_fusion.py`

#### 接口签名

```python
@classmethod
def from_description(cls, description: str,
                     analyzer: Optional['FactorSemanticUnderstanding'] = None
                     ) -> 'SemanticPrior': ...
```

与 DESIGN §4.3 一致 ✅

#### 实施要点

- 新参数带默认值 → 既有外部调用 `SemanticPrior.from_description(desc)` 行为不变。
- `fusion.classify` 改为 `SemanticPrior.from_description(description, self.semantic_analyzer)`，使 `__init__` 里建好的实例真正被消费。

#### 低效操作排除

| 潜在低效 | 排除措施 |
|---------|---------|
| 每次 classify 重建 tokenizer+SRL+KG+matcher | 复用实例；实测 3 次 classify 的重建次数 **3 → 0**（E2） |

### 3.3 `tests/test_health_scoring.py`

11 个测试，覆盖 INV-11~18。关键设计：

- `test_partition_covers_all_produced_metrics` —— 真实跑四个 `_evaluate_*`，对产出键做差集断言（穷尽性）。
- `test_scoring_metrics_are_actually_read` —— 用 `inspect.getsource` 把四个评分函数源码拼起来，断言每个 `SCORING_METRICS` 键名都出现（反向防漂移）。
- `test_improving_factor_not_penalized` —— 锁死 INV-14（改善 > 恶化 + 50）。
- `test_decay_score_without_tau_falls_back` —— 锁死 INV-15（无 tau 时 = 旧值 0.1）。
- `test_no_infinite_metric_in_full_report` —— 端到端扫五组 metrics，断言无 ±inf。
- `test_fusion_reuses_analyzer_instance` —— 子类计数法，断言 classify 期间零重建。

## 4. 接口实施

| DESIGN | 实施位置 | 一致 |
|--------|---------|------|
| §4.1 分区常量 | `core/health.py` 模块级 | ✅ |
| §4.2 `_decay_score` | `core/health.py` | ✅ |
| §4.3 `from_description(description, analyzer=None)` | `core/semantic_fusion.py` | ✅ |
| §4.4 比率返回 NaN | `core/health.py` 两处 | ✅ |

## 5. 兼容性

### 5.1 Python 版本

| Python | 支持 | 说明 |
|--------|------|------|
| 3.13.5 | ✅ 实测 | 全量 225 passed |
| 3.10 | ⚠️ 未实测 | 本机无解释器；本批未用任何 3.11+ API |

### 5.2 向后兼容

**本批无破坏性变更**（这是方案 A 相对方案 B 的核心取舍）：

| 面 | 影响 |
|----|------|
| `FactorHealthReport.*_metrics` 键名 | 不变（INV-18 由 6 个既有测试守护） |
| `SemanticPrior.from_description` | 新参数带默认值，旧调用不变 |
| 健康分数值 | 正常数据不变；仅「IC 显著改善」的因子衰减分从 0.1 升为 100（这是修复目标本身） |
| 告警 | 退化输入下少一条**假**告警（±inf 造成），无真告警丢失 |

### 5.3 依赖兼容

零依赖变更 → N/A。

## 6. 错误处理实施

| 错误场景（DESIGN §7） | 异常类型 | 处理代码 | 测试 |
|------------------------------|---------|---------|------|
| 比率分母趋零 | 无（返回 NaN） | `_compute_long_short_decay` / `_compute_bull_bear_ic_ratio` | `test_long_short_decay_never_infinite`、`test_bull_bear_ratio_never_infinite` |
| `mk_tau` 缺失 | 无（退回旧口径） | `_decay_score` | `test_decay_score_without_tau_falls_back` |
| 声明键未被读取 | 测试期失败 | `test_scoring_metrics_are_actually_read` | 同名测试 |
| 未标注孤儿指标 | 测试期失败 | `test_partition_covers_all_produced_metrics` | 同名测试 |

## 7. 不变式实施

| 不变式（DESIGN §8） | 实施位置 | 验证方式 |
|---------------------------|---------|---------|
| INV-11 分区不相交 | `core/health.py` | `test_partition_disjoint` |
| INV-12 穷尽 | 同上 | `test_partition_covers_all_produced_metrics` |
| INV-13 声明不漂移 | 同上 | `test_scoring_metrics_are_actually_read` |
| INV-14 改善 > 恶化 | `_decay_score` | `test_improving_factor_not_penalized` |
| INV-15 无 tau 时零漂移 | `_decay_score` | `test_decay_score_without_tau_falls_back` |
| INV-16 无 ±inf | 两处比率函数 | `test_no_infinite_metric_in_full_report` |
| INV-17 classify 不重建分析器 | `fusion.classify` | `test_fusion_reuses_analyzer_instance` |
| INV-18 既有断言不破 | `tests/test_health_phase3/4/5.py` | 全量 pytest 未改写它们且通过 |

## 8. 测试策略

### 8.1 单元测试

| 模块 | 测试文件 | 测试数 | 说明 |
|------|---------|--------|----------|
| health 评分口径 | `test_health_scoring.py` | 11（新增） | INV-11~17 |
| health 既有 | `test_health_phase3/4/5.py` | 既有 | INV-18，**未改写** |
| 融合层 | `test_health_scoring.py::test_from_description_accepts_reusable_analyzer` | 1 | 向后兼容 |

### 8.2 集成测试

`evaluate_health` 端到端在三种对抗输入（正常 / 恒定因子 / 零收益）下均无 ±inf，报告可生成。

### 8.3 属性测试（按不变式）

INV-14 用「同 p 反 tau」的参数对断言严格不等式；INV-15 用「缺 tau 键」断言与手算旧值 0.1 逐值相等。

## 9. 幻觉抑制审查（Step 6 Review）

> 本节在 §1–§8 完稿后的**独立 pass** 勾选（RULE-1），标注 `自查（单视角）`（RULE-4）。

### 9.1 依赖版本验证

- [x] 本批零新增依赖，无需 PyPI 核验 —— 已标 N/A + 理由（§2.2）
- [x] 无虚构的库或函数 —— `inspect.getsource` / `frozenset` / `np.isinf` 均实测可用
- [x] 版本兼容性已验证 —— 全量 225 passed

### 9.2 接口签名验证

- [x] 所有接口签名与 DESIGN.md §4 一致 —— §4 表逐条对照
- [x] 所有签名可实现 —— 已实现并通过

### 9.3 实施与设计对齐

- [x] 每个模块对应 DESIGN §3.2 的一个模块 —— §3.1/§3.2 对应
- [x] 每个接口对应 DESIGN §4 的一个接口 —— §4 表
- [x] 无设计未覆盖的实施 —— **1 处实施期错误已被抓出并回写设计**：`_decay_score` 满分分支初版写 `scores.append(1.0)`，而 `_normalize_score` 值域是 [0, 100] → 应为 `100.0`。该错误不违反任何断言直觉，靠**读 `_normalize_score` 实现**（而非照抄设计措辞）抓出；DESIGN §4.2 已补「值域约束」注记，并登记 U-27 同类防护
- [x] 派生需求（Step 8 登记）：`tau == 0` 归入「非改善」保守分支；`DIAGNOSTIC_METRICS` 的维度归属注释 —— 见 CHECKLIST §1.4

### 9.4 低效操作排除

- [x] 无 O(n²) 新增 —— 分区断言在测试期一次性执行
- [x] 无不必要 I/O
- [x] 无重复计算 —— 判向复用已有 `mk_tau`；analyzer 复用消除每次重建

## 10. 实施步骤

### Step 1: 触发判据实测

- 内容：对 U-1~U-26 逐条执行登记判据，产出 RESEARCH §3.1 表
- 验证：脚本可重放；两条 FALSIFIED 记录在 §5.2

### Step 2: health 层（U-19 + U-21）

- 文件: `core/health.py`
- 测试: `tests/test_health_scoring.py`（先取红：分区常量缺失导致 ImportError + 逐项行为红读数）

### Step 3: 融合层（U-10）

- 文件: `core/semantic_fusion.py`
- 测试: `test_fusion_reuses_analyzer_instance`

### Step 4: 文档与登记回写

- 文件: `docs/PROGRESS.md`、`docs/dev-log/DEV-LOG-002`、`spec/review-remediation/DESIGN.md`（U 状态）

---

**Review 签字**: 实施者自查（单视角，RULE-4） 日期: 2026-12-01
