# Decision 0006：原生可见 Worker 优先

- 状态：accepted
- 日期：2026-07-31
- 补充：[Decision 0005](0005-orchestrator-only-delegation.md)

## 背景

orchestrator-only 使写入和验证离开根主线程，但临时 Codex CLI worker 与 Codex Desktop 原生 worker 都可能拥有独立上下文。前者通常只在终端后台运行，用户无法从侧边栏看到创建、进度或结果，不能被表述为同等可感知的子智能体。

## 决策

支持原生 multi-agent 的 Host 必须优先使用界面可见的原生 worker；Codex Desktop 使用 `spawn_agent`。主线程必须在 commentary 公开派发、阶段进展、审查和验证状态。

CLI worker 仅在原生能力不可用或实际创建失败后可作为 fallback。启动前必须说明原因、不可见性和影响；Host 能请求确认时先确认。用户明确要求可见子智能体、可感知进度或界面可见过程时，禁止 CLI fallback，原生创建失败即 `BLOCKED`。

## 影响

- 独立上下文不再被视为原生可见性的替代证明；
- policy 新增原生优先、CLI fallback、可见请求和进展报告的稳定配置键；
- 2.2.0 下游更新会得到新默认，但保留自定义 worker 数量和 profile；
- Python 回归测试只验证可分发契约，真实可见性以 Host 事件和任务界面为证据。
