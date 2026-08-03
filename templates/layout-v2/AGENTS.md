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

代码任务采用 orchestrator-only。根主线程只读取本文件、当前任务和调度设置，负责需求边界、低成本原生派发、基于验收收据的风险判断和最终报告；不实现、不运行验证，也不默认读取 README、完整协议、完整 diff 或测试日志。worker 必须由当前父任务用 `collaboration.spawn_agent` 创建，并显式传入配置 profile 的 `model`、`reasoning_effort` 与有限 `fork_turns`；`create_thread`、独立任务、新会话和 CLI 进程都不能冒充 worker。修复、验证和发布优先复用原 worker；真实 `followup_task` 路由不可用时，可在累计预算内新建同模型原生 worker。普通任务由 Terra worker 实施并验证，中风险增加独立低成本 reviewer，高风险触发项才允许 Sol 定点审查。完整上下文、diff 和日志由 worker 处理，主线程只接收有界结构化收据。详细规则见已启用的 `codex-model-routing` 扩展。

扩展不得覆盖用户指令、安全边界或核心协议。项目事实、任务和经验属于 `.ai/project/`；`.ai/base/` 由基座升级管理，不要直接修改。
