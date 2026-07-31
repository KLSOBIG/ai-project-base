# Decision 0005：采用 Orchestrator-Only 子线程实施

- 状态：accepted
- 日期：2026-07-31
- 替代：[Decision 0004](0004-mandatory-implementation-delegation.md)

## 背景

Decision 0004 仍保留小任务 direct、Host 不支持时主线程降级实施，以及主线程最终验证。实际任务即使修改大量文件，仍可能由主线程完成编码和测试，策略没有实现用户要求的职责隔离。

## 决策

启用 `codex-model-routing` 的项目采用 orchestrator-only：根主线程默认是 orchestrator，只分析、范围与计划、拆分、派发、只读审查、验收和 Git 发布，并仅维护任务编排元数据。它不得改产品、框架、文档、配置或测试实现，也不得运行测试、构建或验证。父线程任务明确包含 `role=implementation worker` 或 `role=verifier-release worker` 时，对应 worker 才能在限定范围内完成写入、测试、验证、失败修复、任务收口与归档；worker 默认不得递归派发。

默认一个 implementation worker；确实独立时最多两个并行 worker。主线程只读审查实现结果，不强制独立 reviewer；最终由 verifier-release worker 验证、修复和收口，也可明确授权同一 worker 继续承担。Host 无可用子线程能力时停止并报告 `BLOCKED`，不得降级。

## 边界

基座只能分发 AGENTS 入口、扩展指令和 policy，不能自行调用 Codex Host 的 `spawn_agent` API。仓库单测仅验证文本、安装与迁移；真实调度需要 Host 端到端或事件证据。

## 影响

- 不再存在 direct、阈值或主线程验证路径；
- 旧 2.1 policy 更新时移除 direct 和阈值键，写入固定约束并保留自定义 worker 数量；模型 profile 的自定义保持；
- Host 不支持子线程时，写入型任务将显式阻塞；
- 调度纪律更强，但依赖 Host 能力和可观测证据。

## 验证

- 新安装与更新入口无条件禁止主线程实施与验证；
- 旧 policy 迁移移除 direct/阈值字段，并保留自定义 profile 与 worker 数量；
- 分发文本不声称 Python 单测可以证明 Host spawn。
