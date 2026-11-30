# DEV-LOG-001：review-remediation（外部评审 + OCR 审计修复）

---
id: DEV-LOG-001
feature: review-remediation
date: 2026-12-01
version: 1.0
---

## 做了什么

按 [SPEC_PROCESS.md](../../SPEC_PROCESS.md) 的 T1 完整管线执行一个修复批：

1. **Step 1-2**：把外部评审报告的 7 项意见逐条取证（运行时复现 + 静态读码），产出 [RESEARCH.md](../../spec/review-remediation/RESEARCH.md)。7 项全部 CONFIRMED，无一项误报；另补 3 项评审未列的真实缺陷（health 未导出、版本声明矛盾、死代码同源）。
2. **Step 3-4**：产出 [DESIGN.md](../../spec/review-remediation/DESIGN.md)，为每项修复选定口径并给出 4 个被否决的替代方案。
3. **Step 5-6**：产出 [IMPLEMENTATION.md](../../spec/review-remediation/IMPLEMENTATION.md)，含依赖版本 PyPI 核验与 stdlib 下限检查。
4. **Step 7-8**：产出 [CHECKLIST.md](../../spec/review-remediation/CHECKLIST.md) 并做四文档一致性核对。
5. **Step 9（TDD）**：先写 7 个新测试文件取红（54 failed / 29 passed），再实现取绿。既有 3 项红测试**断言一字未改**，靠实现转绿。
6. **Step 10（ADD）**：跑 ADD 四阶段 + 取证矩阵；用 `open-code-review` 做异构基座独立审计并复审。

## 关键决策与依据

| 决策 | 依据 |
|------|------|
| jieba 走「声明补齐」而非「可选 + 延迟导入」 | `__init__.py` 无条件导出 8 个语义符号，README 亦把 jieba 列为依赖 → 事实硬依赖；做可选需给每个符号加降级路径，新增面 > 收益 |
| 半衰期改 `ln2/halflife` | pandas `ewm(halflife=...)` 官方定义 α = 1 − exp(−ln2/halflife)；LibreTexts 一阶衰变 t½ = ln2/k 同构 |
| `complexity_need` 先算 `js_term` 再求和 | Python 语言参考 §6.13 产生式证明条件表达式在优先级格底层 |
| AR(1) 改 `shift(1)` 后成对去 NaN | statsmodels `ARIMA(missing=..., freq=...)` 文档表明自回归以等间隔网格为前提 |
| Rank IC 按日期配对（严格晚于 t 且不跨一个因子期） | 评审 R-04 + arXiv:2401.02710 的 Spearman 口径；仓内 docstring 自身已声明「下期收益」 |
| 融合层实现正态-正态共轭后验而非改名 | Murphy (2007) 式 (19)(20) 闭式可落地；3 项红测试的意图正是「数据充足信任统计 / 冷启动信任语义」，改名无法让它们变绿 |
| 删除 `volume_data` 而非实现 | 实现流动性维度属新功能（方案 D 否决）；保留 = 谎称已计入 |
| 删除扩展窗口声称而非实现 | 本仓无逐期重算指纹的调用方（U-4 触发条件未满足） |
| `requires-python` 取 `>=3.10` | 两处真值源冲突时取对外已声称的更严值；本仓从未在 3.9 上验证 |
| 打包用 `package-dir` 映射 | 实测：改名目录 `ff_renamed` 下 `pip install .` 成功且可导入（旧写法会静默产出空 wheel） |

## 遇到的问题

1. **检索通道全线不可用**：`english-search` 返回 522、`WebFetch` 域名校验失败、`donsetch.web_search` 全引擎失败、`en.wikipedia.org` 与 `raw.githubusercontent.com` 被 egress 阻断。按 F3 逐条记录降级链，最终经 `donsetch tier=1` + `curl` + arXiv API 取到 5 个可验证来源。
2. **OCR 首轮 `core/health.py` 子任务 LLM 超时**（`status: completed_with_errors`）→ 单独补扫，新增 15 findings（含 1 HIGH）。首轮 56 + 补扫 15 = 71。
3. **两条审计断言未被复现**：OCR#5 称恒定截面会让 `np.histogram` 抛 `ValueError`（numpy 2.1.3 实测只告警不抛）；OCR#9 称仲裁分支「effectively unreachable」（实测 `fallback_to_mixed` 可达）。均按「不采纳未证实部分、只采纳可证部分」处理，见 CHECKLIST §2.4。
4. **自写测试的三处失真**（实现前被运行暴露）：AR(1) 隔期测试误用 `data[::2]` 重建了连续索引；IC 短表断言写成位置等式；AR(1) 稠密面板容差未考虑 OLS 小样本向下偏差。均已改写为机制断言。

## 下一步

见 [docs/PROGRESS.md](../PROGRESS.md) §四执行序：U-1（跨仓单一事实来源）→ U-18（布局标准化）→ U-19（health 评分口径，需用户裁决）。

## 未覆盖项（诚实声明）

- Python 3.10 / Linux 未实测（本机仅 3.13.5 / Windows）
- 未做全新虚拟环境的「只装声明依赖」验证，改用 AST 枚举导入面 ⊆ 声明集合的等价机械检查（`test_declared_dependencies_cover_all_imports`）
- OCR 对修复后代码的复审**已取回**：窄范围复审（3 文件）返回 13 findings，**0 critical / 0 high ⇒ 无 P1 回归**；3 项已修（docstring `Usage` 照抄即 TypeError、非正 `decay_halflife` 静默反转衰减方向、注释与实现相反），其余映射到既有 U-7/U-8/U-10 或新增 U-23~U-26。见 CHECKLIST §8.6
- 本环境 egress 阻断 github.com，推送需在可联网环境执行
