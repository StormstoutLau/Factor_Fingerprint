# 实施文档：外部评审意见修复（review-remediation）

---
id: review-remediation-IMPLEMENTATION
type: design
version: 1.0
status: verified
date: 2026-12-01
depends: [review-remediation-DESIGN, review-remediation-RESEARCH]
upstream: null
---

> **Feature**: review-remediation
> **创建日期**: 2026-12-01
> **状态**: verified（Step 6 Review 已执行，见 §9）
> **Spec 步骤**: Step 5-6
> **基于设计**: [DESIGN.md](./DESIGN.md)
> **基于调研**: [RESEARCH.md](./RESEARCH.md)

---

## 1. 实施概述

按 DESIGN §3.2 的模块划分逐项落地：数值语义修正（fingerprint / health）、列契约与置信度一致性（classifier）、共轭后验与单一融合点（semantic_fusion）、语义层死分支与别名（semantic）、依赖与打包声明（pyproject / .gitignore）、公共 API 导出（`__init__.py`）、演示脚本可运行（demo.py）、测试卫生与 golden 覆盖（tests/）。

每项修复 = 先写**会失败的测试**（红）→ 改实现（绿），红/绿两读数记入 [CHECKLIST.md](./CHECKLIST.md) §2 证据列（F5）。

## 2. 工程细节

### 2.1 技术栈

| 组件 | 技术 | 版本（本环境实测） | 验证状态 |
|------|------|------|---------|
| 语言 | Python | 3.13.5（下限声明 3.9） | ✅ |
| 依赖管理 | pyproject.toml (PEP 621) | setuptools>=61 | ✅ |
| numpy | 依赖 | 本地 2.1.3 / PyPI 最新 2.5.5 | ✅ 已查询 PyPI |
| pandas | 依赖 | 本地 2.2.3 / PyPI 最新 3.1.2 | ✅ 已查询 PyPI |
| scipy | 依赖 | 本地 1.15.3 / PyPI 最新 1.18.1 | ✅ 已查询 PyPI |
| statsmodels | 依赖 | 本地 0.14.4 / PyPI 最新 0.15.0 | ✅ 已查询 PyPI |
| **jieba** | **新增声明** | 本地 0.42.1 / PyPI 最新 **0.42.1** | ✅ 已查询 PyPI（上游最后发布即 0.42.1） |
| pytest | 测试 | 9.0.3 | ✅ |

### 2.2 依赖版本验证

| 依赖 | 声明版本 | PyPI 最新 | 兼容性 | 验证方式 |
|------|---------|----------|--------|---------|
| numpy | 不加界（U-11） | 2.5.5 | ✅ 本地 2.1.3 全测通过 | `curl pypi.org/pypi/numpy/json` |
| pandas | 不加界 | 3.1.2 | ✅ 本地 2.2.3 | 同上 |
| scipy | 不加界 | 1.18.1 | ✅ 本地 1.15.3 | 同上 |
| statsmodels | 不加界 | 0.15.0 | ✅ 本地 0.14.4 | 同上 |
| jieba | 不加界 | 0.42.1 | ✅ 本地 0.42.1 | 同上 |

> **不加界的理由**：本仓从未发布到 PyPI，加界属另一决策（U-11 已登记触发条件 = 发布前）。本批只做「声明存在性」修复，不引入未验证的区间约束。

### 2.3 本批使用的 stdlib / 三方 API 及其最低版本（Step 6 stdlib 下限检查）

| API | 引入处 | 最低可用 | 在 `>=3.9` |
|------|-------|---------|-----------|
| `math.log2` | `_exponential_weights` | 3.3 | ✅ |
| `math.isnan` | `_derive_complexity_need` 等 | 3.0 | ✅ |
| `scipy.stats.norm.cdf` | 后验类别概率 | scipy 0.x 起 | ✅ |
| `pandas.Index.searchsorted` | `_compute_ic_series` | pandas 0.x 起 | ✅ |
| `pandas.Series.shift` | `_compute_ar1_median` | pandas 0.x 起 | ✅ |
| `dataclasses.field` | 已有 | 3.7 | ✅ |
| `dict.get` / `collections.Counter` | `get_summary` | 3.x | ✅ |
| `str.removeprefix` / `match` / `X\|Y` 联合 | **未使用** | — | ✅ 无 3.10+ 专属语法 |

### 2.4 文件结构（变更面）

```
Factor_Fingerprint/
├── SPEC_PROCESS.md                  # 新增（流程规范迁入，迁移最小集）
├── AGENTS.md                        # 新增（规范操作摘要桥）
├── pyproject.toml                   # 改：jieba、package-dir 映射、版本声明
├── .gitignore                       # 改：.env 族
├── __init__.py                      # 改：导出 health
├── core/
│   ├── fingerprint.py               # 改：R-02 / R-05 / O-H2 / n_periods
│   ├── classifier.py                # 改：R-03 / O-M1 / O-M2 / O-M5
│   ├── semantic_fusion.py           # 改：R-06 / OCR#9 #31 #32 / O-M6
│   ├── semantic.py                  # 改：O-H3 / O-H4
│   ├── health.py                    # 改：R-04
│   └── monitor.py                   # 改：O-M3 / O-M4
├── demo.py                          # 改：O-C1
├── tests/
│   ├── conftest.py                  # 新增：路径注入（替代 6 处硬编码）
│   ├── test_health_phase{2..7}.py   # 改：删硬编码 sys.path
│   ├── test_fingerprint_golden.py   # 新增：R-02/R-05/O-H2/INV-2..4
│   ├── test_classifier_contract.py  # 新增：R-03/O-M1/O-M2/INV-5/8/9
│   ├── test_health_alignment.py     # 新增：R-04/INV-6
│   ├── test_semantic_layer.py       # 新增：O-H3/O-H4
│   └── test_monitor_distance.py     # 新增：O-M3
└── spec/review-remediation/         # 本四文档
```

## 3. 模块实施

### 3.1 `core/fingerprint.py`

**职责**（DESIGN §3.2）：指纹数值语义正确化。

| 实施点 | 签名/形态 | 回退点 |
|--------|----------|--------|
| `n_periods` 字段 | `FactorFingerprint` 末位新增 `n_periods: int = 0`；`to_dict` 同步 | 单字段追加，INV-10 测试守护 |
| `_derive_complexity_need` | 先算 `js_term`（NaN→0.0）再求三项加权和 | 单函数内改动 |
| `_exponential_weights` | `np.exp(-math.log(2) * np.arange(n)[::-1] / halflife)` | 单函数 |
| `_compute_ar1_median` | 不再 `dropna()` 后取相邻；改为 `s.shift(1)` 与原 `s` 成对，`mask = both notna`；有效样本数 = **有效对数** | 单函数 |
| `_compute_js_divergence_mean` | `if not (max_val > min_val) or not finite → continue` | 单函数 |
| 模块/类 docstring | 删除「扩展窗口 + 记忆衰退，避免前瞻偏差」，改为「在调用方给定的样本切片上一次性计算；前瞻安全由调用方切片责任」+ 标注哪些指标使用衰退权重 | 纯文档 |

**低效操作排除**：

| 潜在低效 | 排除措施 |
|---------|---------|
| `_compute_ar1_median` 逐列 `np.column_stack` + `lstsq` | 保留（已是 O(T) 闭式最小二乘；向量化属 U-7 性能项，本批不动） |
| 新增 `norm.cdf` 调用 | 仅 3 次/因子，可忽略 |

### 3.2 `core/classifier.py`

| 实施点 | 形态 | 回退点 |
|--------|------|--------|
| UNKNOWN 早退 | `is_hard=False` 显式传入 | 单行 |
| confidence 与 primary 同源 | `_compute_confidence` 改为接收**胜出类别**与 ar1，由该类别的判定域计算；`classify` 用 `primary_type` 而非 `hard_class` | 单函数 + 调用点 |
| `get_summary` 列契约 | 只读 `primary_type` / `confidence` / `is_hard`；键集见 DESIGN §4.3；空表安全 | 单方法 |
| 删除 `_is_in_boundary_zone` + `mixed_zone_width` | 死代码（OCR#16） | 删除可 revert |
| 类 docstring | 改为 dataclass 属性访问示例 | 纯文档 |

### 3.3 `core/semantic_fusion.py`

| 实施点 | 形态 | 回退点 |
|--------|------|--------|
| 共轭后验 | 新增 `_posterior_ar1(fp, prior, sufficiency) -> (mu_n, sd_n)`；`classify_with_prior` 用它产出类别概率与置信度（DESIGN §4.4） | 新私有方法 + 一个公开方法体 |
| 删除死变量 | `prior_prob` / `likelihood_prob` 随重写消失（OCR#31） | — |
| 数据充足度单点 | 删除 `_estimate_data_weight`；`_compute_data_sufficiency` 改按期数+覆盖率+有效性；`classify_with_prior` 接受 `data_sufficiency` 参数 | 单函数 |
| 去双重融合 | `fusion.classify` 不再对已融合结果调 `_high_confidence_lock`（OCR#9） | 单方法 |
| `_high_confidence_lock` | `is_hard` 继承入参而非强制 True；不再无条件 ×1.1（OCR#32） | 单方法 |
| `classify_batch` | 缺失指纹 → 记 `logger.warning` 并仍走冷启动路径（不静默当有数据） | 单函数 |
| `from_extracted_rule` | 接入 `rule.inferred_factor_type` + `STABILITY_TO_TYPE`（OCR#30） | 单方法 |

### 3.4 `core/semantic.py`

| 实施点 | 形态 | 回退点 |
|--------|------|--------|
| alias→name 索引 | `FinancialKnowledgeGraph._build_alias_index()`，`disambiguate` 先解析别名；候选按得分择优、`data_sources` 去重（U-17 关闭） | 单类 |
| matcher 死分支 | `for word in pattern` → `for word in jieba.lcut(pattern) if len(word) > 1`（OCR#8） | 单方法 |

### 3.5 `core/health.py`

| 实施点 | 形态 | 回退点 |
|--------|------|--------|
| IC 日期配对 | 见 DESIGN §4.6；`searchsorted(side='right')` 取严格晚于 t 的首个收益日 | 单方法 |
| 索引单调校验 | 非单调 → `ValueError` | 同上 |
| 删除 `volume_data` | `evaluate_health` / `evaluate_health_batch` 签名 + docstring + README_EN/CODE_WIKI 表 | 签名变更，revert 即回 |

### 3.6 `core/monitor.py`

| 实施点 | 形态 | 回退点 |
|--------|------|--------|
| 全 NaN 距离 | 有效对数为 0 → `np.nan` | 单函数 |
| `migration_consecutive` | 删除（死配置，OCR#20） | 删除可 revert |

### 3.7 `pyproject.toml` / `.gitignore` / `__init__.py` / `demo.py`

```toml
[project]
requires-python = ">=3.10"          # 与 README 对齐（S-02 仲裁：取二者交集上界，README 已对外声称 3.10+）
dependencies = ["numpy","pandas","scipy","statsmodels","jieba"]

[tool.setuptools]
packages = ["Factor_Fingerprint", "Factor_Fingerprint.core"]
[tool.setuptools.package-dir]
Factor_Fingerprint = "."            # 不再依赖父目录名（O-C2）
```

> **S-02 仲裁修正**：RESEARCH §5.3(b) 初稿倾向「以 `>=3.9` 为下限」，实施阶段核对 README 对外徽章亦为 3.10+ → 改为 **`>=3.10`** 并在 README 保留 3.10+。理由：两处真值源冲突时取**对外已声称的更严值**，避免「声称支持 3.9 但从未在 3.9 上验证」。此为 Step 6 发现的与设计不一致项，已回写 DESIGN §2.1 之外的本处说明（见 §9.3）。

`.gitignore` 增 `.env` / `.env.*` / `!.env.example`；`__init__.py` 增 health 导出；`demo.py` 改属性访问 + 用 `inferred_factor_type` 做一致性比对 + 种子改用 `hash(col)` 全名。

## 4. 接口实施

DESIGN §4 的 7 个接口签名逐条落地，**签名一致性**：

| DESIGN | 实施位置 | 一致 |
|--------|---------|------|
| §4.1 `n_periods` | `core/fingerprint.py` `FactorFingerprint` | ✅ |
| §4.2 `classify` 行为修正 | `core/classifier.py` `classify` / `_compute_confidence` | ✅ |
| §4.3 `get_summary` 列契约 | `core/classifier.py` `get_summary` | ✅ |
| §4.4 `classify_with_prior(fp, prior, data_sufficiency=None)` | `core/semantic_fusion.py` | ✅ |
| §4.5 `fusion.classify` 单融合点 | `core/semantic_fusion.py` | ✅ |
| §4.6 `evaluate_health` 去 `volume_data` | `core/health.py` | ✅ |
| §4.7 其余窄接口 | 各模块 | ✅ |

## 5. 兼容性

### 5.1 Python 版本

| Python | 支持 | 说明 |
|--------|------|------|
| 3.13.5 | ✅ 实测 | 本环境，全量测试 |
| 3.10 | ✅ 声明下限 | 未在本环境实测（无 3.10 解释器）→ CHECKLIST §7 标「未实测」 |
| 3.9 | ❌ 不再声称 | 见 §3.7 仲裁 |

### 5.2 向后兼容（破坏性变更清单）

| 变更 | 影响 | 处置 |
|------|------|------|
| 删除 `evaluate_health(volume_data=...)` | 传该关键字的调用方 `TypeError` | 显式失败优于静默无效；dev-log 声明 |
| 删除 `ClassificationConfig.mixed_zone_width` | 显式传该参数的调用方 `TypeError` | 同上 |
| 删除 `MonitorConfig.migration_consecutive` | 同上 | 同上 |
| `get_summary` 返回键变化 | 读 `boundary_count`/`avg_ar1` 的代码 KeyError | 该方法此前**必定 KeyError**，无可用旧行为 |
| `FactorFingerprint` 新增末位字段 | 位置解包 13 元组的代码不受影响；`==` 比较旧构造对象不受影响（默认值相等） | INV-10 测试 |
| 数值口径变更（complexity_need / rank_autocorr / AR(1) / IC / 融合置信度） | 下游结果漂移 | 版本升 **1.1.0**；CHANGELOG/dev-log 记录 |

### 5.3 依赖兼容

| 组合 | 兼容性 | 验证 |
|------|--------|------|
| numpy 2.1.3 + pandas 2.2.3 + scipy 1.15.3 + statsmodels 0.14.4 + jieba 0.42.1 | ✅ | 本环境全量 pytest |
| 仅装声明依赖（无 jieba 场景） | ✅ 修复后不再需要 jieba 之外的隐式依赖 | INV-1 测试（拦截 jieba 导入） |

## 6. 错误处理实施

| 错误场景（DESIGN §7） | 异常类型 | 实施位置 | 测试 |
|------------------------------|---------|---------|------|
| 期数 < min_window | 无（返回空指纹） | `extract_fingerprint` | `test_fingerprint_golden.py::test_short_panel` |
| 截面恒定 | 无（跳过期对） | `_compute_js_divergence_mean` | `test_degenerate_cross_section_no_warning` |
| 收益索引非单调 | `ValueError` | `_compute_ic_series` | `test_health_alignment.py::test_non_monotonic_index_raises` |
| `get_summary` 空表 | 无（全 0） | `get_summary` | `test_classifier_contract.py::test_get_summary_empty` |
| 全 NaN 指纹距离 | 返回 NaN | `_compute_fingerprint_distance` | `test_monitor_distance.py::test_all_nan_is_incomparable` |

## 7. 不变式实施

| 不变式 | 实施位置 | 验证方式 |
|---------------------------|---------|---------|
| INV-1 | `pyproject.toml` + `__init__.py` | `test_packaging.py::test_import_without_jieba`（拦截导入，E2） |
| INV-2 | `_derive_complexity_need` | `test_complexity_need_ignores_nan_js` |
| INV-3 | `_exponential_weights` | `test_exponential_weights_half_life`（断言比值 == 2） |
| INV-4 | `_compute_ar1_median` | `test_ar1_pairs_must_be_adjacent` |
| INV-5 | `get_summary` / `get_classification_summary` | `test_get_summary_consumes_real_columns` |
| INV-6 | `_compute_ic_series` | `test_ic_pairs_by_date_not_position` |
| INV-7 | `fusion.classify` | `test_no_double_fusion_boost` |
| INV-8 | `classify` | `test_confidence_describes_primary` |
| INV-9 | `classify` / `classify_with_prior` | `test_unknown_is_not_hard`、既有 3 红测试 |
| INV-10 | `FactorFingerprint` | `test_fingerprint_field_order_stable` |

## 8. 测试策略

### 8.1 单元测试

| 模块 | 测试文件 | 新增测试数 | 覆盖目标 |
|------|---------|--------|----------|
| fingerprint | `test_fingerprint_golden.py` | 10 | 每个被修指标 1 个确定性断言 + 1 个退化输入 |
| classifier | `test_classifier_contract.py` | 8 | 列契约、置信度一致性、空表 |
| semantic_fusion | 既有 `test_semantic_statistical_fusion.py`（3 红转绿）+ 新增 4 | 4 | 后验数学、无双重融合、充足度 |
| health | `test_health_alignment.py` | 6 | IC 日期配对、单调校验、volume_data 移除 |
| semantic | `test_semantic_layer.py` | 5 | 别名解析、matcher 0.5 档可达 |
| monitor | `test_monitor_distance.py` | 3 | 全 NaN 不可比 |
| packaging | `test_packaging.py` | 3 | INV-1、`__init__` 导出、无硬编码路径 |

### 8.2 集成测试

`demo.py` 全量跑通（4 个 demo 函数无异常）作为端到端冒烟；`pytest` 全绿为门禁。

### 8.3 属性测试（按不变式）

- INV-3 对 `halflife ∈ {1,6,12,36}` 参数化断言权重比 == 2。
- INV-6 对「收益表相对因子表有 0 / +1 / -1 个前置日期」三种偏移参数化，断言 IC 序列不变（只要共同日期集合覆盖不变）。
- 敏感性：`ar1_obs_sigma ∈ {0.02,0.03,0.05}` 下 `test_full_pipeline_with_description` 的 `primary_type` 恒为 STATIC。

## 9. 幻觉抑制审查（Step 6 Review）

> 本节在 §1–§8 完稿后的**独立 pass** 勾选（RULE-1），标注 `自查（单视角）`（RULE-4）。

### 9.1 依赖版本验证

- [x] 所有依赖版本已查询 PyPI 确认存在 —— §2.2 五行均有 PyPI 读数（`pypi.org/pypi/<p>/json`，读取日 2026-12-01）
- [x] 无虚构的库或函数 —— 新增用到的 `scipy.stats.norm.cdf` / `Index.searchsorted` / `Series.shift` / `math.log2` 均为本环境已装版本实测可用
- [x] 版本兼容性已验证 —— §5.3 组合在本环境全量 pytest 通过

### 9.2 接口签名验证

- [x] 所有接口签名与 DESIGN.md §4 一致 —— §4 表逐条对照
- [x] 所有签名可实现 —— 共轭后验闭式已在实现前用独立脚本手算复核（见 CHECKLIST §2 证据）

### 9.3 实施与设计对齐

- [x] 每个模块对应 DESIGN §3.2 的一个模块 —— §3 小节与 DESIGN §3.2 表一一对应
- [x] 每个接口对应 DESIGN §4 的一个接口 —— §4 表
- [x] 无设计未覆盖的实施 —— **1 处偏离已回写**：`requires-python` 由 DESIGN §10.1「>=3.9」改为「>=3.10」，理由见 §3.7 注；DESIGN §10.1 的约束（不得用 3.10+ 专属 API）仍然生效，实施未使用任何 3.10+ API
- [ ] **派生需求（Step 8 登记）**：`ar1_obs_sigma` 默认值 0.03、`data_sufficiency` 下限 0.05、`coverage/0.8` 归一化、充足度权重 0.5/0.3/0.2 —— 均为 DESIGN 未显式声明、实施中自行产生的常量，已按 Step 8 要求登记于 CHECKLIST §2.7

### 9.4 低效操作排除

- [x] 无 O(n²) 可优化为 O(n log n) 的新增操作 —— 别名索引为一次性 O(Σaliases) 构建，查询 O(1)
- [x] 无不必要 I/O
- [x] 无重复计算 —— 充足度由调用方算一次透传（消除 DESIGN §3.1 所述双算）

## 10. 实施步骤

### Step 1: 声明面（低风险先行）

- 文件: `pyproject.toml`、`.gitignore`、`__init__.py`
- 内容: jieba 依赖、package-dir、`.env`、health 导出
- 测试: `test_packaging.py`

### Step 2: 指纹数值

- 文件: `core/fingerprint.py`
- 内容: R-02 / R-05 / O-H2 / `n_periods`
- 测试: `test_fingerprint_golden.py`

### Step 3: 分类器契约

- 文件: `core/classifier.py`
- 内容: R-03 / O-M1 / O-M2 / O-M5
- 测试: `test_classifier_contract.py`

### Step 4: 融合层后验

- 文件: `core/semantic_fusion.py`
- 内容: R-06 / OCR#9 #30 #31 #32 / O-M6
- 测试: 既有 3 红测试 + `test_no_double_fusion_boost` 等

### Step 5: 语义层

- 文件: `core/semantic.py`
- 内容: O-H3 / O-H4
- 测试: `test_semantic_layer.py`

### Step 6: 健康度与监测

- 文件: `core/health.py`、`core/monitor.py`
- 内容: R-04 / O-M3 / O-M4
- 测试: `test_health_alignment.py`、`test_monitor_distance.py`

### Step 7: 测试卫生与演示

- 文件: `tests/conftest.py`、`tests/test_health_phase*.py`、`demo.py`
- 内容: 去硬编码路径、O-C1
- 测试: `test_packaging.py::test_no_hardcoded_paths`

### Step 8: 文档与提交

- 文件: `README*.md`、`CODE_WIKI*.md`、`docs/PROGRESS.md`、`docs/dev-log/`
- 内容: 真值源回写（volume_data 行、版本、依赖、变更记录）
- 测试: 人工核对 + grep 残留

---

**Review 签字**: 实施者自查（单视角，RULE-4） 日期: 2026-12-01
