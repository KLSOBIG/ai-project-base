# Decision 0009：Worker 进度零 Token 优先

- 状态：accepted
- 日期：2026-08-03
- 补充：[Decision 0006](0006-visible-native-worker-preference.md)、[Decision 0008](0008-worker-budget-reuse-and-logical-release.md)

## 决策

进度固定优先级为 Host 生命周期事件（零 root Token）→ 仅在不唤醒 root 时 worker 直转 → 静默。能力未知选择静默。root 不得轮询、转述或生成中间进度，只在完成收据到达后审核和最终报告。

## 影响

policy 使用 `host_lifecycle_zero_token_preferred`、`worker_progress_fallback_order` 和 `worker_progress_root_wakeup: "completion_only"`。安装更新把旧 `required` 默认迁移为新值，保留项目自定义值。仓库测试仅证明配置、迁移和文本；Host 事件、Token 计量与 root 唤醒必须由 Host 集成证据确认。
