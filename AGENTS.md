# AGENTS.md

> **本文件 = SPEC_PROCESS 的操作摘要桥**：让进入本仓的 agent 工具拿到行为对齐指引。
> **权威源**：[SPEC_PROCESS.md](SPEC_PROCESS.md) —— 本文件保持「指针 + 最小摘要」，不复制规则全文；如有出入以 SPEC_PROCESS 为准。

## 仓库性质

量化因子研究模块（Python 包）：因子指纹提取 → 自适应分类 → 语义-统计融合 → 迁移监测 → 五维健康度。目标用户是需要按因子类型自动选择预处理流程的量化研究员。

**本仓严格遵守 Spec 驱动开发规范**：任何功能开发 / 缺陷修复须走 [SPEC_PROCESS.md](SPEC_PROCESS.md) 的 10 步流程（RESEARCH → DESIGN → IMPLEMENTATION → CHECKLIST 四文档 + 8 道 Review 门禁），并遵守 Review 独立性规则 RULE-1~6。

## 校验命令

修改任何代码后、提交前运行：

```bash
python -m pytest -q            # 全量测试（当前基线：209 passed）
python demo.py                 # 端到端冒烟（4 段演示须全部输出）
```

## 禁止事项

- **不得跳过测试**，不得为了让测试变绿而删除或改写测试断言（红测试是未实现的设计意图，只能靠实现转绿）
- **不得跳过 Step 2/4/6/8 的 Review 门禁**，偶数步是门禁
- **同一文件的多个修改必须严格串行**（并行 Edit 会以陈旧快照覆盖先发编辑，产生静默回滚）；不同文件可并行
- 批量编辑后必须对全部修改行做**全覆盖**核对（不得抽样），再跑校验命令
- **制品状态变更必须同步 front-matter**（`id` / `version` / `status` / `date` / `depends`），且与对外声称（`docs/PROGRESS.md` 行 / README 版本与 API 表 / CODE_WIKI 签名表）一致
- **对外声称必须与实现一致**：docstring / README / CODE_WIKI 中的签名、返回类型、依赖、Python 版本若与代码脱钩即为缺陷（本仓 v1.1.0 的一批缺陷全部源于此）
- 破坏性变更（删除公开参数、改变返回键、改变数值口径）必须在 README 变更记录 + `docs/dev-log/` 中显式声明，并升 minor 版本

## 权威源指针

| 主题 | 权威源 |
|------|--------|
| 流程宪法（10 步 + Review 规则） | [SPEC_PROCESS.md](SPEC_PROCESS.md) |
| 四文档模板 | [spec/templates/](spec/templates/) |
| 知识库 / API 参考 | [CODE_WIKI.md](CODE_WIKI.md) · [README.md](README.md) |
| 待办与未决项登记 | [docs/PROGRESS.md](docs/PROGRESS.md) |
| 开发日志 | [docs/dev-log/](docs/dev-log/) |
| 最近一批完整流程产出 | [spec/review-remediation/](spec/review-remediation/) |

## 独立审计工具

本仓可用 `open-code-review`（`ocr`）做异构基座独立审计，满足 RULE-5 的「reviewer 与 implementer 异基座」条件：

```bash
ocr scan --format json --audience agent        # 全仓（无需 diff）
ocr review --from main --format json           # 增量
```

审计输出**只标记问题、永不直接改写实现**（单向权限，防 answer corruption）——与 RULE-5 同构。
