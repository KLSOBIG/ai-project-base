# AGENTS.md

本文件是任何 AI、编码 Agent 或自动化工具进入本项目后的第一入口。

## 必读顺序

开始任务前，依次阅读：

1. 本文件；
2. `docs/ai-protocol.md`；
3. `README.md`；
4. `tasks/current.md`；
5. `ai-project.json` 中已启用扩展的 `instructions`；
6. 与当前任务直接相关的架构、业务、决策和反馈文件。

不要为了“完整”而一次性读取全部历史。优先运行：

```bash
python3 scripts/context.py "当前任务描述"
```

该命令会自动将已启用扩展列为必读上下文。扩展只补充特定场景规则，不得覆盖用户指令、安全边界或本文件与 `docs/ai-protocol.md` 的核心协议。

代码任务采用 orchestrator-only：根主线程默认是 orchestrator，只能分析、范围与计划、拆分、派发、只读审查、验收和 Git 发布；可维护任务编排元数据，但不得改产品、框架、文档、配置或测试实现，也不得运行测试、构建或验证。只有父线程任务明确写明 `role=implementation worker` 或 `role=verifier-release worker` 时，该 worker 才获准在限定范围内写入和验证；worker 默认不得再派发。worker 只能由当前父任务实际调用 `collaboration.spawn_agent` 创建；`create_thread`、独立任务或新会话不是 worker，不计为合规派发且不得作为 fallback。派发前必须从启用配置选择 profile，显式传入 `model`、`reasoning_effort` 和 `fork_turns="none"` 或有限正整数，禁止完整继承主模型。台账必须记录派发 API、父任务、worker ID、请求 profile/model/effort；Host 可观测时记录实际模型和 mismatch 状态，不可观测时不得伪造。实际模型不匹配或使用主模型时不算合规 `created`，必须 BLOCKED，除非用户明确批准升级。主线程默认派发一个 implementation worker，修复、返工和最终验证优先通过 `followup_task` 复用原 worker。每个顶层主任务累计创建预算默认 4，与最大并行数独立；没有合理复用对象且预算耗尽时 BLOCKED。worker 生命周期为 `created -> running -> completed -> summarized -> released`，其中 `released` 只是逻辑释放，不删除或归档 Codex UI 历史。返回主线程的结构化摘要有长度上限，完整日志写入 `.ai-work/`。Codex Desktop 和支持原生 multi-agent 的 Host 必须优先创建界面可见的原生 worker，并通过 commentary 报告派发、进展、审查和验证。文字说明、`functions.exec` 或错误工具路由均是 `not_attempted`；连续错误路由达到纠正上限后仍保持 `not_attempted` 并 BLOCKED，不得谎报接口失败或触发 CLI fallback。只有实际 `spawn_agent` 返回错误才是 `request_error`，返回 worker/task 标识或 Host 创建事件才是 `created`。同一派发最多两次真实原生调用。用户明确要求可见过程时禁止 fallback，真实原生请求失败即 BLOCKED。Host 不支持子线程时必须停止并报告 BLOCKED，不得降级实施。顶层任务归档与子智能体物理删除不得混同；Host 没有删除/归档子智能体 API 时明确记录该边界。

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
