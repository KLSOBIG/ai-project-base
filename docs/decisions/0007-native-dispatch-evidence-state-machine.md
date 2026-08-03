# Decision 0007：原生派发使用证据状态机

- 状态：accepted
- 日期：2026-08-03
- 补充：[Decision 0006](0006-visible-native-worker-preference.md)

## 背景

原生 worker 派发曾把“没有成功发出 `spawn_agent` 工具调用”误报为接口创建失败。该错误会绕过原生可见 worker，过早进入不可见的 CLI fallback，也无法提供真实 Host 错误证据。

## 决策

每个原生派发只能处于 `not_attempted`、`request_error`、`created` 之一。普通命令、文字说明、错误工具路由和无 Host 返回值均为 `not_attempted`；只有实际 `spawn_agent` 返回错误才是 `request_error`；只有返回 worker/task 标识或 Host 创建事件才是 `created`。

同一派发最多两次真实调用。参数/schema 错误修正后重试；只有能力不可用或服务端错误的真实失败才可判定 CLI fallback。用户要求可见过程时，真实失败直接 `BLOCKED`。

## 影响

- Host 必须记录每次真实原生调用及其返回，不能把未调用当作失败；
- 配置新增稳定状态列表和尝试上限，升级仅补缺失键并保留项目自定义 worker 数量与 profile；
- Python 回归测试验证契约、迁移和入口文本，真实调用结果仍以 Host 事件为准。
- 创建预算、复用和 worker 生命周期由 [Decision 0008](0008-worker-budget-reuse-and-logical-release.md) 补充，不改变本决策的派发证据定义。
