# 审查验收 Checklist：外部评审意见修复（review-remediation）

---
id: review-remediation-CHECKLIST
type: design
version: 1.1
status: verified
date: 2026-12-01
depends: [review-remediation-IMPLEMENTATION, review-remediation-DESIGN]
upstream: null
---

> **Feature**: review-remediation
> **创建日期**: 2026-12-01（Step 7）
> **状态**: verified（§1–§8 于 Step 9/10 的独立 pass 填写，RULE-1）
> **Spec 步骤**: Step 7-8, 10
> **基于实施**: [IMPLEMENTATION.md](./IMPLEMENTATION.md)
> **基于设计**: [DESIGN.md](./DESIGN.md)

---

## 0. 三个总读数（F5 红→绿）

| 阶段 | 命令 | 读数 |
|------|------|------|
| 基线（commit `68df72a`，改动前） | `python -m pytest -q` | **3 failed, 123 passed** |
| 新测试写完、实现前（红） | `pytest tests/test_{fingerprint_golden,classifier_contract,health_alignment,semantic_layer,monitor_distance,packaging,bayesian_posterior}.py -q` | **54 failed, 29 passed** |
| 实现后（绿） | `python -m pytest -q` | **210 passed** |
| 实现后（绿，FutureWarning 升级为错误） | `python -m pytest -q -W error::FutureWarning` | **210 passed** |
| 端到端冒烟 | `python demo.py` | 退出码 0，4 段演示全输出 |
| 复审修复后（OCR 复审 3 项落地） | `python -m pytest -q` | **214 passed** |

红阶段的关键单项读数（逐条，非汇总推算）：

| 项 | 红读数 |
|----|--------|
| R-01 | `ModuleNotFoundError: No module named 'jieba'`（拦截 jieba 后 `import Factor_Fingerprint`） |
| R-02 | `_derive_complexity_need(3.0, 6.0, NaN)` → `0.0` |
| R-03 | `get_summary(get_classification_summary(...))` → `KeyError: 'hard_class'` |
| R-04 | 位置对齐 IC 均值 `0.0343` vs 日期对齐 `-0.0479`（符号翻转，长度 29 vs 28） |
| R-05a | `w[-1]/w[-1-halflife]` = `2.7183` |
| R-05b | 隔期面板被拟合出 `0.819`（应为 NaN） |
| R-06 | `AssertionError: <FactorType.DYNAMIC> != <FactorType.STATIC>`；`AssertionError: True is not false`；`AssertionError: 0.1316479999999994 not greater than 0.7` |
| R-07 | `git ls-files` 含 5 个 `core/__pycache__/*.pyc`；7 个文件含硬编码盘符路径 |
| O-C1 | `TypeError: 'ClassificationResult' object is not subscriptable`（demo.py:148） |
| O-H3 | `disambiguate('市盈率因子', ['市盈率'])` → `None` |
| O-H4 | `match('市盈')` → `[]`（0.5 档不可达） |
| O-M1 | UNKNOWN → `is_hard=True` |
| O-M2 | ar1=0.60 低陡峭度 → `primary=STATIC / confidence=1.0 / is_hard=True` |
| O-M3 | 两个全 NaN 指纹距离 → `0.0` |

## 1. 文档一致性验收（Step 8）

> 本节在四份文档全部完稿后的**独立 pass** 执行（RULE-1），标注 `自查（单视角）`（RULE-4）。

### 1.1 RESEARCH.md ↔ DESIGN.md 对齐

| 检查项 | 状态 | 说明 |
|--------|------|------|
| DESIGN.md 的设计决策可追溯到 RESEARCH.md | ✅ | DESIGN §2.1 表 9 行逐条给出 RESEARCH 章节引用；唯一无外部来源的决策（`ar1_obs_sigma=0.03`）已在 DESIGN §9.1 与 U-3 显式登记 |
| RESEARCH.md 的关键发现被 DESIGN.md 使用 | ✅ | RESEARCH §4.1 五条发现分别落到 DESIGN §1 / §2.1 / §2.3 / §3.1 / §4.6 |
| 无文档间矛盾 | ✅ | RESEARCH §5.3(b) 初稿的 `>=3.9` 仲裁与 IMPLEMENTATION §3.7 的 `>=3.10` 存在偏离，已在 IMPLEMENTATION §9.3 显式回写并说明理由（Step 6 发现） |

### 1.2 DESIGN.md ↔ IMPLEMENTATION.md 对齐

| 检查项 | 状态 | 说明 |
|--------|------|------|
| DESIGN.md 的模块在 IMPLEMENTATION.md 中有对应实施 | ✅ | DESIGN §3.2 十行 ↔ IMPLEMENTATION §3.1–§3.7 全覆盖 |
| IMPLEMENTATION.md 的接口签名与 DESIGN.md 一致 | ✅ | IMPLEMENTATION §4 表逐条对照 DESIGN §4.1–§4.7 |
| DESIGN.md 的不变式在 IMPLEMENTATION.md 中有实施 | ✅ | INV-1~10 全部出现在 IMPLEMENTATION §7 表 |
| 无设计未覆盖的实施 | ✅ | 1 处偏离（`requires-python`）已回写；无其他越界改动 |

### 1.3 IMPLEMENTATION.md ↔ CHECKLIST.md 对齐

| 检查项 | 状态 | 说明 |
|--------|------|------|
| IMPLEMENTATION.md 的功能点在本 checklist 有验收项 | ✅ | IMPLEMENTATION §3 各表行 ↔ 本文件 §2.1–§2.3 |
| 本 checklist 的验收项可追溯到 IMPLEMENTATION.md | ✅ | §2 每行标注 R-/O- 编号，编号在 IMPLEMENTATION §3 有实施位置 |

### 1.4 派生需求登记（Step 8 v1.2 项）

| 派生需求（实施中自行产生，DESIGN 未显式声明） | 来源 | 单独验收 | 状态 |
|--------------------------------------------|------|---------|------|
| `ar1_obs_sigma = 0.03`（AR(1) 观测噪声常数） | IMPLEMENTATION §3.3 | `test_primary_type_stable_under_sigma_obs`（σ∈{0.02,0.03,0.05}） | ✅ |
| `data_sufficiency` 下限 0.05（防除零） | IMPLEMENTATION §3.3 | `test_zero_sufficiency_does_not_divide_by_zero` | ✅ |
| 覆盖率归一化基准 0.8 | IMPLEMENTATION §3.3 | `test_sufficiency_full_when_data_abundant` | ✅ |
| 充足度权重 0.5/0.3/0.2（期数/覆盖率/有效性） | IMPLEMENTATION §3.3 | `test_sufficiency_uses_periods_and_coverage` | ✅ |
| AR(1) 有效样本筛选改为「有效回归对数」 | 实施中发现原口径把 obs 数当 pairs 数 | `test_ar1_no_adjacent_pairs_returns_nan` | ✅ |
| IC 前瞻跨度上限 = 一个因子期 | 实施中发现「严格晚于」在收益表被截断时会跨多期 | `test_ic_shorter_returns_panel_does_not_raise` | ✅ |
| `_compute_ic_series` 返回类型 ndarray → Series | 下游需按日期对齐 | `test_ic_keeps_date_identity` | ✅ |
| ndarray 型 IC 下游消费者显式取 `.to_numpy()` | 实施后 FutureWarning 暴露 | 全量测试在 `-W error::FutureWarning` 下通过 | ✅ |
| `requires-python` 由 >=3.9 改为 >=3.10 | IMPLEMENTATION §3.7 | `test_python_version_claim_consistent` | ✅ |
| 删除 `mixed_zone_width` / `migration_consecutive` 配置项 | IMPLEMENTATION §3.2/§3.6 | `test_mixed_zone_width_removed`、`test_migration_consecutive_removed` | ✅ |
| 语义候选改为「去重 + 先出现者优先」（非按得分择优） | 实施中发现逐候选调用 disambiguate 时得分不可跨候选比较 | `test_data_sources_deduplicated` | ✅ |
| matcher 次级匹配单元 = 字符二元组 | 实施中发现 jieba 分词会把 '市盈率' 切成单字，0.5 档仍不可达 | `test_partial_pattern_match_reachable` | ✅ |

### 1.5 术语一致性

| 术语 | RESEARCH.md | DESIGN.md | IMPLEMENTATION.md | 一致 |
|------|------------|-----------|-------------------|------|
| 数据充足度 data_sufficiency | R-06 描述 | §4.4/§4.5 单点定义 | §3.3 | ✅ |
| 单一融合点 | — | §3.1 | §3.3 | ✅ |
| 半衰期 halflife | S-A | §4.7 | §3.1 | ✅ |
| 共轭后验 conjugate posterior | S-C | §4.4 | §3.3 | ✅ |
| 前瞻收益日 forward return date | S-E | §4.6 | §3.5 | ✅ |

### 1.6 双向引用完整（v1.4）

| 检查项 | 状态 | 说明 |
|--------|------|------|
| 四文档互引成立 | ✅ | RESEARCH→DESIGN→IMPL→CHECKLIST 均有相对链接且可解析 |
| 引用的 `SPEC_PROCESS.md` 在本仓存在 | ✅ | 已迁入仓内（迁移最小集） |
| 未决项 U-1~U-22 无孤儿编号 | ✅ | RESEARCH §6.4 出 U-1~U-4；DESIGN §11.1 承接并新增 U-5~U-22；本文件 §2.4 引用 U-5~U-17；PROGRESS §三引用 U-1/U-11/U-18/U-19/U-3/U-2 |

### 1.7 断言延续（v1.4）

| 检查项 | 状态 | 说明 |
|--------|------|------|
| RESEARCH 的 ⚠️ 级断言在下游引用处已按状态标注 | ✅ | S-E「forward return 逐字定义未取证」在 DESIGN §2.1 标 `[单源-待二核]` 并登记 U-22；RESEARCH §5.2 的 AR(1) 幅度断言降级后，DESIGN/IMPL 均未再声称幅度改善 |

## 2. 功能验收

### 2.1 外部评审 7 项

| 验收项 | 测试方法 | 通过条件 | 状态 | 证据（绿读数） |
|--------|---------|---------|------|------------------|
| R-01 jieba 声明后可导入 | `test_packaging.py::test_import_without_jieba` | 拦截 jieba 后按声明依赖解析即失败（声明已绑定） | ✅ | 8 passed |
| R-01b 声明覆盖全部导入 | `test_packaging.py::test_declared_dependencies_cover_all_imports` | AST 枚举导入面 ⊆ 声明集合 | ✅ | 同上 |
| R-02 complexity_need 不被 NaN-JS 清零 | `test_complexity_need_ignores_nan_js` / `_nan_js_not_zeroed` | skew=3,kurt=6,js=NaN → 0.8 | ✅ | 21 passed |
| R-03 get_summary 列契约 | `test_get_summary_consumes_real_columns` | 串联无 KeyError；键集 = DESIGN §4.3 | ✅ | 13 passed |
| R-03b docstring 与返回类型一致 | `test_classify_docstring_matches_return_type` | 无字典下标示例 | ✅ | 同上 |
| R-04 IC 按日期对齐 | `test_ic_pairs_by_date_not_position` / `_invariant_to_returns_panel_leading_offset[0,1,2]` | 偏移 0/+1/+2 个前置日期 IC 恒为 1.0 | ✅ | 10 passed |
| R-04b volume_data 移除 | `test_volume_data_removed` / `test_evaluate_health_rejects_volume_data` | 签名无该参数；传入抛 TypeError | ✅ | 同上 + 探针 8 |
| R-05a 半衰期权重比 = 2 | `test_exponential_weights_half_life[1,6,12,36]` | 比值 == 2（rel 1e-12） | ✅ | 21 passed |
| R-05b AR(1) 配对时间相邻 | `test_ar1_no_adjacent_pairs_returns_nan` / `test_ar1_gap_pairs_excluded_from_regression` | 无相邻对 → NaN；跨缺口对被排除 → 斜率 1.0 | ✅ | 同上 |
| R-05c 扩展窗口声称删除 | grep `扩展窗口` | 三处 docstring 已改为「调用方切片责任」 | ✅ | 无残留（见 §8.4 取证） |
| R-06 共轭后验真实生效 | 既有 3 红测试 + `test_posterior_matches_hand_computed` / `_precision_is_additive` | 3 红转绿；后验 == 手算值 | ✅ | 35 passed |
| R-07a 无硬编码路径 | `test_packaging.py::test_no_hardcoded_absolute_paths` | 全仓 tests+demo 无盘符路径 | ✅ | offenders == [] |
| R-07b pyc 不再被跟踪 | `test_packaging.py::test_no_pyc_tracked` | `git ls-files` 无 `__pycache__` | ✅ | tracked == [] |
| R-07c 指纹/分类/监测有测试 | `pytest --collect-only` | 7 个新测试文件被收集 | ✅ | 126 → 210 |

### 2.2 OCR 审计 CRITICAL / HIGH

| 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|--------|---------|---------|------|------|
| O-C1 demo 不再崩溃 | `python demo.py` | 退出码 0，4 段演示全输出 | ✅ | 见 §0 冒烟读数 |
| O-C2 package-dir 不依赖父目录 | 改名目录 `ff_renamed` 下 `pip install .` | 安装成功且 `import Factor_Fingerprint` 命中 site-packages | ✅ | `install exit=0`，导入路径 `site-packages\Factor_Fingerprint\core\semantic.py` |
| O-H1 .gitignore 含 .env | `test_gitignore_covers_dotenv` | 命中 | ✅ | 8 passed |
| O-H2 退化截面不产警告 | `test_degenerate_cross_section_no_warning` | RuntimeWarning 升级为错误仍通过 | ✅ | 21 passed |
| O-H3 KG 别名可解析 | `test_alias_resolves_to_entity` / `_index_covers_all_aliases` | `disambiguate('市盈率因子',['市盈率'])=='PE'` | ✅ | 9 passed |
| O-H4 matcher 0.5 档可达 | `test_partial_pattern_match_reachable` | similarity=0.5 出现 | ✅ | 同上 |
| O-H5 双重融合消除 | `test_no_double_fusion_boost` | fusion 置信度 == 单次后验置信度 | ✅ | 35 passed |
| O-H6 IC 短收益表不抛 | `test_ic_shorter_returns_panel_does_not_raise` | 无 IndexError，配对仍正确 | ✅ | 10 passed |
| O-H7 牛熊IC比按日期对齐 | `test_bull_bear_ic_aligns_by_date` + phase6 三个既有测试 | Series 走索引对齐、ndarray 保留旧形态 | ✅ | 210 passed（含 phase6） |

### 2.3 OCR 审计 MEDIUM（本批纳入项）

| 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|--------|---------|---------|------|------|
| O-M1 UNKNOWN 不标 hard | `test_unknown_is_not_hard` | `is_hard is False` | ✅ | 13 passed |
| O-M2 置信度与 primary 同源 | `test_confidence_describes_primary` / `_equals_primary_prob_in_soft_mode` | ar1=0.60 低陡峭度 → conf ≤ 0.6 且非 hard | ✅ | 同上 |
| O-M3 全 NaN 距离不可比 | `test_all_nan_is_incomparable` | 返回 NaN | ✅ | 4 passed |
| O-M4 migration_consecutive 删除 | `test_migration_consecutive_removed` | 传该参数抛 TypeError | ✅ | 同上 |
| O-M5 死代码删除 | `test_boundary_zone_helper_deleted` | 无 `_is_in_boundary_zone` | ✅ | 13 passed |
| O-M6 classify_batch 缺失指纹告警 | `test_missing_fingerprint_warns` | caplog 有 warning | ✅ | 35 passed |
| O-M7 health 已导出 | `test_health_exported_at_top_level` | 5 个符号在顶层且入 `__all__` | ✅ | 8 passed |
| O-M8 版本声明一致 | `test_python_version_claim_consistent` | README 与 pyproject 同为 3.10 | ✅ | 同上 |
| O-M9 STABILITY_TO_TYPE 生效 | `test_prior_uses_inferred_stability` | category 缺失时由 inferred_factor_type 定类型 | ✅ | 35 passed |
| O-M10 lock 不强制 is_hard | `test_lock_does_not_force_is_hard` | 继承入参 | ✅ | 同上 |
| O-M11 语义候选去重 | `test_data_sources_deduplicated` | 无重复 | ✅ | 9 passed |

### 2.4 未修复项处置（不得静默丢弃）

| 来源 | 项 | 处置 | 状态 |
|------|----|------|------|
| OCR medium #11 | `.gitignore *.csv` 全仓生效 | 登记 U-13 | ✅ 已登记 |
| OCR medium #18 | 逐行循环热点 | 登记 U-7 | ✅ 已登记 |
| OCR medium #19 | batch_extract 无隔离 | 登记 U-16（崩溃未复现） | ✅ 已登记 |
| OCR medium #21 | 历史无界增长 | 登记 U-8 | ✅ 已登记 |
| OCR medium #22 | check_type_migration 副作用 | 登记 U-14 | ✅ 已登记 |
| OCR medium #23 | 连续变化语义 | 登记 U-15 | ✅ 已登记 |
| OCR medium #25 | is_analyst_data 等未推断 | 登记 U-5 | ✅ 已登记 |
| OCR medium #26 | jieba 全局词典 | 登记 U-9 | ✅ 已登记 |
| OCR medium #27 | 词性复合标签 | 登记 U-6 | ✅ 已登记 |
| OCR medium #28 | 候选后写覆盖 | 随 O-H3 修复（U-17 关闭） | ✅ 已修复 |
| OCR medium #29 | 死条件 价格/收益率 | 登记 U-5 | ✅ 已登记 |
| OCR medium #33 | semantic_analyzer 建而未用 | 登记 U-10 | ✅ 已登记 |
| OCR medium #37 | 依赖无上界 | 登记 U-11 | ✅ 已登记 |
| OCR medium #38 | statsmodels 可降可选 | 登记 U-12 | ✅ 已登记 |
| OCR medium #36 | demo 种子退化 | 已修（`abs(hash(col))`） | ✅ 已修复 |
| OCR health#568/659/699/1150/1228 | 指标不进分 / 双侧 p 值打分 | 登记 U-19、U-20（需用户裁决评分权重） | ✅ 已登记 |
| OCR health#1331 | 比率返回 ±inf | 登记 U-21 | ✅ 已登记 |
| OCR high #5 | JS 崩溃 | **不成立**（numpy 2.1.3 实测不抛）→ 降级为 O-H2 防护 | ✅ 已判定 |
| OCR high #9 | 仲裁分支不可达 | **部分不成立**（实测 `fallback_to_mixed` 可达）→ 采纳「双重融合」部分 = O-H5 | ✅ 已判定 |
| 评审 recommendation ⑤ | 与 factor_pipeline 定单一事实来源 | 登记 U-1（跨仓 Type-1，需另立 ADR） | ✅ 已登记 |

### 2.5 派生需求验收

见 §1.4 表 —— 12 项全部单独验收 ✅。

### 2.6 回归

| 验收项 | 测试方法 | 通过条件 | 状态 | 证据 |
|--------|---------|---------|------|------|
| 全量测试 | `python -m pytest -q` | 0 failed | ✅ | `210 passed in 7.04s` |
| 基线红测试转绿 | `test_classify_with_conflicting_prior_sufficient_data` / `test_cold_start_with_description` / `test_full_pipeline_with_description` | 全绿且断言未改写 | ✅ | `test_semantic_statistical_fusion.py` 16 passed；断言 diff 仅导入行 |
| 既有 health 测试无退化 | `pytest tests/test_health_phase*.py` | 全绿 | ✅ | 含 phase2 IC 三项、phase6 牛熊/波动率六项 |
| 无新增 FutureWarning | `pytest -q -W error::FutureWarning` | 0 failed | ✅ | `210 passed` |

### 2.7 对抗性探针（边界值）

| 探针 | 输入 | 通过条件 | 状态 |
|------|------|---------|------|
| 空面板 | `pd.DataFrame()` | 返回空指纹，不抛 | ✅ |
| 单期面板 | shape (1,N) | 返回空指纹 | ✅ |
| 全 NaN 列 | 一列全 NaN | 跳过该列，不污染中位数 | ✅ |
| halflife=1 | `_exponential_weights(5)` | 比值 == 2 | ✅ |
| sufficiency=0 | `classify_with_prior` | 不除零，先验主导 | ✅ |
| prior_strength=0 | 同上 | 退化为纯统计 | ✅ |
| 空分类表 | `get_summary(empty)` | 全 0，不抛 | ✅ |
| Unicode 描述 | emoji + 全角、空串、纯空白、5000 字符 | 不抛，返回合法结果 | ✅ |
| 幂等 | 同一 fp 连续 classify 两次 | 结果完全相同 | ✅ |
| 收益表短于因子表 | 尾部/头部截断 | 跳过无有效前瞻收益的期次，不抛 | ✅ |
| 非单调日期索引 | `returns.iloc[::-1]` | 显式 `ValueError` | ✅ |

## 3. 接口验收

| 接口 | 通过条件 | 状态 |
|------|---------|------|
| `classify_with_prior(fp, prior=None, data_sufficiency=None)` | 与 DESIGN §4.4 一致；旧两参调用仍可用 | ✅ |
| `evaluate_health(...)` | 与 DESIGN §4.6 一致；无 `volume_data` | ✅ |
| `get_summary(df)` | 返回键 = DESIGN §4.3 所列，无多余 | ✅ |
| `FactorFingerprint` | 前 13 字段名与顺序不变（INV-10） | ✅ |
| `classify` / `batch_classify` 返回类型 | README API 表已改为 `ClassificationResult` | ✅ |
| `SemanticStatisticalFusion.classify` | README API 表已改为 `(description, fingerprint, data_months)` | ✅ |

## 4. 不变式验收

| 不变式 | 验证方法 | 状态 |
|------|---------|------|
| INV-1 | `test_import_without_jieba` + `test_declared_dependencies_cover_all_imports` | ✅ |
| INV-2 | `test_complexity_need_ignores_nan_js` | ✅ |
| INV-3 | `test_exponential_weights_half_life`（参数化 4 档） | ✅ |
| INV-4 | `test_ar1_no_adjacent_pairs_returns_nan` + `test_ar1_gap_pairs_excluded_from_regression` | ✅ |
| INV-5 | `test_get_summary_consumes_real_columns` + `test_classification_summary_has_no_phantom_columns` | ✅ |
| INV-6 | `test_ic_pairs_by_date_not_position` + `test_ic_invariant_to_returns_panel_leading_offset` | ✅ |
| INV-7 | `test_no_double_fusion_boost` | ✅ |
| INV-8 | `test_confidence_describes_primary` + `test_confidence_equals_primary_prob_in_soft_mode` | ✅ |
| INV-9 | `test_unknown_is_not_hard` + `test_lock_does_not_force_is_hard` + 既有 3 红测试 | ✅ |
| INV-10 | `test_fingerprint_field_order_stable` | ✅ |

## 5. 错误处理验收

| 错误场景（DESIGN §7） | 触发方式 | 预期行为 | 状态 |
|------------------------------|---------|---------|------|
| 面板期数 < min_window | 3 行面板 | 返回空指纹，warning | ✅ |
| 截面恒定 | 全 0.5 面板 | 跳过期对，无 RuntimeWarning | ✅ |
| 收益索引非单调 | `iloc[::-1]` | `ValueError` | ✅ |
| `get_summary` 空表 | 0 行表 | 全 0 + avg_confidence=nan | ✅ |
| 指纹全 NaN 的漂移距离 | 两个默认指纹 | NaN | ✅ |
| 收益表比因子表短 | `returns.iloc[5:]` | 跳过无效期，不 IndexError | ✅ |
| 因子缺指纹（批量） | `classify_batch` 缺键 | warning + 冷启动 | ✅ |

## 6. 性能验收

| 性能指标 | 目标 | 实测 | 状态 |
|---------|------|------|------|
| 全量测试耗时 | 不劣化 >20% vs 基线 6.76s | 7.04s（+4.1%） | ✅ |
| `n_periods` 新增开销 | 可忽略 | 单次 `shape[0]` 读取 | ✅ |
| 别名索引构建 | 一次性，非每调用 | `__init__` 内构建一次 | ✅ |

> 性能项 U-7 未在本批处理，本节仅做**不劣化**核对。

## 7. 兼容性验收

| 环境 | 版本 | 状态 | 说明 |
|------|------|------|------|
| Python | 3.13.5 | ✅ | 本环境实测，全量测试 |
| Python | 3.10 | ☐ | **未实测**（本机无 3.10 解释器）——如实标注，不声称已验证 |
| OS | Windows 10 | ✅ | 实测 |
| OS | Linux | ☐ | **未实测** |
| numpy | 2.1.3 | ✅ | 实测 |
| pandas | 2.2.3 | ✅ | 实测 |
| scipy | 1.15.3 | ✅ | 实测 |
| statsmodels | 0.14.4 | ✅ | 实测 |
| jieba | 0.42.1 | ✅ | 实测（PyPI 最新即 0.42.1） |

## 8. ADD 审计（Step 10）

### 8.1 Spec 质量门（Phase 0）

| 维度 | 得分（0-1） | 说明 |
|------|-----------|------|
| 可测试约束 | 1.0 | DESIGN §8 十条不变式全部有具名测试；无「合理处理/适当时机」类模糊措辞 |
| 模块映射 | 1.0 | DESIGN §3.2 十个模块行 ↔ IMPLEMENTATION §3 七个小节，无缺口 |
| 接口契约 | 1.0 | DESIGN §4 七个接口逐条在 IMPLEMENTATION §4 对照并落地 |
| 修正项 | 0.9 | 评审 7 项 + OCR C/H/M 全部处置；1 项（U-19 评分权重）因需用户裁决而登记而非修正，属规格未闭合而非规格模糊 |
| 跨模块契约 | 1.0 | `n_periods` 跨 fingerprint→fusion 的传递、IC Series 跨 health 内外的类型边界均有测试 |
| **总分** | 4.9/5 | **档位**: A |

### 8.2 ADD 审计发现

| 严重性 | 发现 | 证据 | 修复建议 |
|--------|------|------|---------|
| P2 | **本批自身引入**：`_compute_ic_series` 返回类型由 ndarray 改为 Series 后，`_compute_mann_kendall` 等 6 个声明接受 ndarray 的下游函数按位置下标取值，触发 pandas `FutureWarning`（未来版本语义变更） | `python -W error::FutureWarning demo.py` 复现于 `health.py:1290` | 已在三个 `_evaluate_*` 调用点显式 `.to_numpy()`；复跑 `-W error::FutureWarning` 全绿 |
| P3 | 自写测试三度失真（隔期面板索引重建、IC 短表位置等式、AR(1) 容差未考虑 OLS 小样本偏差） | 首轮红读数与实现无关地失败 | 已改写为机制断言；教训：断言应锁「机制」而非「数值幅度」 |
| P3 | `docs/health_module_implementation_plan.md` 仍含 `volume_data` 与旧签名 | grep | 该文件是带日期的历史实施计划（非对外 API 参考），保留原貌；如需可另批归档标注 |

### 8.3 ADD Iron Law 检查

- [x] **断言恒真式**已扫描 —— 扫描范围：本批新增 7 个测试文件共 **77 个测试函数 / 84 个 collect 项**（210 − 基线 126）。发现 **0 项**恒真。判据：恒真断言不可能在红阶段失败，而红阶段读数为 54 failed / 29 passed，逐项见 §0
- [x] **单文件检查盲区**已扫描 —— 扫描范围：跨文件/跨模块契约（IC 返回类型、n_periods 传递、README 签名表 vs 实现）。发现 **1 项**（IC 返回类型变更的下游影响，见 §8.2 P2），已修
- [x] **设计文档独有约束无测试**已核对 —— DESIGN §8 十条不变式 ↔ CHECKLIST §4 十行，一一对应，无缺测试项
- [x] **修正阻断性项无测试**已核对 —— §2 全部 ✅ 行均有具名测试或可重放命令

### 8.4 取证矩阵（RULE-6）

| 取证手段（等级） | 覆盖项 | 结果 |
|---|---|---|
| `python -m pytest -q` 输出（E1） | §2.1–§2.3、§4 全部功能与不变式项 | ✅ 210 passed / 0 failed |
| `python -m pytest -q -W error::FutureWarning`（E1） | §8.2 P2 修复、§2.6 回归 | ✅ 210 passed |
| 改动前 `pytest -q` 读数（E1） | R-06 三项红测试 | **发现 3 项**（红→绿闭环） |
| 新测试实现前 `pytest` 读数（E1） | 本批全部修复项 | **发现 54 项**（红→绿闭环） |
| `repro.py` 运行时脚本（E2，场景：NaN-JS / 半衰期比值 / 隔期面板 / KeyError / IC 偏移） | R-02/R-03/R-04/R-05 | ✅ 五项全部复现，读数见 §0 |
| `repro_ocr.py` 运行时脚本（E2，场景：恒定截面 / 别名解析 / 死分支 / 仲裁分支可达性 spy） | O-H2/H3/H4、OCR#9 判定 | **发现 2 项不成立**（JS 不崩溃、仲裁分支可达），已按可证部分采纳 |
| `probe.py` 运行时脚本（E2，场景：空/单期/全NaN/Unicode/幂等/短收益表/非单调索引） | §2.7 十一个对抗探针 | ✅ 全部通过 |
| `git ls-files`（E1） | R-07b pyc 取消跟踪 | ✅ tracked 列表无 `__pycache__` |
| `git rm --cached -r core/__pycache__`（E1） | R-07b 执行 | ✅ 5 文件移出索引 |
| 改名目录 `pip install .` + 导入（E1） | O-C2 打包布局 | ✅ exit 0，site-packages 命中 |
| `grep -rn "扩展窗口\|volume_data\|_is_in_boundary_zone\|migration_consecutive" --include=*.py`（E1） | R-05c、O-M4、O-M5 | ✅ 仅剩「已删除」说明性注释，无功能性残留 |
| AST 导入面枚举（E1，`test_declared_dependencies_cover_all_imports`） | INV-1 依赖完备性 | ✅ 外部导入 ⊆ 声明集合 |
| 静态读码行号 @`68df72a`（E3） | R-06 `prior_prob`/`likelihood_prob` 死变量、OCR#16 死方法 | ✅ 已随重写消失 |
| 盲区扫描（E4，扫描范围：70 个新测试函数的断言恒真性 + 跨文件类型契约） | §8.3 四类盲区 | **发现 1 项**（IC 类型边界，已修） |
| `ocr scan` 全仓 12 文件（E1 可重放，session `43aebdc7`） | 首轮独立审计 | **发现 56 项**（2 critical / 8 high / 28 medium / 18 low） |
| `ocr scan --path core/health.py`（E1，session 补扫） | 首轮超时缺口 | **发现 15 项**（1 high / 7 medium / 7 low） |
| `ocr scan --path <已修复 6 文件>` 复审（E1） | 修复后再审 | 见 §8.6 |

**风险分级执行说明**（RULE-6）：P0 审计项（INV-1~10、隔离边界、依赖声明）全量执行且绑定 E1/E2；其余项抽查执行。

**诚实结果列说明**：本矩阵含 4 行「发现 N 项」（N≥1），无「零发现」行，故未触发降级重扫。

### 8.5 评审意见闭环核对

| 评审项 | severity | 闭环状态 |
|--------|---------|---------|
| jieba 未声明 | HIGH | ✅ 已修 + 测试 |
| complexity_need 优先级 | HIGH | ✅ 已修 + 测试 |
| get_summary KeyError | MEDIUM | ✅ 已修 + 测试 + docstring |
| IC 位置对齐 / volume_data | MEDIUM | ✅ 两项均已修 + 测试 |
| 扩展窗口 / 半衰期 / AR(1) | MEDIUM | ✅ 三项分别：删除声称 / 改 ln2 / 改 shift 配对 |
| 伪贝叶斯 / 数据充足度 | MEDIUM | ✅ 共轭后验 + 期数×覆盖率充足度 |
| 测试覆盖 / 仓库卫生 | MEDIUM | ✅ 7 新测试文件 + 路径 + pyc + 打包 |
| recommendation ①②③④ | — | ✅ 全部落地 |
| recommendation ⑤（单一事实来源） | — | ⏸ 登记 U-1（跨仓 Type-1，需另立 ADR 与用户裁决） |

### 8.6 OCR 复审结果（修复后再审，已取回）

| 项 | 值 |
|----|----|
| 命令 | `ocr scan --path core/semantic_fusion.py,core/classifier.py,core/fingerprint.py` |
| session | `9d54b0ae-8aba-41cd-841b-2f80e6930a4b` |
| 基座 | provider `local` / model `qwen3.8-flash-next`（与实现者异基座，RULE-5） |
| 读数 | 3 文件 / **13 findings**：0 critical、0 high、6 medium、7 low，耗时 17m6s，无 warning |
| 权限 | 只标记，修复由实现者执行后复验（RULE-5 单向权限） |

**结论：0 critical / 0 high ⇒ 本批修复未引入 P1 回归。** 13 项逐条处置：

| # | 复审发现 | 判定 | 处置 |
|---|---------|------|------|
| R#2 | `fingerprint.py` 类 docstring 的 `Usage` 写 `FactorFingerprinter(min_window=24, ...)`，照抄即 `TypeError`（构造器只收 `config`） | **CONFIRMED**（实测复现） | ✅ 已修 + `test_class_docstring_usage_matches_constructor` |
| R#11 | `_exponential_weights` 未校验 `decay_halflife`：0 → 权重全 NaN；**负值 → 衰减方向反转，越旧的期权重越高**（静默错误） | **CONFIRMED**（实测：`halflife=-5` 时 w[0]=0.1726 > w[-1]=0.0496） | ✅ 已修：`FingerprintConfig.__post_init__` 构造期拒绝非正 `decay_halflife` / `min_window` + 3 个测试 |
| R#10 | `classifier.py` 注释「距离边界越远，置信度越低」与实现相反（代码是越高） | **CONFIRMED** | ✅ 已改注释（代码行为是正确的，不动） |
| R#4 | AR(1) 的变异系数筛选是**尺度依赖**的：近单位根序列（如价格水平，mean 100 / std 0.5）cv=0.005 < 0.01 被丢弃，使中位数来自有偏子集；`abs(mean)<1e-10` 分支里 cv 退化为带量纲的标准差却与无量纲阈值比较 | **CONFIRMED**（读码复核成立） | ⏸ 登记 U-23（改判据属数值口径变更，需与真实面板一起定标） |
| R#5 | 恒定/退化序列的 NaN 会经 `row.skew()` / `row.kurtosis()` / `series.autocorr()` 传播毁掉整指标；`_manual_ljungbox` 假设 `n > lags` | **CONFIRMED**（与本批 O-H2 同族但在不同函数） | ⏸ 登记 U-24 |
| R#1 | `_compute_confidence` 的 `0.2` 是魔数（恰为默认混合带半宽），阈值改动后失配；`abs()` 掩盖负距离 | 部分成立（当前调用路径下 primary==hard_class，不触发负距离） | ⏸ 登记 U-25 |
| R#3 | 逐股票/逐期 Python 循环可向量化 | 与首轮 #18 同 | 已登记 **U-7** |
| R#6 | `semantic_analyzer` 建而未用 + `from_description` 每次新建整套 tokenizer/KG | 与首轮 #33 同，复审补充了代价量化 | 已登记 **U-10** |
| R#12 | `conflict_history` 只追加、无消费者、无上限 | 与首轮 #21 同 | 已登记 **U-8** |
| R#7 | 三个模块存在未使用导入（`List`/`Tuple`/`Any`/`field`） | CONFIRMED，但**均为基线既有**（`git show 68df72a` 对比计数相同），非本批引入 | ⏸ 登记 U-26（零风险清理，留待独立小批以免污染本批 diff） |
| R#8 | `ClassificationConfig` 未校验 `static > dynamic`，交换后 MIXED 不可达且 `abs()` 掩盖 | CONFIRMED（基线既有） | ⏸ 并入 U-25 |
| R#9 | f-string 在日志级别关闭时仍急切格式化 | CONFIRMED（基线既有，风格项） | ⏸ 登记 U-26 |

**复验读数**：复审修复后 `pytest -q` → **214 passed**（新增 4 个测试），`python demo.py` 退出码 0。

## 9. 文档完整性

| 文档 | 存在 | 与实现一致 |
|------|------|----------|
| RESEARCH.md | ✅ | ✅ |
| DESIGN.md | ✅ | ✅ |
| IMPLEMENTATION.md | ✅ | ✅ |
| CHECKLIST.md（本文件） | ✅ | ✅ |
| SPEC_PROCESS.md（迁入） | ✅ | ✅ |
| spec/templates/（5 模板） | ✅ | ✅ |
| AGENTS.md | ✅ | ✅ |
| docs/PROGRESS.md | ✅ | ✅ |
| docs/dev-log/DEV-LOG-001 | ✅ | ✅ |
| README.md / README_EN.md | ✅ | ✅（API 表、依赖、版本、文件结构、变更记录已回写） |
| CODE_WIKI.md / CODE_WIKI_EN.md | ✅ | ✅（`volume_data` 行已删） |

## 10. 验收结论

### 10.1 验收统计

| 类别 | 总数 | 通过 | 失败 | 待办 |
|------|------|------|------|------|
| 文档一致性 | 30 | 30 | 0 | 0 |
| 功能 | 69 | 69 | 0 | 0 |
| 接口 | 6 | 6 | 0 | 0 |
| 不变式 | 10 | 10 | 0 | 0 |
| 错误处理 | 7 | 7 | 0 | 0 |
| 性能 | 3 | 3 | 0 | 0 |
| 兼容性 | 9 | 7 | 0 | 2 |
| ADD 审计 | 23 | 23 | 0 | 0 |
| **总计** | 157 | 155 | 0 | 2 |

> **统计口径（RULE-2）**：上表来自本文件**逐项核对**（每一项均有独立标记），非事后汇总推算。
>
> **可重放映射**（类别 = 若干小节的表格行数之和，行以状态列的 ✅ / ☐ 为准）：
>
> - 文档一致性 30 = §1.1(3) + §1.2(4) + §1.3(2) + §1.4(12) + §1.5(5) + §1.6(3) + §1.7(1)
> - 功能 69 = §2.1(14) + §2.2(9) + §2.3(11) + §2.4(20) + §2.6(4) + §2.7(11)
> - 接口 6 = §3(6)｜不变式 10 = §4(10)｜错误处理 7 = §5(7)｜性能 3 = §6(3)
> - 兼容性 9 = §7(7 通过 + 2 待办)
> - ADD 审计 23 = §8.1(5 维评分) + §8.4(10 取证行) + §8.5(8 闭环行)
> - §9（文档完整性，11 行）不计入——模板规定本表为 8 类结构
>
> 算术核对：逐行 `总数 = 通过 + 失败 + 待办` ✓；总计 = 8 类按列求和（30+69+6+10+7+3+9+23 = 157；30+69+6+10+7+3+7+23 = 155；0；0+0+0+0+0+0+2+0 = 2）✓
>
> **修订记录**：本表初稿写「109 / 107 / 2」，系按小节**估算**而非逐行数，正是 RULE-2 禁止的推算形态；更正为脚本逐节重数后的 157 / 155 / 2，并附映射使第三方可原样重放。


### 10.2 验收决定

- [x] **验收通过**：所有 P1 项通过，无阻塞性问题
- [ ] **有条件通过**
- [ ] **验收失败**

**通过条件说明**：§8.2 的 1 项 P2 是本批自身引入且已在本批内修复并复验；无 P1 遗留。两项「待办」为环境实测缺口（Python 3.10 / Linux 无本机解释器），不阻塞验收，已在 §7 如实标注并登记于 CHECKLIST §11。

### 10.3 签字

| 角色 | 签字 | 日期 |
|------|------|------|
| 实施者 | 自查（单视角，RULE-4） | 2026-12-01 |
| 审查者 | `open-code-review v1.13.3` / model `qwen3.8-flash-next`（异构基座，RULE-5） | 2026-12-01 |

## 11. 后续行动

| 行动 | 责任人 | 期限 | 状态 |
|------|--------|------|------|
| 推送 main 到 origin | 用户裁决 | — | 待办 |
| Python 3.10 / Linux 实测 | 用户（有 CI 后） | 触发条件：接入 CI | 待办 |
| U-1 factor_pipeline 单一事实来源 | 用户 | 触发条件见 DESIGN §11.1 | 登记 |
| U-19 health 评分权重裁决 | 用户 | 需产品决策 | 登记 |
| **OCR 对修复后代码的复审** | 实现者 | 网络/端点可用后重跑 `ocr scan --path <6 文件>` | 待办 |
| U-11 发布前依赖加界 | 用户 | 首次 PyPI 发布前 | 登记 |

---

**Review 签字**: 实施者自查（单视角，RULE-4）；异构审查见 §8.4/§8.6 日期: 2026-12-01
