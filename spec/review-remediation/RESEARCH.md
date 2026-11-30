# 调研文档：外部评审意见修复（review-remediation）

---
id: review-remediation-RESEARCH
type: design
version: 1.0
status: verified
date: 2026-12-01
depends: [SPEC-PROCESS]
upstream: null
---

> **Feature**: review-remediation（外部评审 7 项意见 + OCR 独立审计的修复批）
> **创建日期**: 2026-12-01
> **状态**: verified（Step 2 Review 已执行，见 §5）
> **Spec 步骤**: Step 1-2
> **批次档位**: **T1 完整管线**（判档依据见 §0.2）

---

## 0. 批次定位

### 0.1 输入

| 输入 | 来源 | 读取日 / 版本 |
|------|------|--------------|
| 外部评审报告 `Factor_Fingerprint` 条目 | `F:/claude 评审归档/review-report.html`（内嵌 JSON `#data`，19 仓） | 读取日 2026-12-01；报告文件 mtime 2026-10-21，无版本号 → 记「无版本」 |
| 流程规范 | [SPEC_PROCESS.md](../SPEC_PROCESS.md) | v1.7.2（2026-10-21） |
| 被审代码 | 本仓 commit `68df72a`（工作区干净） | v1.0.0 |

### 0.2 判档（SPEC_PROCESS §批次档位与裁剪理由）

改动路径命中 `core/`（运行时）、`pyproject.toml`（契约）、`tests/`（测试）、公开接口签名（`evaluate_health` 参数、`get_summary` 行为）→ **Layer-1 → T1**。不适用 T3 轻批。

## 1. 调研目标

**核心问题**：

1. 外部评审提出的 7 项问题（2 HIGH / 5 MEDIUM）在本仓 commit `68df72a` 上是否**真实成立**？各自的失效形态与影响面是什么？
2. 每项修复所依据的**技术口径**（半衰期衰减约定、条件表达式优先级、共轭贝叶斯更新、AR(1) 缺失值处理、Rank IC 前瞻对齐）在权威来源中如何定义？
3. 本仓基线的**真实健康度**如何（测试是否全绿、依赖是否可安装）？

## 2. 调研方法

### 2.1 使用的工具

| 工具（能力类别） | 用途 | 查询 / 命令 | 结果 |
|------|------|------|------|
| `Grep` / `Read`（本仓检索） | 逐条核对评审断言 | 见 §3 各条 | ✅ 命中 |
| `Bash` + `python`（运行时取证） | 复现失效形态 | `F:/Claude-Scratch/ff_review/repro.py` | ✅ 全部复现 |
| `pytest`（测试执行） | 基线健康度 | `python -m pytest -q` | ✅ 3 failed / 123 passed |
| `mcp_english-search.search_web`（通用检索） | 半衰期 / 优先级检索 | 2 次查询 | ❌ **status 522** |
| `WebFetch`（抓取） | pandas / python 文档 | 2 次 | ❌ **domain 无法验证（网络策略）** |
| `mcp_donsetch.web_fetch` tier 1（备用抓取） | 权威文档读取 | 6 个 URL | ✅ 4 成功 / 2 失败 |
| `mcp_donsetch.web_search`（备用检索） | AR(1) 缺失值 | 1 次 | ❌ 全引擎失败（bing 302 / brave 429 / ddg·yahoo·mojeek·google timeout） |
| `curl`（末端通道） | 站点可达性探测 + arXiv API | 12 个 URL | ✅ 用于可达性判定与 arXiv 检索 |

**F3 降级链（逐条，三段式）**：

1. `mcp_english-search.search_web` → 失败（522）→ `WebFetch` → 失败（域名安全校验不可达）→ **`mcp_donsetch.web_fetch tier=1`** → 读到 pandas 3.1.2 / Python 3 语言参考 / statsmodels 0.15.0 / Murphy PDF 事实。
2. `en.wikipedia.org`（Conjugate prior / Half-life）→ 失败（curl 直连 443 超时，egress 阻断）→ **`statproofbook.github.io` + `chem.libretexts.org`** → 读到共轭公式与 t½=ln2/k。
3. `raw.githubusercontent.com`（pandas 源码二次佐证）→ 失败（connection reset）→ **改用 pandas 官方文档页**（已含 α 公式，无需源码）。
4. `mcp_donsetch.web_search` → 失败（全引擎）→ **arXiv API `export.arxiv.org`** → 读到 Rank IC 用法来源。

### 2.2 调研范围

- **时间范围**：来源不限年份，但须为**当前有效版本**（pandas 3.1.2 / statsmodels 0.15.0 / Python 3 语言参考）
- **领域**：时间序列统计、贝叶斯共轭更新、Python 语言语义、量化因子 IC
- **排除**：中文内容站（按个人规范黑名单）、无版本无日期的二手博客

## 3. 调研发现

### 3.1 基线健康度（E1 可重放）

```
$ python -m pytest -q          # commit 68df72a，工作区干净
3 failed, 123 passed, 3 warnings in 6.76s
```

3 项失败全部集中在 `tests/test_semantic_statistical_fusion.py`：

| 失败测试 | 断言 | 实测 |
|---------|------|------|
| `test_classify_with_conflicting_prior_sufficient_data` | `primary_type == STATIC` | `DYNAMIC` |
| `test_cold_start_with_description` | `is_hard is False` | `True` |
| `test_full_pipeline_with_description` | `confidence > 0.7` | `0.1316` |

**结论 3.1**：本仓在 HEAD 上**测试非全绿**。commit message 声称「110 tests」，实测收集 126 项。这 3 项红测试不是噪声，而是**未实现的设计意图**（与评审意见 #6 同源：贝叶斯融合层没有真正的后验更新）。[置信度: ★★★★★]

### 3.2 评审意见逐条取证（E2 运行时 + E3 静态读码 @68df72a）

| # | 评审断言 | 取证手段 | 读数 | 判定 |
|---|---------|---------|------|------|
| R-01 HIGH | jieba 未声明依赖，装声明依赖后导入即失败 | 运行时：`builtins.__import__` 拦截 `jieba` 后 `import Factor_Fingerprint` | `ModuleNotFoundError: No module named 'jieba'` | **CONFIRMED** |
| R-02 HIGH | `complexity_need` 受条件表达式优先级影响整体清零 | 运行时：`_derive_complexity_need(skew=3.0, kurt=6.0, js=NaN)` | `0.0`（按 docstring 意图应 ≈0.8） | **CONFIRMED** |
| R-03 MED | `get_summary` 引用不存在的列，必定 KeyError | 运行时：`get_classification_summary` → `get_summary` 串联 | `KeyError: 'hard_class'`；实际列 = `['factor_name','primary_type','primary_prob','secondary_type','secondary_prob','confidence','is_hard']` | **CONFIRMED** |
| R-04 MED | IC 按位置对齐；`volume_data` 未使用 | 运行时：收益表多一个起始日时，位置对齐 IC 均值 `0.0343` vs 日期对齐 `-0.0479`（符号翻转，且长度 29 vs 28）；`Grep volume_data` 全仓仅出现在签名/文档/透传 | 无一处参与计算 | **CONFIRMED** |
| R-05 MED | 权重半衰期语义 / AR(1) 跨期 / 扩展窗口声称 | 运行时：`_exponential_weights(25)` 在 k=halflife 处权重比 = `2.7183`（=e，非 2）；隔期缺失面板使「lag-1」实为 lag-2；静态读码 `fingerprint.py:6,91` 声称扩展窗口，`extract_fingerprint` 一次性用全样本 | 三项均成立 | **CONFIRMED** |
| R-06 MED | 「贝叶斯」分类器无后验更新；数据充足度名实不符 | 静态读码 `semantic_fusion.py:225-226` 计算 `prior_prob`/`likelihood_prob` 后**无任何引用**；`_estimate_data_weight`（252-269）= AR(1) 到阈值距离，期数与覆盖率均未参与 | 成立；且与 §3.1 三项红测试同源 | **CONFIRMED** |
| R-07 MED | 测试覆盖偏斜 + 仓库卫生 | `Grep sys.path` → 6 个 health 测试 + `demo.py` 硬编码 `'f:/Coding'`；`git ls-files` → 5 个 `core/__pycache__/*.pyc` 被跟踪（`.gitignore` 已含 `__pycache__/`）；`pyproject.toml` `where=['..']` | 成立 | **CONFIRMED** |

**补充发现（评审未列，本批一并登记）**：

- **S-01**：`core/health.py`（1611 行，五维健康度）**未出现在顶层 `__init__.py` 的导出与 `__all__`** 中 → 公共 API 无法访问 `FactorHealthMonitor`，只能靠 `Factor_Fingerprint.core.health` 深路径导入（现有测试正是这么做的）。评审在 `architecture` 字段描述了该现象，但未列为 issue。
- **S-02**：`README.md:4,435-436` 声明 Python 3.10+ 且依赖含 jieba；`pyproject.toml:9` 声明 `>=3.9` 且无 jieba → **两处真值源互相矛盾**，README 的依赖列表还漏了 statsmodels。
- **S-03**：`AdaptiveFactorClassifier._is_in_boundary_zone`（`classifier.py:193`）定义后全仓零调用（死代码），而 `get_summary` 恰好引用了它本应产出的 `is_boundary` 列 → 二者是同一处未完成设计的两半。

### 3.3 技术口径来源（外部，F1 日期 / F2 版本齐备）

#### S-A 指数衰减的半衰期约定

- **来源**: pandas.DataFrame.ewm 官方文档
- **URL**: https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.ewm.html
- **版本 / 日期**: pandas **3.1.2** 文档；读取日 2026-12-01（server-modified 2026-11-30）
- **验证状态**: ✅ 已读取原文
- **关键结论**: 原文给出 `halflife` 的定义式 **α = 1 − exp(−ln(2)/halflife)**，并注明「an observation decays to half its value」经过一个 halflife。即**半衰期的行业口径是权重比 2，不是 e**。
- **相关性**: 直接判定 R-05 的 `_exponential_weights` 用 `exp(-k/halflife)` 属实现错误（比值 2.7183 实测吻合 1/e 而非 1/2）。
- **第二独立来源**: LibreTexts《Half-Lives and Radioactive Decay Kinetics》（Libretexts，2013-11-24，读取日 2026-12-01）给出一阶过程 **t½ = ln2/k**，与 pandas 式同构。✅

#### S-B Python 条件表达式优先级

- **来源**: Python 3 语言参考 §6.13 Conditional expressions
- **URL**: https://docs.python.org/3/reference/expressions.html
- **版本 / 日期**: Python 3 官方语言参考；读取日 2026-12-01（server-modified 2026-11-30）
- **验证状态**: ✅ 已读取原文
- **关键结论**: 产生式 `conditional_expression: or_test ["if" or_test "else" expression]` 且 `expression: conditional_expression | lambda_expr` —— 条件表达式位于优先级格最底层，故 `0.4*a + 0.4*b + 0.2*c if cond else 0` 解析为 `(0.4*a+0.4*b+0.2*c) if cond else 0`，**整个和受条件支配**。
- **相关性**: 直接判定 R-02 的根因与修复形态（先算 `js_term` 再求和，或给 js 项单独加括号）。

#### S-C 正态-正态共轭后验

- **来源**: Kevin Murphy,《Conjugate Bayesian analysis of the Gaussian distribution》
- **URL**: https://www.cs.ubc.ca/~murphyk/Papers/bayesGauss.pdf
- **版本 / 日期**: §2 正态先验；PDF 内标注 2007-10-03；读取日 2026-12-01
- **验证状态**: ✅ 已读取原文（§2.1–2.3 公式 (10)–(20)）
- **关键结论**: 已知观测方差 σ²、正态先验 N(µ₀,σ₀²) 时，后验仍为正态，精度可加：**1/σ_n² = 1/σ₀² + n/σ²**（式 19/20），后验均值 = 精度加权平均；且「n 个观测等价于 1 个方差为 σ²/n 的观测」。原文图示与正文均指出**数据增多会压过先验**。
- **相关性**: 为 R-06 提供可直接落地的闭式更新，替代当前「算了不用」的伪贝叶斯代码；并为「数据充足度」提供正确形态——先验强度应体现为**先验标准差的有效缩放**，而非阈值距离。

#### S-D 时序模型的缺失值与频率要求

- **来源**: statsmodels `ARIMA` API 文档
- **URL**: https://www.statsmodels.org/stable/generated/statsmodels.tsa.arima.model.ARIMA.html
- **版本 / 日期**: statsmodels **0.15.0** 文档；读取日 2026-12-01（server-modified 2026-11-29）
- **验证状态**: ✅ 已读取原文（`missing` / `freq` 参数条目）
- **关键结论**: `missing` 选项为 `'none' | 'drop' | 'raise'`，默认 `'none'`（不做处理）；`freq` 需显式给出时间频率。即**自回归建模以「等间隔规则网格」为前提**，缺失必须显式声明处置策略，不能靠先 `dropna()` 再取相邻值——后者会把跨缺口的两期当作 lag-1。
- **相关性**: 支撑 R-05 的 AR(1) 修复形态：在**原始索引上 shift(1) 后再成对去 NaN**，跨缺口自然产出 NaN 对而非伪 lag-1 对。

#### S-E Rank IC 的度量口径

- **来源**: Shin, Jeong, Kim et al.,《Synergistic Formulaic Alpha Generation for Quantitative Trading based on Reinforcement Learning》
- **arXiv**: 2401.02710v2 | **日期**: 2024-01-05（v2 2024-07-09）| 读取日 2026-12-01
- **验证状态**: ✅ 已读取正文（摘要 + §II + §III）
- **关键结论**: 原文以 IC / Rank IC 作为因子评价指标，并说明「use the **Spearman rank correlation** coefficient to measure rank-based correlations」，度量对象是**因子值与目标变量（未来收益）的相关性**。
- **相关性**: 支撑 R-04 的修复方向：Rank IC 的语义是「t 期因子 × t 之后一期收益」，配对必须**按日期索引**建立，而非按行位置；日期集合不一致时位置配对会静默错配。
- **⚠️ 未取证项**: 「前瞻一期（forward return）」的显式定义句未在本次读取窗口内命中原文；本仓 `health.py:838` docstring 自身已写明「每期截面因子值与**下期收益**的 Spearman 秩相关」，故该口径以**仓内声明 + S-E 的 Spearman 口径**共同支撑，不额外声称外部逐字来源。

## 4. 综合分析

### 4.1 关键发现总结

1. **7 项评审意见全部成立**，且每项都有可重放的运行时读数或行号证据；无一项是误报。[置信度: ★★★★★]
2. **本仓 HEAD 测试非全绿（3 failed）**，红测试与评审 R-06 同源——融合层缺少真实后验更新，导致「数据充足信任统计 / 冷启动信任语义」两条设计哲学在代码里没有对应机制。[置信度: ★★★★★]
3. **依赖声明与文档真值源不一致**（pyproject 无 jieba / README 有 jieba；pyproject `>=3.9` / README `3.10+`），属同一类「声明面与实现面脱钩」缺陷。[置信度: ★★★★★]
4. **技术口径均有权威出处**：半衰期=权重比 2（S-A）、条件表达式最低优先级（S-B）、共轭精度可加（S-C）、AR 需规则网格（S-D）、Rank IC 用 Spearman（S-E）。修复不需要自创约定。[置信度: ★★★★☆]
5. **`health` 模块未导出**是评审描述里点到但未立案的真实可用性缺陷，属本批必要修复面（否则「五维健康度」这一对外卖点在库层面不可达）。[置信度: ★★★★☆]

### 4.2 技术 landscape 与本批定位

本仓是研究原型转可复用库的阶段。评审的 `verdict` 已给出定位：「适合作研究原型，作为可复用库使用前需要先补齐正确性和测试」。因此本批的**目标不是提升算法上限，而是消除「声称与实现脱钩」**：要么实现声称的语义，要么删除声称。

### 4.3 研究空白（本批不覆盖，登记为后续）

指纹指标本身的有效性（13 维是否真能预测下游预处理收益）无实证；本批不做因子收益回测，属另一研究范式。

## 5. 幻觉抑制审查（Step 2 Review）

> 本 review 在 §1–§4 完稿之后的**独立 pass** 执行，标注 `自查（单视角）`（RULE-4）；异构第二视角由 `ocr` 独立审计承担（RULE-5，见 [CHECKLIST.md](./CHECKLIST.md) §8）。

### 5.1 文献验证表（F4：外部引用 ≥3 条 ⇒ 建表）

| 引用 | ID / URL | 验证方式 | 状态 | 命中或差异 |
|------|----------|---------|------|-----------|
| S-A pandas ewm halflife | `pandas.pydata.org/.../pandas.DataFrame.ewm.html`（pandas 3.1.2） | donsetch tier1 抓取原文，读参数定义式 | ✅ 已验证 | 原文含 `α = 1 − exp(−ln(2)/halflife)`，与断言逐字一致 |
| S-A′ LibreTexts 半衰期 | `chem.libretexts.org/.../Half-Lives_and_Radioactive_Decay_Kinetics`（2013-11-24） | donsetch tier1 + focus 抽取 | ✅ 已验证 | 给出 t½ = ln2/k；领域为放射性衰变，**跨域同构**，仅作第二佐证 |
| S-B Python 语言参考 §6.13 | `docs.python.org/3/reference/expressions.html` | donsetch tier1 + must_contain 探针 | ✅ 已验证 | 产生式确认条件表达式在格底层 |
| S-C Murphy 共轭高斯 | `cs.ubc.ca/~murphyk/Papers/bayesGauss.pdf`（2007-10-03） | donsetch tier1 PDF 解析，读 §2.1–2.3 | ✅ 已验证 | 式 (19)(20) = 精度可加；本批用 n=1 形态（单观测 = 中位数） |
| S-D statsmodels ARIMA | `statsmodels.org/stable/generated/...ARIMA.html`（0.15.0） | donsetch tier1 must_contain="missing" | ✅ 已验证 | `missing='none'|'drop'|'raise'` + `freq` 条目命中；「等间隔前提」为**由参数语义推得**，非原文逐字句 |
| S-E arXiv Rank IC | arXiv:2401.02710v2（2024-07-09） | arXiv API（curl）+ donsetch PDF 两段读取 | ⚠️ 部分验证 | Spearman 口径命中；「forward/下期收益」逐字定义**未取证**，已改用仓内 docstring 支撑 |
| （弃用）Wikipedia Conjugate prior | `en.wikipedia.org` | curl 直连 + donsetch 三次重试 | ❌ 不可达 | egress 阻断（443 超时）→ 已降级至 S-C，未引用 |

### 5.2 技术声明验证

| 声明 | 来源 | 验证状态 |
|------|------|---------|
| 当前 `_exponential_weights` 半衰期处权重比为 e 而非 2 | 运行时 repro（E2）+ S-A | ✅ 已验证 |
| `complexity_need` 在 js=NaN 时恒为 0 | 运行时 repro（E2）+ S-B | ✅ 已验证 |
| `get_summary` 与 `get_classification_summary` 列名不匹配 | 运行时 KeyError（E2） | ✅ 已验证 |
| IC 位置对齐在日期集合不等时错配 | 运行时 repro（E2，符号翻转） | ✅ 已验证 |
| `volume_data` 全仓无计算引用 | `Grep` 全仓（E1 可重放） | ✅ 已验证 |
| `prior_prob`/`likelihood_prob` 计算后未被使用 | 静态读码 `semantic_fusion.py:225-226` @68df72a（E3） | ✅ 已验证 |
| AR(1) 在 dropna 后取相邻值会把跨缺口两期当 lag-1 | 静态读码 `fingerprint.py:174,191-192` @68df72a + S-D | ✅ 已验证 |
| 隔期缺失使 AR(1) 估计系统性偏低 | repro 中 0.8748 vs 0.8339 对照 | ⚠️ **未精确验证**：该对照的污染被中位数稀释，不足以证明幅度；仅证明「跨缺口对被计入」这一机制成立。修复后以「lag 对必须时间相邻」为验收判据，不以数值幅度为判据 |

### 5.3 Step 2 门禁（SPEC_PROCESS §Step 2 Review 门禁）

- [x] (a) FALSIFIED 断言已改写并记入修订记录 —— **无 FALSIFIED**。评审 7 项全部 CONFIRMED；本批对评审做了一处**加强**（S-01 health 未导出）与两处**补充**（S-02 版本声明矛盾、S-03 死代码同源），无一项被推翻。
- [x] (b) CONFLICT / STEP_GAP_OPEN 已仲裁 —— 1 项 CONFLICT：`README 3.10+` vs `pyproject >=3.9`（S-02）。**仲裁 = 以 `>=3.9` 为契约下限、README 改为与 pyproject 一致**；理由见 DESIGN §5.2 方案 B 否决理由。1 项 STEP_GAP_OPEN：S-E「forward return 逐字定义」未取证 → 以 **[单源-待二核]** 携带进 DESIGN（不阻断，因修复方向由仓内 docstring 独立支撑）。
- [x] (c) 阻断性断言双源满足 —— S-A（pandas + LibreTexts）、S-C（Murphy 闭式 + 本批测试对手算值的 E1 复核）双源；S-B 为语言规范单一权威（规范类不要求双源）；S-D 标注为参数语义推论；S-E 标 ⚠️ 且不阻断。
- [x] (d) 假设区条目已转 A/B 或以 [待定] 显式携带 —— 本批无独立假设区；全部不确定项落在 §5.2 与 §6.4。

### 5.4 待修正项（Step 2 自查发现，已在本文档内修正）

- [x] §3.2 R-05 初稿写作「隔期缺失使 AR(1) 明显偏离」，repro 读数不支持「明显」→ 已降级为机制性断言并登记于 §5.2 末行。
- [x] §3.1 初稿引用 commit message 的「110 tests」，实测 126 → 已改为实测读数并单列发现。

## 6. 对设计的输入

### 6.1 可用的技术方案

| 问题 | 候选方案 | 出处 |
|------|---------|------|
| R-01 jieba | (a) 加入 `dependencies`；(b) `extras` + 延迟导入（PEP 562 `__getattr__`） | 评审建议；S-A/README 现状 |
| R-02 优先级 | (a) js 项单独括号；(b) 先算 `js_term` 再求和 | S-B |
| R-03 get_summary | (a) 改列名对齐真实列；(b) 删除该方法；(c) 补 `is_boundary`/`ar1_median` 列使原声称成立 | 评审建议；S-03 |
| R-04 IC 对齐 | (a) 按日期索引 searchsorted 取「严格晚于 t 的第一个收益日」；(b) 要求两表 index 全等否则 raise | S-E；pandas `Index.searchsorted` |
| R-05 半衰期 | 改用 `exp(-ln2·k/halflife)` | S-A、S-A′ |
| R-05 AR(1) | 在原索引上 `shift(1)` 后成对 dropna | S-D |
| R-05 扩展窗口 | (a) 实现 walk-forward 扩展窗口；(b) 删除声称并改为「调用方负责切片」 | 评审建议 |
| R-06 贝叶斯 | (a) 实现正态-正态共轭后验 + 后验类别概率作置信度；(b) 改名规则仲裁器 | S-C |
| R-07 卫生 | (a) `conftest.py` 统一路径注入；(b) `package-dir` 映射去父目录依赖；(c) `git rm --cached` pyc | 评审建议 |

### 6.2 关键约束

1. **不得删除红测试来换取绿灯**（ADD Iron Law / RULE-2）：3 项红测试是设计意图的载体，修复必须让它们**变绿**，或给出书面理由改写其断言。
2. **公开 API 变更须显式登记**：`evaluate_health(volume_data=...)`、`get_summary`、`BayesianFactorClassifier` 均在 README/CODE_WIKI 有对外声称。
3. **Python 下限 `>=3.9`**：修复代码不得使用 3.10+ 专属 stdlib API（RULE-3 / Step 6 stdlib 下限检查）。
4. **与 `factor_pipeline/modules/factor_fingerprint` 的分叉**：评审 recommendations 第 5 条要求定单一事实来源。该仓不在本批范围（跨仓契约，Type-1），**只登记不实施**。

### 6.3 风险

| 风险 | 说明 | 缓解 |
|------|------|------|
| 数值口径变更导致下游结果漂移 | R-02/R-05/R-06 都会改变既有输出值（不是纯重构） | 每项修复配 golden 测试并记录「修复前/后」双读数；版本号升 1.1.0 |
| 共轭后验的 σ_obs 取值带主观性 | 指纹只带 AR(1) 中位数，无离散度信息 | 作为配置项显式暴露 + 在 DESIGN 登记为派生需求，附敏感性测试 |
| 删除 `volume_data` 破坏外部调用方 | `factor_pipeline` 可能传该参数 | 属**显式失败**（TypeError）而非静默无效；在 dev-log 与 CHANGELOG 声明 |

### 6.4 未决项登记（四元块）

- **U-1 与 factor_pipeline 内化副本的单一事实来源**
  - **判据**：两仓 `fingerprint.py` 的 diff 为空，或本仓被声明为唯一上游且副本改为依赖安装
  - **触发条件**：`factor_pipeline` 仓进入本工作区可写范围，或其维护者提出合并请求（可机械识别：跨仓 diff 文件数 = 0）
  - **当前倾向**：本仓为上游，`factor_pipeline` 改为依赖安装（评审 recommendations ⑤）
  - **证据等级**：E3（评审报告 architecture 字段记载「已有约 400 行差异」，本仓未独立复核）

- **U-2 指纹 13 维对下游预处理选择的实际增益**
  - **判据**：存在一组消融实验，去掉某维后下游 IC/换手率变化可测
  - **触发条件**：接入真实因子面板数据（`benchmarks/` 目前为空目录）后
  - **当前倾向**：不在本批范围，属独立研究批次
  - **证据等级**：待核

- **U-3 `sigma_obs`（AR(1) 观测噪声）的取值依据**
  - **判据**：由截面 AR(1) 估计的离散度（如 IQR/1.349）实测给出，而非固定常数
  - **触发条件**：`FactorFingerprint` 新增 `ar1_dispersion` 字段时（可机械识别：字段存在性检查）
  - **当前倾向**：本批先用配置常数 0.03 并做敏感性测试，U-3 留待有真实面板时收紧
  - **证据等级**：待核

- **U-4 扩展窗口是否值得实现**
  - **判据**：出现真实调用方需要「逐期重算指纹」的接口（而非调用方自行切片）
  - **触发条件**：`extract_fingerprint` 的调用点中出现循环内重复调用同一面板（可 grep 识别）
  - **当前倾向**：删除声称（方案 b），调用方负责时间切片；实现 walk-forward 属新增面
  - **证据等级**：E3（`fingerprint.py:6,91` @68df72a 与 `extract_fingerprint` 实现不一致）

## 7. 参考文献

1. pandas development team. *pandas.DataFrame.ewm*. pandas 3.1.2 documentation. https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.ewm.html （读取日 2026-12-01）
2. LibreTexts. *Half-Lives and Radioactive Decay Kinetics*. 2013-11-24. https://chem.libretexts.org/Bookshelves/Physical_and_Theoretical_Chemistry_Textbook_Maps/Supplemental_Modules_(Physical_and_Theoretical_Chemistry)/Nuclear_Chemistry/Nuclear_Kinetics/Half-Lives_and_Radioactive_Decay_Kinetics （读取日 2026-12-01）
3. Python Software Foundation. *6. Expressions — §6.13 Conditional expressions*. The Python Language Reference, Python 3. https://docs.python.org/3/reference/expressions.html （读取日 2026-12-01）
4. Murphy, K. P. (2007). *Conjugate Bayesian analysis of the Gaussian distribution*. University of British Columbia. https://www.cs.ubc.ca/~murphyk/Papers/bayesGauss.pdf （读取日 2026-12-01）
5. statsmodels development team. *statsmodels.tsa.arima.model.ARIMA*. statsmodels 0.15.0 documentation. https://www.statsmodels.org/stable/generated/statsmodels.tsa.arima.model.ARIMA.html （读取日 2026-12-01）
6. Shin, H.-G., Jeong, S., Kim, E.-Y., et al. (2024). *Synergistic Formulaic Alpha Generation for Quantitative Trading based on Reinforcement Learning*. arXiv:2401.02710v2. https://arxiv.org/abs/2401.02710 （读取日 2026-12-01）
7. StormstoutLau. *Spec 驱动开发规范* SPEC_PROCESS.md v1.7.2（2026-10-21），本仓副本 [SPEC_PROCESS.md](../SPEC_PROCESS.md)。
8. 外部评审报告 `Factor_Fingerprint` 条目，`F:/claude 评审归档/review-report.html`（2026-10-21，无版本声明）。

---

**Review 签字**: 实施者自查（单视角，RULE-4） 日期: 2026-12-01
**独立 pass**: 本 §5 于 §1–§4 完稿后的独立 pass 填写；异构审查见 CHECKLIST §8（ocr）
