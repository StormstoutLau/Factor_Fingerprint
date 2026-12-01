# 设计文档：外部评审意见修复（review-remediation）

---
id: review-remediation-DESIGN
type: design
version: 1.0
status: verified
date: 2026-12-01
depends: [review-remediation-RESEARCH]
upstream: null
---

> **Feature**: review-remediation
> **创建日期**: 2026-12-01
> **状态**: verified（Step 4 Review 已执行，见 §9）
> **Spec 步骤**: Step 3-4
> **基于调研**: [RESEARCH.md](./RESEARCH.md)

---

## 1. 设计目标

消除本仓「**对外声称** 与 **代码实现** 脱钩」这一类根缺陷：外部评审 7 项 + OCR 独立审计的 CRITICAL/HIGH 与可判定的 MEDIUM 正确性缺陷，使 `import Factor_Fingerprint` 在**按声明安装**的前提下可用、`pytest` 全绿、指纹与融合层的数值语义与其文档一致。

**不追求**：提升算法上限、重构包布局、实现新能力。

## 2. 设计依据

### 2.1 调研结论 → 设计决策

| 调研发现 | 设计决策 | 引用 |
|---------|---------|------|
| 7 项评审全部 CONFIRMED，无一项误报 | 全部纳入修复面 | RESEARCH §3.2 |
| HEAD 有 3 项红测试，与 R-06 同源 | 红测试作为**意图规格**保留，修复须使其变绿（不得删测试换绿灯） | RESEARCH §3.1 / §6.2-1 |
| S-A 半衰期口径 = 权重比 2 | `_exponential_weights` 改 `exp(-ln2·k/halflife)` | RESEARCH §3.3 S-A |
| S-B 条件表达式最低优先级 | 先算 `js_term` 再求和 | RESEARCH §3.3 S-B |
| S-C 共轭正态后验精度可加 | `classify_with_prior` 实现闭式后验，置信度 = 后验类别概率 | RESEARCH §3.3 S-C |
| S-D AR 需规则网格 | AR(1) 改为**原索引 shift(1) 后成对去 NaN** | RESEARCH §3.3 S-D |
| S-E Rank IC 用 Spearman 且配对须按日期 | `_compute_ic_series` 按日期索引取「严格晚于 t 的首个收益日」 | RESEARCH §3.3 S-E |
| OCR#9 双重融合 + 两套数据充足度 | **单一数值融合点** = `classify_with_prior`；`arbitrate` 只在后验仍冲突时介入 | RESEARCH §3.2 补充发现 |
| OCR#5 JS 崩溃**未复现**（numpy 2.1.3 仅告警） | 降级为「退化截面防护」，不声称修复崩溃 | RESEARCH §5.2 |

### 2.2 相关 ADR

本仓暂无 `adr/`。本批产生 1 项值得记录的决策（D-3 删除 `volume_data`、D-6 单一融合点），**均为可逆实现层决策（Type-2）**，按 SPEC_PROCESS §Type-1/2 委派：不启动决策矩阵、不另立 ADR；记录于 §5 与 dev-log。若后续实施 U-1（跨仓单一事实来源）则属 Type-1，须另立 ADR。

### 2.3 职责边界

**职责内**：本仓 `core/` 六模块 + 顶层导出 + `pyproject.toml` + `tests/` + `demo.py` 的正确性与声明一致性。

**职责外**（区分两类，ADR-0002 义）：
- **职责外**：因子收益回测与指纹维度的预测力评估（属独立研究范式，需真实面板数据）；`factor_pipeline` 内化副本的合并（跨仓契约）；包布局标准化重构（`Factor_Fingerprint/` 顶层即包目录 → 标准 `src/` 布局，影响下游导入路径，属独立批次）。
- **能力边界**：`sigma_obs` 无法由现有指纹推出（指纹只带中位数、不带截面离散度）→ 本批以配置常数 + 敏感性测试承担，登记 U-3；扩展窗口的逐期重算不在本批实现，登记 U-4。

## 3. 架构设计

### 3.1 修复后的决策链（唯一融合点）

```
描述文本 ──► FactorSemanticUnderstanding.understand ──► ExtractedRule
                                                          │
                                             SemanticPrior.from_extracted_rule
                                                          ▼
面板数据 ──► FactorFingerprinter.extract_fingerprint ──► FactorFingerprint
                                                          │
                        ┌─────────────────────────────────┤
                        ▼                                 ▼
        AdaptiveFactorClassifier.classify      BayesianFactorClassifier
              （纯统计，未融合）              .classify_with_prior(fp, prior,
                        │                      data_sufficiency)   ← 唯一数值融合点
                        │                                 │
                        └──── 后验仍≠先验时 ────► ConflictArbitrator.arbitrate
      （data_sufficiency 由 _compute_data_sufficiency 单点计算后透传）
```

**变更前**：`classify_with_prior` 内部用 `_estimate_data_weight`（AR(1) 到阈值距离）自行决定谁主导，`fusion.classify` 又用 `_compute_data_sufficiency`（期数+指纹有效性）二次仲裁，且把**已融合**的结果再喂给 `_high_confidence_lock`（×1.1 且强制 `is_hard=True`）→ 同一份证据被融合两次、两套互不相干的「数据充足度」并存。

### 3.2 模块划分

| 模块 | 修复职责 | 涉及项 |
|------|---------|--------|
| `pyproject.toml` | 依赖声明与打包布局与真值源对齐 | R-01、R-07、O-M8 |
| `core/fingerprint.py` | 指纹数值语义正确化 + 新增 `n_periods` | R-02、R-05、O-H2 |
| `core/classifier.py` | 列契约、`is_hard`/`confidence` 一致性、死代码 | R-03、O-M1、O-M2、O-M5 |
| `core/semantic_fusion.py` | 共轭后验、单一融合点、数据充足度重定义 | R-06、O-M6、OCR#9/#31/#32 |
| `core/semantic.py` | KG 别名索引、matcher 死分支 | O-H3、O-H4 |
| `core/health.py` | IC 日期对齐、删除 `volume_data` | R-04 |
| `core/monitor.py` | 全 NaN 距离语义、死配置 | O-M3、O-M4 |
| `__init__.py` | 导出 health 公共 API | O-M7 |
| `demo.py` | 崩溃与分类学错配 | O-C1 |
| `tests/` | 去硬编码路径 + golden 测试 | R-07 |

### 3.3 数据流变更点

`FactorFingerprint` 新增字段 `n_periods`（放在字段表**末尾**，保持既有位置参数兼容）：`extract_fingerprint` 写入 `factor_data.shape[0]`；`_compute_data_sufficiency` / `_default_data_sufficiency` 读取。这是「数据充足度应基于期数」得以实现的**前提**——当前指纹不携带期数，任何基于期数的声称都无处落地。

## 4. 接口定义

### 4.1 `FactorFingerprint`（新增末位字段）

```python
class FactorFingerprint(NamedTuple):
    ...
    snr_estimate: float = np.nan
    n_periods: int = 0          # 指纹所用面板期数；0 = 未知（不参与充足度降权）
```

### 4.2 `AdaptiveFactorClassifier.classify`（行为修正，签名不变）

```python
def classify(self, fingerprint: FactorFingerprint) -> ClassificationResult:
    """
    变更 1：ar1 为 NaN 时返回 UNKNOWN 且 is_hard=False（原为 dataclass 默认 True）
    变更 2：confidence 与 primary_type 同源——由最终胜出的类别概率导出，
            不再「confidence 描述 hard_class、primary 描述 soft argmax」
    """
```

### 4.3 `AdaptiveFactorClassifier.get_summary`（列契约对齐）

```python
def get_summary(self, df: pd.DataFrame) -> Dict[str, Any]:
    """
    输入契约 = get_classification_summary 的输出列。
    返回键：total_factors / static_count / dynamic_count / mixed_count /
            unknown_count / hard_count / avg_confidence
    删除键：boundary_count / avg_ar1（其数据源 hard_class / is_boundary /
            ar1_median 在本类任何产出中都不存在）
    空表：返回全 0 计数 + avg_confidence=nan，不抛异常
    """
```

### 4.4 `BayesianFactorClassifier.classify_with_prior`（真后验）

```python
def classify_with_prior(
    self,
    fingerprint: FactorFingerprint,
    prior: Optional[SemanticPrior] = None,
    data_sufficiency: Optional[float] = None,
) -> ClassificationResult:
    """
    共轭正态-正态更新（Murphy 2007 §2.2，式 19/20 的 n=1 形态）：
        先验   θ ~ N(µ_p, σ_p²)，  µ_p, σ_p = prior.to_ar1_prior()
                                    σ_p_eff = σ_p / max(prior_strength, 1e-6)
        似然   x   ~ N(θ, σ_x²)，  x = fingerprint.ar1_median
                                    σ_x_eff = ar1_obs_sigma / max(data_sufficiency, 0.05)
        后验   精度可加 κ = 1/σ_p_eff² + 1/σ_x_eff²
               µ_n = (µ_p/σ_p_eff² + x/σ_x_eff²) / κ ， σ_n = κ^(-1/2)
        类别概率 = N(µ_n, σ_n²) 落在 [0.80,1] / [0.40,0.80] / [-1,0.40] 的质量（归一化）
        primary_type = argmax ；confidence = 该类别后验概率
        is_hard = (primary_type == prior.expected_type) and confidence > 0.8
    退化：prior 为 None 或 prior_strength<=0 → 直接返回 super().classify(fingerprint)
    冷启动：ar1 为 NaN → 语义主导，is_hard=False
    """
```

新增配置项（`ClassificationConfig`）：`ar1_obs_sigma: float = 0.03`（AR(1) 中位数的观测噪声；见 §11 U-3）。

### 4.5 `SemanticStatisticalFusion.classify`（去双重融合）

```python
def classify(self, description, fingerprint, data_months: int = 0) -> ArbitratedResult:
    """
    1. prior        = SemanticPrior.from_description(description)
    2. statistical  = self.classifier.classify(fingerprint)          # 原始统计证据
    3. sufficiency  = self._compute_data_sufficiency(data_months, fingerprint)
    4. fused        = self.classifier.classify_with_prior(fingerprint, prior, sufficiency)
    5. 若 fused.primary_type != prior.expected_type → 交 arbitrator.arbitrate(prior, fused, sufficiency)
       否则返回 fused（不再 ×1.1 复boost、不再强制 is_hard=True）
    """
```

`_compute_data_sufficiency` 改为**期数 + 截面覆盖率 + 指纹有效性**三项加权（评审 R-06 后半句），并作为全仓唯一充足度定义；`_estimate_data_weight` 删除。

### 4.6 `FactorHealthMonitor.evaluate_health`（签名收窄）

```python
def evaluate_health(self, factor_name, factor_data, returns_data=None, market_cap_data=None) -> FactorHealthReport:
    """删除 volume_data：该参数被接受、被透传、被文档描述，但全仓无任何计算引用（RESEARCH §3.2 R-04）。
       保留 = 对调用方谎称「流动性已计入」。"""
```

`_compute_ic_series` 改为按日期配对：对每个因子日 `t`，取收益索引中**严格晚于 t 的第一个日期**（`Index.searchsorted(side='right')`），并在入口处校验两表索引单调、报告无前瞻收益的因子期数。

### 4.7 其余窄接口

| 接口 | 变更 |
|------|------|
| `FactorFingerprinter._exponential_weights` | `exp(-ln2·k/halflife)` |
| `FactorFingerprinter._derive_complexity_need` | `js_term` 先算后加 |
| `FactorFingerprinter._compute_ar1_median` | 原索引 `shift(1)` 成对去 NaN；有效观测数 = **有效对数** |
| `FactorFingerprinter._compute_js_divergence_mean` | `max<=min` 或非有限 → 跳过该期对（不退化产 NaN+警告） |
| `FinancialKnowledgeGraph.disambiguate` | 建 alias→name 索引，候选先解析别名再取实体 |
| `SemanticMatcher.match` | 死分支改为对 pattern **分词后**逐词比对（0.5 档可达） |
| `FactorFingerprintMonitor._compute_fingerprint_distance` | 全 NaN 选择集 → 返回 `np.nan`（不可比），调用方不得当作 0 漂移 |
| 顶层 `__init__.py` | 导出 `FactorHealthMonitor` / `HealthConfig` / `HealthAlertLevel` / `HealthAlert` / `FactorHealthReport` |

## 5. 替代方案

### 5.1 方案 A：按上述「实现声称 + 收窄签名」（选择）

- 描述：能闭式实现的（半衰期、共轭后验、日期对齐）就实现；实现代价远超收益的（扩展窗口）删除声称；无效参数（`volume_data`）删除。
- 优点：消除「文档谎报」这一根缺陷；每项修复有外部口径背书；测试可确定性断言。
- 缺点：改变既有数值输出（下游需重跑）；`volume_data` 属破坏性签名变更。
- 选择理由：评审 `verdict` 的诉求就是「作为可复用库前先补齐正确性」，而非加功能。

### 5.2 方案 B：全部改为「文档就范」（否决）

- 描述：不动数值，只把 docstring/README 改成与实现一致（含把 `BayesianFactorClassifier` 改名 `RuleBasedFactorClassifier`）。
- 优点：零数值漂移，无破坏性变更。
- 缺点：**保留真实错误**（complexity_need 清零、IC 错配、半衰期语义错）——这些不是命名问题而是算错；且 3 项红测试仍红。
- 否决理由：红测试与运行时读数证明缺陷在数值层，改文档等于把 bug 固化成规格。

### 5.3 方案 C：实现 walk-forward 扩展窗口（否决）

- 描述：按 S-D 声称真正逐期重算指纹，`extract_fingerprint` 增加 `end_date` 语义。
- 优点：与「避免前瞻偏差」声称完全一致。
- 缺点：计算量 ×T；改变所有下游调用形态；本仓无调用方需要逐期指纹（RESEARCH U-4 触发条件未满足）。
- 否决理由：新增面 > 收益；登记 U-4 待真实需求触发。

### 5.4 方案 D：`volume_data` 保留并实现流动性维度（否决）

- 否决理由：需引入成交额/换手率指标体系与阈值标定，属**新功能**，超出「修复评审意见」范围；登记为后续 feature 而非本批。

### 5.5 方案 E：jieba 改为 extras + 延迟导入（否决）

- 描述：`[project.optional-dependencies] semantic = ["jieba"]` + PEP 562 模块级 `__getattr__`。
- 否决理由：`__init__.py` 无条件导出 8 个语义符号，README 亦把 jieba 列为依赖（S-02）→ jieba 事实上是硬依赖；做可选需给每个语义符号加降级路径，新增面大于收益。改为**声明补齐**（一行）。

## 6. 数据结构

```python
@dataclass
class ClassificationConfig:
    static_ar1_threshold: float = 0.80
    dynamic_ar1_threshold: float = 0.40
    soft_boundary: bool = True
    sigmoid_steepness: float = 10.0
    ar1_obs_sigma: float = 0.03      # 新增：AR(1) 观测噪声（共轭更新用）
    # 删除 mixed_zone_width：唯一读者是死方法 _is_in_boundary_zone

@dataclass
class FingerprintConfig:
    decay_halflife: int = 12         # 语义收紧为「权重减半所需期数」（S-A）
```

## 7. 错误处理

| 错误场景 | 处理方式 | 用户可见信息 |
|---------|---------|------------|
| 面板期数 < `min_window` | 返回全 NaN 指纹（现状保留），`n_periods=0` | `logger.warning` |
| 单只股票有效 AR(1) 对不足 | 跳过该股票（现状） | `logger.debug` |
| 截面恒定（`min>=max`） | 跳过该期对，JS 均值可为 NaN | 不再产生 numpy divide warning |
| 因子/收益日期集合不一致 | 按日期配对；无「严格晚于 t」收益日的期次跳过 | 跳过期数 > 0 时 `logger.warning` |
| 收益表索引非单调 | `ValueError`（显式失败，不静默错配） | 指明需 `sort_index()` |
| `get_summary` 收到空表 | 返回全 0 计数，`avg_confidence=nan` | 无异常 |
| 指纹全 NaN 的漂移距离 | 返回 `np.nan` | 调用方须显式处理不可比 |

## 8. 不变式（ADD 审计依据）

1. **INV-1**：`import Factor_Fingerprint` 在**仅安装 pyproject 声明依赖**的环境下成功。
2. **INV-2**：`_derive_complexity_need` 对 `js_mean=NaN` 的返回值 = 偏度项 + 峰度项（**不受 JS 缺失支配**），且 ∈ [0,1]。
3. **INV-3**：`_exponential_weights(n)` 在 `k = decay_halflife` 处满足 `w[-1]/w[-1-halflife] == 2`（容差 1e-12）。
4. **INV-4**：AR(1) 的每个回归对 `(x_{t-1}, x_t)` 在**原面板索引上时间相邻**；跨缺口对不参与。
5. **INV-5**：`get_classification_summary(df)` 的输出列集合 ⊇ `get_summary(df)` 所读取的列集合。
6. **INV-6**：Rank IC 的第 i 个值来自「因子日 t_i」与「严格晚于 t_i 的首个收益日」，与两表是否共享同一日期集合无关。
7. **INV-7**：同一 `(fingerprint, prior)` 的融合结果**只被计算一次**——`fusion.classify` 的返回置信度不存在两次乘法性 boost。
8. **INV-8**：`confidence` 描述的类别与 `primary_type` 是同一个类别。
9. **INV-9**：`is_hard=True` 蕴含存在有效统计证据且语义与统计不冲突。
10. **INV-10**：`FactorFingerprint` 的既有 13 个字段名与顺序不变（新增只在末尾）。

## 9. 幻觉抑制审查（Step 4 Review）

> 本节在 §1–§8 完稿后的**独立 pass** 勾选（RULE-1），标注 `自查（单视角）`（RULE-4）。

### 9.1 设计基于已验证的调研结论

- [x] 所有设计决策可追溯到 RESEARCH.md —— §2.1 表逐条给出引用；无来源的决策仅 `ar1_obs_sigma=0.03`（已标为配置项并登记 U-3）
- [x] 无未经验证的假设 —— 唯一 ⚠️ 项（S-E forward return 逐字定义）已在 RESEARCH §5.1 标 ⚠️ 且不阻断，本设计改用「按日期严格晚于」这一与仓内 docstring 一致的口径
- [x] 无论证驱动的归因扭曲 —— 检查通过。特别地：OCR#5「JS 崩溃」**未被复现**，本设计未沿用其叙述（降级为防护，见 §7 第 3 行），避免为强化「审计有发现」而接受未证实断言；RESEARCH §5.2 末行同样把 AR(1) 幅度断言降级为机制断言
- [x] 归因扭曲单列（Step 4 要求）—— 发现 1 处候选：OCR#9 称仲裁分支「effectively unreachable」，实测 `fallback_to_mixed` 在 ar1=0.25/6 月场景**可达**（repro_ocr.py 读数）。故本设计不采纳「分支不可达」，只采纳其成立部分：**存在双重融合与两套充足度**（代码可证：`fusion.classify:480` 对已融合结果调用 `_high_confidence_lock`）

### 9.2 替代方案审查

- [x] 至少列 2 个替代方案 —— B / C / D / E 四个，各有否决理由
- [x] 每个替代方案有明确否决理由 —— §5.2–5.5

### 9.3 职责边界审查

- [x] 职责边界清晰 —— §2.3 区分职责外 / 能力边界
- [x] 不越界吞并其他研究范式 —— 明确不做因子回测（U-2）、不做包布局重构、不实现流动性维度（方案 D 否决）

## 10. 对实施的输入

### 10.1 关键工程约束

1. Python `>=3.9`：不得使用 3.10+ 语法（`match`、`X | Y` 类型联合、`str.removeprefix` 之外的 3.10 新增 API）。
2. 红测试改写禁令：`tests/test_semantic_statistical_fusion.py` 的 3 项断言**一字不改**，靠实现转绿。
3. 每项数值变更须留「修复前/后」双读数（F5 先失败记录）。
4. `scipy.stats.norm.cdf` 用于类别概率（已在依赖内，无新增依赖）。

### 10.2 风险与缓解

| 风险 | 缓解措施 |
|------|---------|
| 共轭后验参数敏感 → 分类结果漂移 | 敏感性测试：`ar1_obs_sigma ∈ {0.02,0.03,0.05}` 下 primary_type 不变（对给定先验） |
| 删除 `volume_data` 破坏下游 | 显式 `TypeError`（非静默）；dev-log + README 变更记录声明；登记 U-1 时一并核对 factor_pipeline |
| IC 按日期配对改变历史回测数值 | golden 测试锁定「同日期集合」场景结果不变，仅「异构日期集合」场景改变 |
| `n_periods` 新字段影响下游解包 | 追加在末尾 + `to_dict` 同步；INV-10 测试守护 |

## 11. 未决项登记（四元块）与决策矩阵

**11.1 未决项登记**（承接 RESEARCH §6.4，本阶段新增 U-5~U-17）：

- **U-1 与 factor_pipeline 内化副本的单一事实来源** —— 判据/触发/倾向/证据等级见 RESEARCH §6.4（未闭合，本批无进展；不重复登记）
- **U-2 指纹 13 维的实际增益** —— 同上
- **U-3 `ar1_obs_sigma` 取值依据** —— 同上；本批以配置常数 + 敏感性测试承担
- **U-4 扩展窗口是否值得实现** —— 同上；本批**已按倾向执行**（删除声称），触发条件未变
- **U-5 KG 中「价格类/收益类」实体语义**
  - **判据**：`_make_decision` 的 `is_price_based` 判定所依据的实体集合有显式清单且测试覆盖
  - **触发条件**：`FinancialKnowledgeGraph` 新增实体类型标签（可机械识别：`entity_type` 取值集合扩大）
  - **当前倾向**：为实体增加 `data_source_class` 属性，而非用名字字符串匹配
  - **证据等级**：E3（`semantic.py:384` @68df72a 死条件）
- **U-6 jieba 复合词性标签落入「其他」**
  - **判据**：`pos_mapping` 覆盖 `pseg` 实际产出的全部多字符标签，或有测试断言候选抽取召回率
  - **触发条件**：语义层召回率成为验收指标时
  - **当前倾向**：按标签前缀匹配（`n*` → 名词）
  - **证据等级**：E2（OCR#27 指出，本批未独立复现，标 ⚠️ 待核）
- **U-7 逐行 Python 循环热点**（`_compute_skewness_std` / `_kurtosis_std` / `_compute_js_divergence_mean`）
  - **判据**：向量化后同一 fixture 读数不变且耗时下降 ≥30%
  - **触发条件**：出现真实面板规模的性能报告（`benchmarks/` 目前为空目录）
  - **当前倾向**：`factor_data.skew(axis=1)` 一次算全表
  - **证据等级**：E3
- **U-8 历史列表无界增长**（`fingerprint_history` / `classification_history` / `alert_history` / `conflict_history` / `health_history`）
  - **判据**：有 `max_history` 配置且超限后长度稳定
  - **触发条件**：模块被用于常驻进程（长时监测）
  - **当前倾向**：`collections.deque(maxlen=...)`
  - **证据等级**：E3
- **U-9 `jieba.add_word` 污染进程全局词典**
  - **判据**：构造 tokenizer 不再修改全局状态，或有显式作用域
  - **触发条件**：与同进程其他 jieba 使用者共存成为需求时
  - **当前倾向**：改用 `jieba.Tokenizer(dictionary=...)` 私有实例
  - **证据等级**：E3
- **U-10 `SemanticStatisticalFusion.semantic_analyzer` 建而未用**
  - **判据**：字段被删除或被实际调用
  - **触发条件**：本批后续改动触及 `__init__` 时
  - **当前倾向**：删除（本批未纳入，避免与 §4.5 改动争用同一函数）
  - **证据等级**：E3
- **U-11 依赖无上界 → 构建不可复现**
  - **判据**：`pyproject.toml` 对四个科学计算依赖给出兼容区间
  - **触发条件**：发布到 PyPI 前（本批不发布）
  - **当前倾向**：`numpy>=1.23,<3`、`pandas>=1.5,<3`、`scipy>=1.9,<2`、`statsmodels>=0.14,<1`
  - **证据等级**：E2（本环境 numpy 2.1.3 + pandas 2.2.3 实测可运行，无上界不阻断当前使用）
- **U-12 `statsmodels` 可否降为可选**
  - **判据**：`_manual_ljungbox` 与 `acorr_ljungbox` 读数一致性有测试覆盖
  - **触发条件**：包体积成为约束时
  - **当前倾向**：保留硬依赖（回退实现未验证等价）
  - **证据等级**：E3
- **U-13 `.gitignore` 的 `*.csv` 全仓生效**
  - **判据**：测试 fixture 用 `!tests/fixtures/*.csv` 显式放行
  - **触发条件**：引入 CSV fixture 时（当前无）
  - **当前倾向**：保持现状
  - **证据等级**：E1（`git check-ignore` 可验）
- **U-14 `check_type_migration` 的写副作用**
  - **判据**：查询方法不改状态，或文档显式声明并测试幂等性
  - **触发条件**：出现同一指纹被重复传入的调用方
  - **当前倾向**：拆分 `record()` 与 `check()`
  - **证据等级**：E3
- **U-15 「连续 N 期类型变化」语义**
  - **判据**：`[STATIC,STATIC,DYNAMIC]` 不触发「连续 3 期变化」
  - **触发条件**：迁移告警接入实盘决策流时
  - **当前倾向**：要求窗口内相邻两两不同
  - **证据等级**：E3（OCR#23，本批未修，登记）
- **U-16 `batch_extract` 缺单因子隔离**
  - **判据**：一个因子抛异常不影响其余因子结果
  - **触发条件**：出现真实抛错场景（本批 JS 崩溃未复现）
  - **当前倾向**：不引入静默 try/except；改为在指标层消除抛错源
  - **证据等级**：E2（repro 读数：numpy 2.1.3 下恒定截面不抛错）
- **U-17 语义候选「后出现者覆盖」**
  - **判据**：多实体命中时按 disambiguate 得分择优，且 `data_sources` 去重
  - **触发条件**：已随 O-H3 别名修复一并处理（**本批关闭**，见 §11.3）
- **U-18 包布局标准化（`src/` 布局）**
  - **判据**：`pyproject.toml` 无 `where=['..']` 且 clone 目录名任意时 `pip install .` 可导入
  - **触发条件**：发布 PyPI 或 factor_pipeline 改为依赖安装时
  - **当前倾向**：本批用 `package-dir` 映射消除父目录依赖（§4 表），完整 `src/` 重构另批
  - **证据等级**：E1（`pip install .` + 改名目录可验）
- **U-19 health 评分口径：计算了但不进分的指标 + 双侧 p 值打分**
  - **判据**：`crowding`/`capacity` 各指标与评分函数的映射关系有显式权重表，且每个进入 `metrics` 的指标要么参与评分、要么从 `metrics` 移除；`mk_trend_pvalue` 改为单侧（仅恶化方向）计分
  - **触发条件**：`_evaluate_crowding` / `_evaluate_capacity` / `_evaluate_decay` 的 `metrics` 键集合与对应 `_*_score` 读取的键集合差集非空（可机械识别）
  - **当前倾向**：需用户裁决权重（改权重 = 改变对外健康分数，属产品决策而非缺陷修复），故本批只登记不实施
  - **证据等级**：E3（OCR health#568/#659/#699/#1150/#1228，本批读码复核确认 `position_hhi`/`turnover`/`cap_weighted_concentration` 未参与评分）
- **U-20 `position_hhi` 与 `effective_n` 完全共线**
  - **判据**：两指标不再互为倒数，或其中之一被删除
  - **触发条件**：U-19 裁决落地时
  - **当前倾向**：删除 `position_hhi`，保留 `effective_n` 并改用因子值加权（真实集中度）
  - **证据等级**：E3
- **U-21 比率型指标返回 ±inf**
  - **判据**：所有比率函数在分母趋零时返回 `np.nan` 而非 `±inf`
  - **触发条件**：出现 `±inf` 通过阈值比较的真实告警误报
  - **当前倾向**：统一改为 NaN（调用方普遍只 guard `isnan`）
  - **证据等级**：E3（OCR health#1331）
- **U-22 语义层「前瞻收益」逐字定义未取证**
  - **判据**：取得一个可访问的权威来源，逐字定义 Rank IC 使用 t→t+1 forward return
  - **触发条件**：Wikipedia / SSRN 等被阻断站点在本环境可达
  - **当前倾向**：维持「按日期严格晚于 t 且不跨一个因子期」的口径（与仓内 docstring 一致）
  - **证据等级**：待核（RESEARCH §5.1 S-E 标 ⚠️）

- **U-23 AR(1) 的变异系数筛选尺度依赖**
  - **判据**：筛选判据改为对量纲不敏感的形式，且「价格水平型近单位根序列不被丢弃」有测试覆盖
  - **触发条件**：接入真实面板后被 CV 筛掉的股票占比 > 5%（可机械识别：在 `extract_fingerprint` 计数并断言）
  - **当前倾向**：改用 `std / (std + |mean|)` 类有界形式，或以「序列是否恒定」为判据而非 cv 阈值
  - **证据等级**：E3（OCR 复审 R#4 + 读码复核 `fingerprint.py:196-202`）
- **U-24 退化序列 NaN 经 skew/kurt/autocorr 传播**
  - **判据**：单期恒定不再使整指标变 NaN；`_manual_ljungbox` 在 `n <= lags` 时显式返回 NaN
  - **触发条件**：出现「一个坏周期毁掉整指标」的真实读数（指标为 NaN 而有效期数 >= 3）
  - **当前倾向**：各指标函数入口统一 `np.isfinite` 过滤
  - **证据等级**：E3（OCR 复审 R#5；与本批 O-H2 同族但位于不同函数，O-H2 只护住 JS 分箱）
- **U-25 分类器配置的隐式前提未校验**
  - **判据**：`ClassificationConfig` 校验 `static_ar1_threshold > dynamic_ar1_threshold`；`_compute_confidence` 的 `0.2` 由阈值推导；`abs()` 改显式分支
  - **触发条件**：有调用方改动两个阈值（构造参数出现非默认阈值）
  - **当前倾向**：`0.2 -> (static - dynamic) / 2`
  - **证据等级**：E3（OCR 复审 R#1 + R#8）
- **U-26 基线既有噪音清理**
  - **判据**：`ruff check --select F401,I001` 或等价检查零告警
  - **触发条件**：引入 linter 门禁时（本仓当前无 lint 配置）
  - **当前倾向**：独立小批处理未使用导入与 f-string 急切格式化，避免污染功能修复的 diff
  - **证据等级**：E1（`git show 68df72a` 对比确认这些导入在基线即未被使用，非本批引入）

>
> **状态更新（2026-12-01，P-002 open-items-round2）**：
> - **U-10 已闭环** —— 采「接线复用」而非删除，`from_description` 增 `analyzer` 参数，实测 classify 期间重建 3 → 0。
> - **U-19 部分闭环** —— 触发实测成立（5 个指标不进分）；按用户裁决采「显式分区声明 + `mk_tau` 判向」，权重定标仍开放并并入「真实面板数据」前置簇。键名未加 `diagnostic_` 前缀（避免破坏 6 个既有测试与对外键名）。
> - **U-20 保持登记** —— P-002 裁决未触及共线性。
> - **U-21 已闭环** —— 比率分母趋零改返回 NaN（实测牛熊比曾返回 `inf`）。
> - **U-24 记 FALSIFIED** —— 「单期恒定毁掉 skew 指标」实测未复现（0.6095 vs 0.6152）。
> - **U-4 记 not-met** —— P-002 自查正则粗筛曾误判 TRIGGERED，复核三处循环均作用于不同面板。
> - **U-1 记 OPEN-DEFERRED** —— 实测跨仓 diff = **526 行 @2026-12-01**（原登记转述「约 400 行」已订正）。**同日关系澄清后本项判据已重定义**：本仓为先行/实验仓、`factor_pipeline` 为主维护线，「diff=0」不再是目标；吸收清单见 `docs/PROGRESS.md` §七。
> - **U-23 触发未满足** —— `benchmarks/` 文件数 = 0。
> - **U-25 触发未满足** —— 全仓无调用方赋值两个阈值（hits = `[]`）。
> - **U-26 触发未满足** —— 无 linter 配置文件。

**11.2 决策矩阵**：本批无 Type-1 决策（全部改动有回退点 = git revert，无常驻副作用；U-1 跨仓契约变更才是 Type-1，本批不实施）→ 按 SPEC_PROCESS §Type-1/2 委派，**不启动矩阵**。

**11.3 净收敛核对**（SPEC_PROCESS §净收敛纪律）：本阶段**关闭 1 项**（U-17，判据达成 = 别名索引 + 去重 + 先出现者优先落地于 §4.7），**新开 19 项且全部带可机械识别的触发条件**（U-5~U-26，U-1~U-4 承接自 RESEARCH）→ 满足「关闭 ≥1 或新开 ≥1 且带触发条件」。其中 U-23~U-26 由 Step 10 的 OCR 复审（CHECKLIST §8.6）新增。

---

**Review 签字**: 实施者自查（单视角，RULE-4） 日期: 2026-12-01
