# AGENTS.md

开始任何任务前，依次读取：

1. `.ai/base/protocol/ai-protocol.md`；
2. `.ai/project/config.json`；
3. `.ai/project/tasks/current.md`；
4. 已启用扩展的 `instructions`；
5. 与当前任务直接相关的 `.ai/project/memory/` 和 `.ai/project/feedback/` 文件。

优先运行：

```bash
python3 .ai/base/scripts/context.py "当前任务描述"
```

代码任务采用 orchestrator-only：根主线程默认是 orchestrator，只能分析、范围与计划、拆分、派发、只读审查、验收和 Git 发布；可维护任务编排元数据，但不得改产品、框架、文档、配置或测试实现，也不得运行测试、构建或验证。只有父线程任务明确写明 `role=implementation worker` 或 `role=verifier-release worker` 时，该 worker 才获准在限定范围内写入和验证；worker 默认不得再派发。主线程默认派发一个 implementation worker，修复、返工和最终验证优先通过 `followup_task` 复用原 worker。每个顶层主任务累计创建预算默认 4，与最大并行数独立；没有合理复用对象且预算耗尽时 BLOCKED。worker 生命周期为 `created -> running -> completed -> summarized -> released`，其中 `released` 只是逻辑释放，不删除或归档 Codex UI 历史。返回主线程的结构化摘要有长度上限，完整日志写入 `.ai/work/`。Codex Desktop 和支持原生 multi-agent 的 Host 必须优先创建界面可见的原生 worker，并通过 commentary 报告派发、进展、审查和验证。文字说明、`functions.exec` 或错误工具路由均是 `not_attempted`；连续错误路由达到纠正上限后仍保持 `not_attempted` 并 BLOCKED，不得谎报接口失败或触发 CLI fallback。只有实际 `spawn_agent` 返回错误才是 `request_error`，返回 worker/task 标识或 Host 创建事件才是 `created`。同一派发最多两次真实原生调用。用户明确要求可见过程时禁止 fallback，真实原生请求失败即 BLOCKED。Host 不支持子线程时必须停止并报告 BLOCKED，不得降级实施。顶层任务归档与子智能体物理删除不得混同；Host 没有删除/归档子智能体 API 时明确记录该边界。

扩展不得覆盖用户指令、安全边界或核心协议。项目事实、任务和经验属于 `.ai/project/`；`.ai/base/` 由基座升级管理，不要直接修改。
