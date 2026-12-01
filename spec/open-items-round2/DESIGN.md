# 设计文档：未决项闭环第二轮（open-items-round2）

---
id: open-items-round2-DESIGN
type: design
version: 1.0
status: verified
date: 2026-12-01
depends: [open-items-round2-RESEARCH]
upstream: null
---

> **Feature**: open-items-round2（P-002）
> **创建日期**: 2026-12-01
> **状态**: verified（Step 4 Review 已执行，见 §9）
> **Spec 步骤**: Step 3-4
> **基于调研**: [RESEARCH.md](./RESEARCH.md)

---

## 1. 设计目标

闭环本批触发成立且经用户裁决的 3 项：**U-19**（health 评分口径：诊断量显式分区 + Mann-Kendall 双侧 p 值判向）、**U-21**（比率函数不再返回 ±inf）、**U-10**（融合层复用语义分析器）。U-1 按裁决推迟，其余 not-met 项维持登记。

## 2. 设计依据

### 2.1 调研结论 → 设计决策

| 调研发现 | 设计决策 | 引用 |
|---------|---------|------|
| 5 个指标计算了不进分（`inspect` 差集实测） | 模块级 `SCORING_METRICS` / `DIAGNOSTIC_METRICS` 两个 `frozenset` 显式分区 | RESEARCH §3.1 U-19 |
| 改善与恶化因子衰减得分同为 0.1 | `_decay_score` 用已有 `mk_tau` 判向：`tau > 0` → 满分；否则退回旧口径 | RESEARCH §3.3 |
| `mk_tau` 本就是 metrics 成员 | 判向**不新增任何计算**，只是消费已有值 → `mk_tau` 从诊断量升为评分量 | RESEARCH §6.1 |
| 比率函数返回 `inf` 且 `-inf < 阈值` 恒真 | 分母趋零 → 返回 `float('nan')` | RESEARCH §3.1 U-21 |
| `semantic_analyzer` 建而未用，每次调用重建整套语义栈 | `from_description` 增可选 `analyzer` 参数，`fusion.classify` 传入实例字段 | RESEARCH §3.1 U-10 |
| 6 个既有绿测试断言诊断量键名存在 | 采**非破坏**方案：不改键名，用声明 + 穷尽性测试 | RESEARCH §6.2-3 |
| U-24 / U-4 断言未复现 | 不为其写修复代码，仅在登记中记 FALSIFIED | RESEARCH §5.2 |

### 2.2 相关 ADR

本仓无 `adr/`。本批 3 项均为 **Type-2（可逆，回退点 = git revert）**：不改真值源定义、不新增门禁、不改 RULE/DC 契约 → 按 SPEC_PROCESS §Type-1/2 委派，**不启动决策矩阵、不另立 ADR**。

> **对照**：U-1 若实施则是 Type-1（变更跨仓真值源），规范强制走决策矩阵——这正是它需要用户裁决、且本轮被推迟的流程性理由，不只是工作量理由。

### 2.3 职责边界

**职责内**：`core/health.py` 的评分口径声明与比率函数返回值；`core/semantic_fusion.py` 的分析器复用。

**职责外**：
- **职责外**：健康分权重的重新定标（需真实面板上的分数分布，属 U-2/U-23 前置条件簇）；`factor_pipeline` 侧任何改动（U-1 已裁决推迟）；Mann-Kendall 检验本身的统计功效改进（独立研究范式）。
- **能力边界**：无法在本批判定「诊断量该不该进分、各占多少权重」——缺真实分布，任何权重都是拍脑袋。故本批只把**分区事实显式化**，把权重决策留给有数据时。

## 3. 架构设计

### 3.1 分区声明的位置

```
core/health.py
├── SCORING_METRICS: frozenset[str]      # 被 *_score 读取，参与健康分
├── DIAGNOSTIC_METRICS: frozenset[str]   # 仍计算、仍可告警，不参与评分
└── FactorHealthMonitor
    ├── _evaluate_{crowding,capacity,decay,regime} -> (score, metrics, alerts)
    └── _{crowding,capacity,decay,regime}_score(metrics)
                     ▲
测试断言三件事：
  ① 两集合不相交
  ② 每维度实际产出的 metrics 键 ⊆ SCORING ∪ DIAGNOSTIC   （穷尽）
  ③ SCORING 中每个键确实被某个 *_score 源码读取          （反向：声明不漂移）
```

**为什么是模块级常量而非类属性**：分区是**跨维度的全局事实**（同一指标名不应在 A 维度进分、B 维度当诊断），放模块级便于测试一次性导入断言，也便于外部消费者 `from ... import SCORING_METRICS` 查询。

### 3.2 数据流变更点

| 变更 | 前 | 后 |
|------|----|----|
| `_decay_score` 输入 | 只读 `mk_trend_pvalue` | 读 `mk_trend_pvalue` + `mk_tau` 判向 |
| 比率函数分母趋零 | `float('inf')` / `float('-inf')` | `float('nan')` |
| `SemanticPrior.from_description` | 每次新建 `FactorSemanticUnderstanding` | 接受可选 `analyzer`，缺省行为不变 |
| `fusion.classify` | 未传 analyzer | 传 `self.semantic_analyzer` |

## 4. 接口定义

### 4.1 `SCORING_METRICS` / `DIAGNOSTIC_METRICS`

```python
SCORING_METRICS = frozenset({
    'pairwise_corr_concentration', 'return_reversal',          # crowding
    'effective_n', 'top5_concentration',                        # capacity
    'mk_trend_pvalue', 'mk_tau', 'long_short_decay_ratio',      # decay
    'bull_bear_ic_ratio', 'vol_conditional_ic_corr',            # regime
})
DIAGNOSTIC_METRICS = frozenset({
    'position_hhi', 'turnover',                 # crowding
    'cap_weighted_concentration',               # capacity
    'rolling_ic_slope',                         # decay
})
```

### 4.2 `FactorHealthMonitor._decay_score`

```python
    def _decay_score(self, metrics: Dict[str, float]) -> float:
        """衰减综合得分

        Mann-Kendall 的 p 值是双侧的：趋势显著时无论方向都给出小 p。
        旧实现把「小 p」一律当作坏，于是 IC 显著改善的因子衰减得分反而趋 0。
        现用 mk_tau 判向：仅「显著且向下」才扣分，「显著且向上」记满分，
        tau 不可得时退回旧口径。
        """
```

**值域约束**：`_normalize_score` 返回 **[0, 100]**（非 [0, 1]），故满分分支必须 append `100.0`。实施中曾误写 `1.0`，被读码复核抓出（见 IMPLEMENTATION §9.3）。

### 4.3 `SemanticPrior.from_description`

```python
    @classmethod
    def from_description(cls,
                         description: str,
                         analyzer: Optional['FactorSemanticUnderstanding'] = None
                         ) -> 'SemanticPrior':
        """analyzer 缺省时新建一个（向后兼容）；调用方持有实例时应传入。"""
```

### 4.4 比率函数返回值

`_compute_long_short_decay` 与 `_compute_bull_bear_ic_ratio` 在分母 `abs(...) < 1e-10` 时返回 `float('nan')`。

## 5. 替代方案

### 5.1 方案 A：声明式分区 + tau 判向 + NaN 化 + analyzer 接线（选择）

- 优点：非破坏（既有 6 个断言诊断量键名的测试全部保住）；健康分对正常数据零漂移；分区可被测试反向校验。
- 缺点：诊断量仍在 `metrics` 里，外部消费者需读声明才知道它不进分。
- 选择理由：用户裁决为「标为诊断量」，且本仓对外契约稳定优先。

### 5.2 方案 B：键名加 `diagnostic_` 前缀（否决）

- 描述：`metrics['diagnostic_position_hhi'] = ...`，让「不进分」在报告里自解释。
- 优点：无需外部声明，消费者一眼可见。
- 缺点：**破坏性**——6 个既有绿测试断言旧键名（`assertIn('position_hhi', metrics)` 等）必须改写；`FactorHealthReport.*_metrics` 是对外字段，下游（含 `factor_pipeline` 副本）读键名会静默 KeyError。
- 否决理由：收益（自解释）已由 §4.1 的声明 + 测试覆盖，代价却是破坏对外契约与改写既有测试。若日后确需前缀，应在 U-1 定真值源后与跨仓改名同批做。

### 5.3 方案 C：把 5 个诊断量从 `metrics` 删除（否决）

- 否决理由：它们仍产生**有效告警**（`turnover` 超阈会 WARNING）。删除 = 丢掉告警能力，比「不进分」更糟。用户裁决亦排除此项。

### 5.4 方案 D：改单侧 Mann-Kendall 检验（否决）

- 描述：把双侧 p 值换成「向下趋势」单侧检验。
- 优点：语义最干净，`mk_trend_pvalue` 单值即可判向。
- 缺点：改变 `mk_trend_pvalue` 的对外含义（历史读数不可比），且需重算；而 `mk_tau` **已在 metrics 里**，判向零成本。
- 否决理由：用已有信息达成同等正确性，不动对外统计量定义。

### 5.5 方案 E：`semantic_analyzer` 直接删除（否决）

- 否决理由：删除只解决「死字段」，不解决它背后的真问题——`from_description` 每次重建 tokenizer+SRL+KG+matcher。接线复用一并解决两者（实测 3 次 classify 的重建次数 3 → 0）。

## 6. 数据结构

无新增数据结构。`FactorHealthReport` 的 `crowding_metrics` 等字段类型与键名**不变**。

## 7. 错误处理

| 错误场景 | 处理方式 | 用户可见信息 |
|---------|---------|------------|
| 比率分母趋零 | 返回 NaN（不返回 ±inf） | 该指标不参与评分；告警不误触发 |
| `mk_tau` 缺失或为 NaN | `_decay_score` 退回旧口径 | 无异常 |
| 声明的评分键未被任何 `*_score` 读取 | 测试失败（`test_scoring_metrics_are_actually_read`） | CI 阻断，非运行时 |
| `from_description` 未传 analyzer | 新建实例（旧行为） | 无 |

## 8. 不变式（ADD 审计依据）

1. **INV-11**：`SCORING_METRICS ∩ DIAGNOSTIC_METRICS = ∅`。
2. **INV-12**：四个维度实际产出的每个 metrics 键 ∈ `SCORING_METRICS ∪ DIAGNOSTIC_METRICS`（无孤儿）。
3. **INV-13**：`SCORING_METRICS` 中每个键名都出现在某个 `*_score` 的源码中（声明不漂移）。
4. **INV-14**：`_decay_score` 对「显著改善」（tau>0, p 小）的得分 **严格大于**「显著恶化」（tau<0, p 小）。
5. **INV-15**：`_decay_score` 在 `mk_tau` 缺失时与修复前**逐值相同**（正常数据零漂移）。
6. **INV-16**：任何比率函数与任何 `*_metrics` 字典中都不出现 ±inf。
7. **INV-17**：`SemanticStatisticalFusion.classify` 调用期间不新建 `FactorSemanticUnderstanding`。
8. **INV-18**：既有 `test_health_phase3/4/5` 对诊断量键名的断言全部保持通过（非破坏性验证）。

## 9. 幻觉抑制审查（Step 4 Review）

> 本节在 §1–§8 完稿后的**独立 pass** 勾选（RULE-1），标注 `自查（单视角）`（RULE-4）。

### 9.1 设计基于已验证的调研结论

- [x] 所有设计决策可追溯到 RESEARCH.md —— §2.1 表 7 行逐条给引用
- [x] 无未经验证的假设 —— 唯一依赖外部条件的判断（tau 符号约定）已在 §6.3 列为风险并给出读码确认（`S = Σ sign(x_j − x_i), j>i` → 递增为正）+ 测试锁死（U-27）
- [x] 无论证驱动的归因扭曲 —— 检查通过。**具体体现**：本批没有为了「让 U-19 显得更严重」而沿用审计原文「惩罚改善因子」的措辞，实测显示真实缺陷是「改善与恶化同分」，§3.3 按实测改写；也没有为了凑闭环数而实施 U-24/U-4（两者断言未复现，见 RESEARCH §5.2 FALSIFIED）
- [x] 归因扭曲单列 —— 1 项自查纠正：U-4 曾被本批自查脚本误判 TRIGGERED，复核读码后改判 not-met（正则粗筛 ≠ 判据达成），已记入 RESEARCH §5.4

### 9.2 替代方案审查

- [x] 至少列 2 个替代方案 —— B / C / D / E 四个，各有否决理由
- [x] 每个替代方案有明确否决理由 —— §5.2–§5.5

### 9.3 职责边界审查

- [x] 职责边界清晰 —— §2.3 区分职责外 / 能力边界
- [x] 不越界吞并其他研究范式 —— 明确不做权重定标（留给有数据时）、不改 Mann-Kendall 统计量定义（方案 D 否决）、不碰 `factor_pipeline`（U-1 裁决）

## 10. 对实施的输入

### 10.1 关键工程约束

1. `_normalize_score` 值域 [0, 100] —— 满分分支必须 `100.0`（见 §4.2 注）。
2. 不得改写 `test_health_phase3/4/5` 的既有断言（INV-18）。
3. `from_description` 的新参数必须带默认值，保持对外调用兼容。
4. 分区常量须放在 `FactorHealthMonitor` 类定义**之前**（模块级），否则测试导入路径不同。

### 10.2 风险与缓解

| 风险 | 缓解措施 |
|------|---------|
| 分区声明与评分函数改动脱钩 | INV-13 反向测试（`inspect.getsource` 断言每个声明键被读取） |
| tau 判向在 tau 恰好为 0 时语义模糊 | `tau > 0` 才判改善，`tau == 0` 落回旧口径（保守） |
| analyzer 复用引入跨调用状态泄漏 | `FactorSemanticUnderstanding.understand` 每次新建 `ExtractedRule`，无实例级累积状态；测试 `test_fusion_reuses_analyzer_instance` 同时断言结果正确性 |

## 11. 未决项登记（四元块）与决策矩阵

**11.1 本设计新增/更新**：

- **U-19 → 部分闭环**：分区显式化 + p 值判向已落地；**权重定标仍开放**，并入 U-2/U-23 的「真实面板数据」前置条件簇。
  - **判据**：诊断量是否进分有权重表依据
  - **触发条件**：`benchmarks/` 出现真实面板数据
  - **当前倾向**：有分布后再定
  - **证据等级**：待核
- **U-20 保持登记**：本批裁决未触及共线性。触发条件仍为「U-19 权重裁决落地时」。
- **U-1 状态更新**：OPEN-DEFERRED（用户裁决，2026-12-01），登记须携带实测 `diff=526 行 @2026-12-01`（见 U-28）。
  **同日关系澄清后本项已重定义**：本仓为先行/实验仓、`factor_pipeline` 为主维护线 ⇒ 原「diff=0 / 本仓为唯一上游」判据作废，改为「吸收路径是否被文档化并逐项有状态」。吸收清单（含主线仍带的 6 项同源缺陷实测行号）见 `docs/PROGRESS.md` §七。连带更正：U-4 判据在主线语境下可能已满足（主线有 `compute_ar1_path()`）、U-18 触发去掉「factor_pipeline 改依赖安装」这条腿、U-28 监控量由 diff 行数改为未吸收项数。
- **U-27 / U-28**：见 RESEARCH §6.4。

**11.2 决策矩阵**：本批 3 项全为 Type-2（有回退点 = git revert，无常驻副作用，不改真值源）→ **不启动矩阵**。

**11.3 净收敛核对**：本阶段**关闭 2 项**（U-21、U-10，判据达成见 §8 INV-16/INV-17 的测试）、**推进 1 项至部分闭环**（U-19）、**更新 2 项登记状态**（U-1 记实测规模、U-20 记依赖未变）、**新开 2 项**（U-27、U-28，均带可机械识别触发条件）→ 满足 §净收敛纪律第 1 条（关闭 ≥1 且附判据达成证据）。

---

**Review 签字**: 实施者自查（单视角，RULE-4） 日期: 2026-12-01
