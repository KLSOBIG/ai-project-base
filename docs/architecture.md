# 系统架构

> 本文件描述当前有效架构。接入具体项目后请替换占位内容。

## 系统目标

- 待填写：系统解决的问题。
- 待填写：核心质量目标，例如可用性、性能、安全性和可维护性。

## 系统边界

- 系统负责：待填写。
- 系统不负责：待填写。
- 上游系统：待填写。
- 下游系统：待填写。

## 组件与职责

| 组件 | 职责 | 关键依赖 |
|---|---|---|
| 待填写 | 待填写 | 待填写 |

## 关键数据流

1. 待填写。

## 技术约束

- 待填写：语言、框架和版本；
- 待填写：数据一致性要求；
- 待填写：禁止事项和兼容约束。

## 代码导航

| 路径 | 说明 |
|---|---|
| `src/` | 业务代码，按实际项目修改 |
| `tests/` | 自动化测试，按实际项目修改 |

## 基座协议扩展

基座通过文件系统扩展包适配特定 Agent、模型或工作场景，不引入运行时编排平台：

1. `.ai/project/config.json` 保存启用列表、搜索路径和项目级设置；
2. `.ai/base/scripts/_common.py` 解析并限制扩展路径只能位于项目内；
3. `context.py` 将已启用扩展的指令作为必读上下文；
4. `memory_check.py` 将缺失、损坏或路径越界的已启用扩展报告为错误；
5. `adopt.py --update` 更新内置扩展，但不覆盖项目本地扩展。

`.ai/project/extensions/` 的同名扩展优先于 `.ai/base/extensions/builtin/`，因此项目可以在不修改基座托管文件的前提下替换策略。扩展不能覆盖核心协议、用户指令或环境安全限制。

`codex-model-routing` 通过声明式 orchestrator-only policy 约束 Host Agent 的原生子线程使用：根主线程只分析、拆分、派发、只读审查、验收与 Git 发布；明确标记角色的 worker 才可写入和验证。调度由两个独立资源约束控制：每个顶层主任务的累计创建预算限制整个任务成功创建的 worker 总数，最大并行数限制同时运行数。Host 优先用 `followup_task` 复用产生实现的 worker 或其他已完成/空闲 worker，只有无法合理复用且预算允许时才 `spawn_agent`。

worker 只能由当前父任务的 `collaboration.spawn_agent` 创建，并显式使用配置中的低成本 profile。根主线程处于最小上下文数据面之外：完整项目上下文、diff、搜索与验证日志由 worker 处理，主线程只消费文件统计、绑定 tree 的有界验收收据和风险片段。普通任务复用实施 worker 验证，中风险使用独立低成本 reviewer，高风险才升级。`followup_task` 路由不可用时可在累计预算内新建同 profile 原生 worker，不能转用独立任务、CLI 或主线程实施。worker 生命周期、逻辑释放和证据状态保持不变；仓库只分发契约，真实 Host 行为仍需工具事件证明。

## v2 安装边界

下游安装使用三个稳定边界：

- `.ai/base/`：基座托管的协议、脚本、内置扩展、清单和模板，更新可覆盖；
- `.ai/project/`：项目配置、记忆、任务、反馈和本地扩展，普通更新只补缺失配置；
- `.ai/work/`：可删除、被 Git 忽略的日志和临时上下文。

根目录只保留 create-only 的 `AGENTS.md` 入口和项目自己的 README。GitHub Actions 工作流为可选安装。

清单的每个 managed 文件同时声明源码仓库路径、安装包路径和目标路径，使展开的基座源码与已安装的 `.ai/base` 都能作为分发源。v1 迁移先复制旧项目记忆并备份配置，校验目标后才清理已知旧基座文件；未知文档和业务文件不参与清理。

基座源仓库仍使用展开布局并标记为 `project.template_repository: true`，便于开发测试且不保留维护任务流水。普通下游项目初始化为 `false` 并正常归档任务。

## 任务循环工件 schema 与收据复用

`scripts/agent_loop.py` 为任务循环提供仅标准库的 JSON 工件契约：brief、review package、review 和 receipt 模板使用稳定英文 key，面向人的 `message_zh` 与 Markdown 正文必须包含中文。receipt 记录 tree、验证配置摘要、派发证据和 Host 可观测性；未观测实际模型时只能标记“不可观测”，不得由配置映射推断。

收据复用只在 `tree_or_commit` 与 `verification_config_digest` 双键完全匹配时成立。协调器上下文只读取 brief 明示的相对文件，拒绝绝对路径、目录逃逸、重复和不存在文件；默认预算为 14,665 B，未获中文批准的超限请求不会渲染或写出 bundle。

路由扩展规定根主流程只一次派发协调器。协调器记录 `dispatch_state`，返工优先回原 implementer；中风险只有单 reviewer，最终 verifier-release 必须复用双键匹配的验证，或记录 quick/full 的重新执行结果。该架构分发检查契约，不把本地 Python 测试当作 Host 事件证据。
