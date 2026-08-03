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

代码任务采用 orchestrator-only：根主线程默认是 orchestrator，只能分析、范围与计划、拆分、派发、只读审查、验收和 Git 发布；可维护任务编排元数据，但不得改产品、框架、文档、配置或测试实现，也不得运行测试、构建或验证。只有父线程任务明确写明 `role=implementation worker` 或 `role=verifier-release worker` 时，该 worker 才获准在限定范围内写入和验证；worker 默认不得再派发。worker 只能由当前父任务实际调用 `collaboration.spawn_agent` 创建；`create_thread`、独立任务或新会话不是 worker，不计为合规派发且不得作为 fallback。派发前必须从启用配置选择 profile，显式传入 `model`、`reasoning_effort` 和 `fork_turns="none"` 或有限正整数，禁止完整继承主模型。台账必须记录派发 API、父任务、worker ID、请求 profile/model/effort；Host 可观测时记录实际模型和 mismatch 状态，不可观测时不得伪造。实际模型不匹配或使用主模型时不算合规 `created`，必须 BLOCKED，除非用户明确批准升级。其余 worker 生命周期、证据状态与可见性约束见已启用扩展。

扩展不得覆盖用户指令、安全边界或核心协议。项目事实、任务和经验属于 `.ai/project/`；`.ai/base/` 由基座升级管理，不要直接修改。
