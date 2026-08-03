# AGENTS.md

本文件是任何 AI、编码 Agent 或自动化工具进入本项目后的第一入口。

## 必读顺序

根主线程只读取本文件、`tasks/current.md` 和 `ai-project.json` 中的调度设置，形成最小任务信封后立即派发；不要默认读取 `README.md`、完整协议、业务记忆、完整 diff 或测试日志。implementation worker 和 verifier/release worker 再依次读取 `docs/ai-protocol.md`、`README.md`、已启用扩展指令及任务直接相关文件，并优先运行：

```bash
python3 scripts/context.py "当前任务描述"
```

该命令由 worker 执行，会自动将已启用扩展列为必读上下文。扩展只补充特定场景规则，不得覆盖用户指令、安全边界或本文件与 `docs/ai-protocol.md` 的核心协议。

代码任务采用 orchestrator-only。根主线程只负责需求边界、低成本原生派发、基于验收收据的风险判断和最终报告；不实现、不运行验证，也不默认读取完整 diff。worker 必须由当前父任务用 `collaboration.spawn_agent` 创建，并显式传入配置 profile 的 `model`、`reasoning_effort` 与有限 `fork_turns`；`create_thread`、独立任务、新会话和 CLI 进程都不能冒充 worker。执行中优先由 Host 直接显示生命周期（零 root Token）；只有 Host 能直接转发且不唤醒 root 时才转发 worker 短消息，否则静默。根主线程不得轮询、转述或生成中间进度，只在完成收据到达后审核和最终报告。修复、验证和发布优先复用原 worker；真实 `followup_task` 路由不可用时，可在累计预算内新建同模型原生 worker，不得因此转用 Sol 或独立会话。普通任务由 Terra worker 实施并验证，中风险增加独立低成本 reviewer，高风险触发项才允许 Sol 定点审查。worker 返回不超过配置上限的结构化收据，完整上下文、diff 和日志写 `.ai-work/`。详细生命周期、证据状态、模型验收和 fallback 规则见 `codex-model-routing` 扩展。

## 项目级规则

- 项目当前事实写入 `docs/`，不要依赖聊天历史。
- 任务进度写入 `tasks/current.md`，完成后运行 `python3 scripts/archive_task.py` 归档。
- 已验证且未来可复用的经验写入 `feedback/lessons.md`。
- 未解决且有证据的问题写入 `feedback/known-issues.md`。
- 原始日志、临时分析和上下文包写入 `.ai-work/`，不得作为长期记忆提交。
- 修改代码后必须通过 `scripts/verify.py` 中适用的验证。
- 不得伪造测试、构建、部署或验证结果。

## 记忆维护规则

五类记忆采用不同策略：

- **架构、业务、运维**：维护当前有效事实，直接修正过时内容；历史原因移入 Decision。
- **决策**：一个决策一个 ADR 文件；不得压缩或静默删除，失效时标记 `superseded` 并链接替代决策。
- **经验**：只保存已验证、可复用的根因和处理方式；出现重复或过大时由 AI 合并、拆分和淘汰失效内容。
- **任务**：只在 `tasks/current.md` 保存当前工作；完成后确定性归档，不把所有历史任务重新摘要进长期上下文。

当 `memory_check.py` 报告文件过大、重复标题或记忆冲突时，AI应自主完成语义整理，无需人工批准。Python 脚本只负责检测、归档、索引和验证，不机械改写语义内容。详细规则见 `docs/memory-maintenance.md`。

## 自治权限

AI 可以自主完成普通开发工作，包括修改代码和文档、增加测试、运行本地构建、运行本地容器、更新普通项目记忆、整理记忆、归档任务、修复验证失败和进行任务范围内的重构。

只有以下高危操作需要人工批准：

- 发布或回滚生产环境；
- 修改、删除或迁移生产数据；
- 读取、写入、轮换密钥或扩大权限；
- 对外部系统执行不可逆写操作；
- 绕过安全控制或降低安全基线；
- 大规模删除代码、仓库历史或持久化数据；
- 未在任务中明确授权的公共接口破坏性变更。

文字规则不是安全边界。生产凭据和高危权限不得直接暴露给 AI。

## 完成标准

任务完成前必须：

1. 检查修改没有超出任务范围；
2. 执行 quick 验证，适用时执行 full 验证；
3. 更新测试；
4. 对照架构、业务、决策、经验、任务五类记忆进行收口；
5. 将 `tasks/current.md` 状态设为“完成”并运行 `python3 scripts/archive_task.py`；
6. 明确报告未通过项、风险和剩余工作。

通用规则、记忆准入标准和反馈闭环见 `docs/ai-protocol.md`。
