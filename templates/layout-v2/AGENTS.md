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

代码任务采用 orchestrator-only：根主线程默认是 orchestrator，只能分析、范围与计划、拆分、派发、只读审查、验收和 Git 发布；可维护任务编排元数据，但不得改产品、框架、文档、配置或测试实现，也不得运行测试、构建或验证。只有父线程任务明确写明 `role=implementation worker` 或 `role=verifier-release worker` 时，该 worker 才获准在限定范围内写入和验证；worker 默认不得再派发，避免递归委派。主线程默认派发一个 implementation worker，审查由主线程只读完成，不强制独立 reviewer；最后派发 verifier-release worker，或明确让同一 worker 继续承担。Codex Desktop 和支持原生 multi-agent 的 Host 必须优先创建界面可见的原生 worker，并通过 commentary 报告派发、进展、审查和验证；不得把临时 CLI worker 说成同等可见。只有原生能力不可用或实际创建失败时，CLI worker 才可 fallback，且须事先说明不可见性与影响，Host 能请求确认时先确认；用户明确要求可见过程时禁止 fallback，原生创建失败即 BLOCKED。Host 不支持子线程时必须停止并报告 BLOCKED，不得降级实施。

扩展不得覆盖用户指令、安全边界或核心协议。项目事实、任务和经验属于 `.ai/project/`；`.ai/base/` 由基座升级管理，不要直接修改。
