# Agent Loop Host E2E 检查

本清单只记录人工或 Host 可观察的证据；不得伪造 `spawn_agent` 事件、实际模型或 Token 数据。

- [ ] Host 显示根主流程仅创建一个协调器的 `spawn_agent` 事件。
- [ ] 该事件显式记录 model、reasoning effort 与有限 `fork_turns`。
- [ ] 协调器的实现、返工和验证回到原 implementer；中风险最多一个 reviewer。
- [ ] Host 可观测实际模型时，比对 receipt 的 requested/actual model 与 mismatch 状态。
- [ ] Host 不可观测实际模型时，receipt 明确记录“不可观测”。
- [ ] 最终 verifier-release 的 tree/digest 复用或 quick/full 重跑证据可检查。
