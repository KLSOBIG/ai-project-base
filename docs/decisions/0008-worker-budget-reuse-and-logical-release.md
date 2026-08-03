# Decision 0008：限制 Worker 创建并优先复用

- 状态：accepted
- 日期：2026-08-03
- 补充：[Decision 0005](0005-orchestrator-only-delegation.md)、[Decision 0007](0007-native-dispatch-evidence-state-machine.md)

## 背景

orchestrator-only 将实现上下文移出主线程，但如果修复、返工和最终验证持续创建新 worker，主线程仍需接收多份重复上下文，创建成本和总 Token 会随轮次增长。最大并行数只能限制瞬时并发，不能限制一个顶层任务累计创建多少 worker。Codex Host 当前也不保证提供删除或归档原生子智能体的 API。

## 决策

每个顶层主任务默认累计最多成功创建 4 个原生 worker，并继续独立保留最大并行数。成功进入 `created` 才消耗预算；请求错误不消耗，完成或逻辑释放不返还。修复和返工优先以 `followup_task` 复用原 worker，后续角色优先复用能力匹配的已完成或空闲 worker；没有合理复用对象且创建预算耗尽时任务 `BLOCKED`。

worker 首次采用 `created -> running -> completed -> summarized -> released` 生命周期。逻辑释放只解除调度占用，不声称删除或归档 Codex UI 历史；已释放 worker 可在后续工作周期重新取得。顶层任务的项目归档与 Host 子智能体物理删除不得混同。

worker 只向主线程返回长度受限的结构化摘要，完整日志写入临时工作目录。连续错误工具路由达到配置上限时仍保持 `not_attempted` 并停止，不得伪造 Host 接口失败或进入 CLI fallback。

## 原因

- 累计创建预算限制整个任务的上下文扩散，并行上限继续保护速度；
- 原 worker 最了解自己的实现，返工复用通常同时降低 Token 和误解风险；
- 有界摘要使主线程只承载验收证据，完整日志仍可定点追溯；
- 逻辑释放准确表达仓库可约束的调度行为，不虚构 Host 删除能力。

## 影响

- policy 新增创建预算、复用、生命周期、摘要、日志和错误路由纠正配置；
- 下游升级只补缺失键，保留自定义模型 profile、worker 数量、并行上限和已有策略值；
- 默认预算可能使极端拆分任务更早暴露为 `BLOCKED`，主线程需先复用或重新收敛任务范围；
- Host 端真实复用、可见状态和物理删除能力仍需 Host 事件验证。
