# Factor Fingerprint

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-blue?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" alt="License: MIT">
  <img src="https://img.shields.io/badge/Status-Stable-brightgreen?style=for-the-badge" alt="Status: Stable">
</p>

**因子指纹与自适应分类系统** —— 基于时序稳定性、截面稳定性与语义理解，为量化因子生成唯一"指纹"，实现因子类型的智能识别与差异化处理。

> **核心能力**：指纹提取 → 自适应分类 → 语义-统计融合 → 迁移监测

---

## 目录

- [核心特性](#核心特性)
- [架构概览](#架构概览)
- [快速开始](#快速开始)
- [模块详解](#模块详解)
- [学术依据](#学术依据)
- [与 Factor_Decoupler 的协同](#与-factor_decoupler-的协同)
- [API 参考](#api-参考)
- [文件结构](#文件结构)
- [版本信息](#版本信息)

---

## 核心特性

### 1. 多维度因子指纹提取

| 维度 | 指标 | 说明 |
|------|------|------|
| **时序稳定性** | AR(1)中位数、秩自相关、半衰期 | 衡量因子排序的持续性 |
| **截面稳定性** | 偏度/峰度标准差、JS散度 | 衡量截面分布的稳定性 |
| **综合衍生** | 静态-动态得分、复杂度需求 | 综合判断因子类型 |

### 2. 自适应分类系统

```
AR(1) > 0.80  →  STATIC (静态因子：价值、盈利、质量)
AR(1) < 0.40  →  DYNAMIC (动态因子：反转、波动率变化)
0.40 ~ 0.80   →  MIXED (混合因子：动量)
```

支持**硬分类**（阈值判断）与**软分类**（sigmoid概率加权）两种模式。

### 3. 语义-统计融合

- **冷启动信任语义**：数据不足时，语义分析是唯一可靠依据
- **数据充足信任统计**：统计指纹反映因子本质
- **冲突时保守降级**：语义与统计不一致时，采用最保守的混合管道

### 4. 迁移监测

持续监测因子指纹变化，当因子类型发生迁移时发出预警，支持软过渡权重机制。

---

## 架构概览

```
┌─────────────────────────────────────────────────────────────┐
│                    FactorFingerprinter                       │
│                    (因子指纹提取器)                            │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
│  │ 时序稳定性   │  │ 截面稳定性   │  │ 综合衍生指标         │ │
│  │ AR(1)       │  │ 偏度/峰度   │  │ 静态-动态得分        │ │
│  │ 秩自相关     │  │ JS散度      │  │ 复杂度需求           │ │
│  │ 半衰期      │  │ 覆盖率      │  │                     │ │
│  └──────┬──────┘  └──────┬──────┘  └──────────┬──────────┘ │
│         └─────────────────┼────────────────────┘            │
│                           ↓                                  │
│              ┌─────────────────────────┐                     │
│              │   FactorFingerprint      │                     │
│              │   (指纹向量)              │                     │
│              └────────────┬────────────┘                     │
└───────────────────────────┼─────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│                 AdaptiveFactorClassifier                     │
│                 (自适应分类器)                                 │
├─────────────────────────────────────────────────────────────┤
│  硬分类: 阈值判断 → STATIC / DYNAMIC / MIXED                │
│  软分类: sigmoid概率 → 静态概率 / 混合概率 / 动态概率          │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│              SemanticStatisticalFusion                       │
│              (语义-统计融合)                                   │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
│  │ SemanticPrior│  │ 统计指纹     │  │ ConflictArbitrator │ │
│  │ (语义先验)   │  │ (数据后验)   │  │ (冲突仲裁)          │ │
│  └──────┬──────┘  └──────┬──────┘  └──────────┬──────────┘ │
│         └─────────────────┼────────────────────┘            │
│                           ↓                                  │
│              ┌─────────────────────────┐                     │
│              │   ArbitratedResult       │                     │
│              │   (融合分类结果)          │                     │
│              └─────────────────────────┘                     │
└─────────────────────────────────────────────────────────────┘
```

---

## 快速开始

### 安装

```bash
# 克隆仓库
git clone https://github.com/StormstoutLau/Factor_Fingerprint.git
cd Factor_Fingerprint

# 安装依赖
pip install numpy pandas scipy statsmodels jieba
```

### 基础用法

```python
import pandas as pd
from Factor_Fingerprint import (
    FactorFingerprinter,
    AdaptiveFactorClassifier,
    FactorType,
)

# 准备因子数据 (T x N): 时间 x 股票
factor_data = pd.DataFrame(...)

# 1. 提取指纹
fingerprinter = FactorFingerprinter()
fingerprint = fingerprinter.extract_fingerprint(factor_data)

print(f"AR(1)中位数: {fingerprint.ar1_median:.4f}")
print(f"静态-动态得分: {fingerprint.sd_score:.4f}")

# 2. 分类
classifier = AdaptiveFactorClassifier()
result = classifier.classify(fingerprint)

print(f"硬分类: {result['hard_class'].value}")
print(f"软分类概率: 静态={result['soft_prob']['static']:.2%}")
```

### 语义-统计融合

```python
from Factor_Fingerprint import (
    SemanticStatisticalFusion,
    SemanticPrior,
)

# 构造语义先验
semantic = SemanticPrior.from_description(
    name="动量因子",
    description="过去12个月扣除最近1个月后的累积收益率",
    lookback_windows=[12, 1],
)

# 融合分类
fusion = SemanticStatisticalFusion()
result = fusion.classify(
    fingerprint=fingerprint,
    semantic_prior=semantic,
    data_coverage=0.8,  # 数据覆盖率
)

print(f"融合分类: {result.final_type.value}")
print(f"置信度: {result.confidence:.2%}")
```

### 运行演示

```bash
python demo.py
```

---

## 模块详解

### core/fingerprint.py — 因子指纹提取

| 类/函数 | 说明 |
|---------|------|
| `FactorFingerprinter` | 指纹提取器主类 |
| `FactorFingerprint` | 指纹数据命名元组 |
| `FactorType` | 因子类型枚举 (STATIC/DYNAMIC/MIXED) |
| `FingerprintConfig` | 指纹提取配置 |

**指纹指标说明**：

| 指标 | 类型 | 说明 | 静态因子典型值 | 动态因子典型值 |
|------|------|------|--------------|--------------|
| `ar1_median` | 时序 | AR(1)系数中位数 | > 0.80 | < 0.40 |
| `rank_autocorr` | 时序 | 截面秩自相关 | > 0.95 | < 0.80 |
| `half_life` | 时序 | 自相关系数半衰期 | > 10期 | < 3期 |
| `skewness_std` | 截面 | 偏度标准差 | < 0.05 | > 0.15 |
| `js_divergence_mean` | 截面 | JS散度均值 | < 0.05 | > 0.15 |
| `sd_score` | 综合 | 静态-动态得分 | > 0.70 | < 0.30 |

**阈值设计依据**：

| 指标 | 阈值 | 依据类型 | 理论基础 |
|------|------|---------|---------|
| **AR(1)** | > 0.80 / < 0.40 | **核心分类依据** | Box-Jenkins 时间序列分析：0.80 为"强自相关"临界值，0.40 为"弱自相关"临界值 |
| **秩自相关** | > 0.95 / < 0.80 | 辅助验证 | Spearman 秩相关：> 0.95 表示截面排序几乎不变，< 0.80 表示排序变化显著 |
| **半衰期** | > 10期 / < 3期 | 辅助指标 | 信息衰减理论：自相关衰减至 0.5 所需的滞后阶数，10期以上表示极度持久 |
| **偏度标准差** | < 0.05 / > 0.15 | 截面稳定性 | 分布形态稳定性：各期偏度波动小表示截面分布稳定 |
| **JS散度** | < 0.05 / > 0.15 | 截面稳定性 | Jensen-Shannon 信息论：相邻两期截面分布的相似度，0.05 以下几乎相同 |
| **SD得分** | > 0.70 / < 0.30 | 综合指标 | 加权合成：AR(1) 35% + 秩自相关 30% + 半衰期 20% + 水平/差分 IC 比 15% |

**关键设计要点**：

1. **AR(1) 是唯一硬分类依据**：代码中硬分类仅使用 AR(1) 阈值（0.80 / 0.40），其他指标用于软分类概率和综合评估
2. **阈值具有经验性**：基于金融因子典型特征设定，非严格统计检验临界值
3. **完全可配置**：所有阈值可通过 `ClassificationConfig` 调整，适应不同市场

**金融直觉解释**：

- **静态因子**（PB、ROE）：公司基本面变化缓慢，AR(1) 通常 > 0.80，截面排序稳定（秩自相关 > 0.95）
- **动态因子**（反转、换手率变化）：信号衰减快，AR(1) 通常 < 0.40，截面排序变化大（秩自相关 < 0.80）
- **混合因子**（动量）：介于两者之间，0.40 ~ 0.80

### core/classifier.py — 自适应分类

| 类 | 说明 |
|----|------|
| `AdaptiveFactorClassifier` | 自适应分类器 |
| `ClassificationConfig` | 分类阈值配置 |
| `ClassificationResult` | 分类结果 |

**分类阈值**（可配置）：

```python
config = ClassificationConfig(
    static_ar1_threshold=0.80,   # AR(1) > 0.80 → 静态
    dynamic_ar1_threshold=0.40,  # AR(1) < 0.40 → 动态
    soft_boundary=True,          # 启用软边界
    sigmoid_steepness=10.0,      # sigmoid陡峭度
)
```

### core/semantic.py — 语义理解

| 类/函数 | 说明 |
|---------|------|
| `FactorSemanticUnderstanding` | 语义理解系统主类 |
| `FinancialTokenizer` | 金融增强分词器 |
| `FinancialKnowledgeGraph` | 金融知识图谱 |
| `SemanticMatcher` | 语义相似度匹配器 |
| `extract_from_text` | 从文本提取因子元数据 |

**支持的语义分析**：
- 因子名称识别（动量、价值、质量等）
- 时间窗口提取（"过去12个月"、"20日"）
- 数据来源识别（财报、行情、另类数据）
- 构造方式分类（累积收益、比值、排名等）

### core/semantic_fusion.py — 语义-统计融合

| 类 | 说明 |
|----|------|
| `SemanticStatisticalFusion` | 融合分类主类 |
| `SemanticPrior` | 语义先验分布 |
| `BayesianFactorClassifier` | 贝叶斯分类器 |
| `ConflictArbitrator` | 冲突仲裁引擎 |
| `ArbitratedResult` | 仲裁结果 |

**冲突处理策略**：

| 数据覆盖率 | 信任偏向 | 冲突处理方式 |
|-----------|---------|------------|
| < 30% | 语义优先 | 采用语义分类，标记低置信度 |
| 30% ~ 70% | 加权融合 | 贝叶斯后验 = 先验 × 似然 |
| > 70% | 统计优先 | 采用统计分类，语义辅助验证 |

### core/monitor.py — 迁移监测

| 类 | 说明 |
|----|------|
| `FactorFingerprintMonitor` | 指纹监测器 |
| `MonitorConfig` | 监测配置 |
| `MigrationAlert` | 迁移预警 |

---

## 学术依据

### 经典基础

- **Barra 多因子模型** — 因子分类与风险分解的标准框架
- **Carhart (1997)** — 四因子模型中的动量因子定义
- **Fama-French (1993, 2015)** — 价值、规模、盈利、投资因子的经典定义

### 前沿方法关联

| 方法 | 代表文献 | 与当前实现的关联 |
|------|---------|----------------|
| **因子模型** | Bai & Ng (2002), *Econometrica* | 指纹指标可扩展至因子载荷分析 |
| **交互固定效应** | Bai (2009), *Econometrica* | 截面稳定性分析的理论基础 |
| **文本分析** | Loughran & McDonald (2011), *JFE* | 金融文本分析的词典方法 |
| **知识图谱** | 金融语义网络 | 因子构造规则的图表示 |

---

## 与 Factor_Decoupler 的协同

Factor_Fingerprint 与 Factor_Decoupler 构成完整的因子处理流水线：

```
Factor_Fingerprint                Factor_Decoupler
─────────────────                ─────────────────
提取指纹 → 分类因子                    差异化处理
    STATIC  ─────────────────────→  跳过解耦（保留截面排序）
    DYNAMIC ─────────────────────→  三重中性化（提取新息）
    MIXED   ─────────────────────→  条件性解耦
```

详细协同设计参见 [factor_pipeline/pipelines_v2.py](../factor_pipeline/pipelines_v2.py)。

---

## 与 Factor_Imputer 的区别

### 定位差异

| 维度 | Factor_Imputer_v2.0 | Factor_Fingerprint |
|------|---------------------|-------------------|
| **核心目标** | 选择最优**插补策略** | 选择最优**解耦策略** |
| **类型体系** | 业务语义（财务/估值/技术/宏观） | 投资逻辑（静态/动态/混合） |
| **检测依据** | 分布形态 + 缺失模式 | 时序持续性 + 截面稳定性 |
| **理论基础** | 启发式规则 | 时间序列分析 + 信息论 |
| **输出用途** | 插补方法参数（分组方式、权重） | 解耦/中性化决策 |
| **语义融合** | 关键词匹配（计划中） | 完整的语义-统计贝叶斯融合 |
| **迁移监测** | 无 | 有（持续监测类型变化） |

### 类型体系对比

**Factor_Imputer 的业务分类**（用于插补）：
- `financial` — 财务因子（ROE、营收等）→ 行业分组中位数插补
- `valuation` — 估值因子（PE、PB 等）→ 行业分组中位数插补
- `growth` — 成长因子（增长率）→ KNN/滚动插补
- `technical` — 技术因子（MACD、RSI）→ 前向填充
- `quality` — 质量因子 → 行业分组插补
- `risk` — 风险因子 → 市值分组插补
- `macro` — 宏观因子 → 前向填充/滚动窗口

**Factor_Fingerprint 的投资逻辑分类**（用于解耦）：
- `STATIC` — 静态因子（PB、ROE）→ **跳过解耦**，保留截面排序
- `DYNAMIC` — 动态因子（反转、换手率变化）→ **三重中性化**，提取时序新息
- `MIXED` — 混合因子（动量）→ **条件性解耦**

### 互补关系

```
数据输入
    ↓
[Factor_Imputer]  ← 业务分类（财务/估值/技术）
    ↓
缺失值插补（截面中位数/ffill/滚动窗口）
    ↓
[Factor_Fingerprint]  ← 投资逻辑分类（静态/动态/混合）
    ↓
解耦决策（跳过/三重中性化/条件解耦）
    ↓
纯净信号输出
```

**类比**：
- Factor_Imputer 的因子类型 = **医院科室分类**（内科/外科/儿科）→ 决定治疗方式（插补方法）
- Factor_Fingerprint 的因子类型 = **疾病性质分类**（急性/慢性/混合型）→ 决定用药策略（解耦策略）

两者**互补而非替代**，共同构成完整的因子预处理流水线。

---

## API 参考

### FactorFingerprinter

| 方法 | 签名 | 说明 |
|------|------|------|
| `extract_fingerprint` | `(data: pd.DataFrame) -> FactorFingerprint` | 提取单因子指纹 |
| `batch_extract` | `(data_dict: Dict[str, pd.DataFrame]) -> Dict[str, FactorFingerprint]` | 批量提取 |

### AdaptiveFactorClassifier

| 方法 | 签名 | 说明 |
|------|------|------|
| `classify` | `(fingerprint: FactorFingerprint) -> ClassificationResult` | 分类单因子（dataclass，属性访问） |
| `batch_classify` | `(fingerprints: Dict[str, FactorFingerprint]) -> Dict[str, ClassificationResult]` | 批量分类 |
| `get_classification_summary` | `(classifications: Dict[str, ClassificationResult]) -> pd.DataFrame` | 分类明细表 |
| `get_summary` | `(df: pd.DataFrame) -> Dict[str, Any]` | 对上一行的表做汇总统计 |

### SemanticStatisticalFusion

| 方法 | 签名 | 说明 |
|------|------|------|
| `classify` | `(description: str, fingerprint: FactorFingerprint, data_months: int = 0) -> ArbitratedResult` | 融合分类（语义描述 + 统计指纹 + 数据月数） |
| `classify_batch` | `(descriptions, fingerprints, data_months=None) -> Dict[str, ArbitratedResult]` | 批量融合分类 |

### BayesianFactorClassifier

| 方法 | 签名 | 说明 |
|------|------|------|
| `classify_with_prior` | `(fingerprint, prior=None, data_sufficiency=None) -> ClassificationResult` | 正态-正态共轭后验融合；`confidence` = 后验落在胜出类别域内的概率 |

### FactorHealthMonitor

| 方法 | 签名 | 说明 |
|------|------|------|
| `evaluate_health` | `(factor_name, factor_data, returns_data=None, market_cap_data=None) -> FactorHealthReport` | 五维健康度评估 |
| `evaluate_health_batch` | `(factor_dict, returns_data=None, market_cap_data=None) -> Dict[str, FactorHealthReport]` | 批量评估 |

---

## 文件结构

```
Factor_Fingerprint/
├── __init__.py                 # 包入口，导出核心类（含 health）
├── pyproject.toml              # PEP 621 元数据与依赖声明
├── core/
│   ├── __init__.py             # 核心子包入口
│   ├── fingerprint.py          # 因子指纹提取器
│   ├── classifier.py           # 自适应分类器
│   ├── semantic.py             # 语义理解系统
│   ├── semantic_fusion.py      # 语义-统计融合（共轭后验）
│   ├── monitor.py              # 迁移监测
│   └── health.py               # 五维健康度监测
├── tests/
│   ├── conftest.py             # 路径注入（替代硬编码绝对路径）
│   ├── test_health_phase{2..7}.py
│   ├── test_fingerprint_golden.py
│   ├── test_classifier_contract.py
│   ├── test_bayesian_posterior.py
│   ├── test_health_alignment.py
│   ├── test_semantic_layer.py
│   ├── test_monitor_distance.py
│   ├── test_packaging.py
│   └── test_semantic_statistical_fusion.py
├── spec/
│   ├── SPEC 流程四文档（review-remediation/）
│   └── templates/              # RESEARCH/DESIGN/IMPLEMENTATION/CHECKLIST 模板
├── SPEC_PROCESS.md             # Spec 驱动开发规范（本仓遵守的流程宪法）
├── docs/                       # 设计与研究文档、PROGRESS、dev-log
├── demo.py                     # 演示脚本
└── README.md                   # 本文档
```

---

## 版本信息

- **版本**: v1.1.0
- **Python**: 3.10+
- **依赖**: numpy, pandas, scipy, statsmodels, jieba
- **构建日期**: 2026.05.17
- **状态**: STABLE
- **许可证**: MIT

---

## 变更记录

### v1.1.0（2026-12-01）

按外部评审意见与 `open-code-review` 独立审计修复，流程见 [spec/review-remediation/](spec/review-remediation/)。

**追加（P-002 未决项闭环第二轮，见 [spec/open-items-round2/](spec/open-items-round2/)）**

- 衰减维度不再把「IC 显著改善」与「显著恶化」判为同分（Mann-Kendall 双侧 p 值改用已有 `mk_tau` 判向）。修复前实测两者衰减得分同为 0.1。
- 比率型指标（多空收益衰减比、牛熊IC比）在分母趋零时返回 NaN 而非 ±inf —— 后者会穿过 `not np.isnan(...)` 守卫与阈值比较，造成假告警。
- 健康度指标显式分区为 `SCORING_METRICS` / `DIAGNOSTIC_METRICS`，5 个「计算了但不进分」的指标不再隐身。
- `SemanticStatisticalFusion` 复用语义分析器实例，不再每次分类重建分词+知识图谱栈。

**破坏性变更**

- 删除 `FactorHealthMonitor.evaluate_health` / `evaluate_health_batch` 的 `volume_data` 参数：该参数被接受、被透传、被文档描述，但从未参与任何计算。
- 删除 `ClassificationConfig.mixed_zone_width` 与 `MonitorConfig.migration_consecutive`（死配置）。
- `AdaptiveFactorClassifier.get_summary` 返回键变更：删除 `boundary_count` / `avg_ar1`（其数据源列在本类任何产出中都不存在，旧方法必定 `KeyError`），新增 `unknown_count` / `hard_count`。

**正确性修复**

- `pyproject.toml` 声明 `jieba`（此前按声明安装后 `import Factor_Fingerprint` 直接失败）。
- `complexity_need` 的条件表达式优先级缺陷：`js_mean` 为 NaN 时整个加权和被清零。
- `_exponential_weights` 半衰期口径改为 `ln2/halflife`（此前半衰期处权重比为 e 而非 2）。
- AR(1) 改为在原索引上 `shift(1)` 后成对去 NaN（此前把跨缺口的不相邻两期当作 lag-1）。
- Rank IC 改为按日期索引配对（此前按行位置，收益表日期集合不同则静默错配）；牛熊IC比与波动率条件IC同步改为按日期对齐。
- 语义-统计融合实现真正的正态-正态共轭后验，并消除「先验融合两次」；数据充足度改为基于期数与截面覆盖率。
- 知识图谱别名索引（此前别名从不被检索）；`SemanticMatcher` 次级匹配死分支。
- 全 NaN 指纹的迁移距离改为「不可比」（此前返回 0.0，恰在数据最不足时压制告警）。
- `FingerprintConfig` 在构造期拒绝非正的 `decay_halflife` / `min_window`（此前 `decay_halflife=0` 产出全 NaN 权重、负值会**静默反转衰减方向**，使越旧的期权重越高）。
- `classify` 的 UNKNOWN 分支不再标 `is_hard=True`；`confidence` 与 `primary_type` 同源。
- 顶层导出 `FactorHealthMonitor` 等 health 公共 API。
- `demo.py` 不再在分类步骤崩溃（对 dataclass 做字典下标）。

**测试与仓库卫生**

- 新增 7 个测试文件；测试总数 126 → 209，全绿（基线为 3 failed）。
- 删除测试与 `demo.py` 中硬编码的盘符绝对路径，改由 `tests/conftest.py` 注入。
- 取消跟踪误提交的 `core/__pycache__/*.pyc`；`.gitignore` 补 `.env` 族。
- 打包改为 `package-dir` 映射，不再依赖 checkout 目录名。
