# Decision 0009：原生 Worker 身份与显式模型路由

- 状态：accepted
- 日期：2026-08-03
- 补充：[Decision 0006](0006-visible-native-worker-preference.md)、[Decision 0008](0008-worker-budget-reuse-and-logical-release.md)

## 背景

独立 `create_thread` 任务可能在界面可见，也可能继承主线程默认模型。两者都不能证明它是当前父任务的原生 worker，且未显式指定模型和推理强度时，低成本 profile 会被主模型覆盖。

## 决策

合规 worker 只能由当前父任务实际调用 `collaboration.spawn_agent` 创建。`create_thread`、独立任务和新会话不是 worker，不消耗或满足 worker 创建预算，也不得作为 fallback。

派发必须先选择已启用 profile，并显式传入 `model`、`reasoning_effort` 及 `fork_turns="none"` 或有限正整数。禁止 `all`/完整上下文继承，禁止省略模型参数。派发台账记录 API、父任务、worker ID、请求 profile/model/effort、可观测的实际模型及 mismatch 状态；实际模型不可观测时记录该事实并保留请求参数证据。

实际模型与请求不匹配或使用主模型时，worker 不构成合规 `created`，任务必须 `BLOCKED`；只有用户明确批准该次升级时才能继续。

## 影响

- policy、下游模板和安装迁移补充显式派发与模型验收键，更新只补缺失项并保留自定义 profile 与未知 policy；
- Host 仍是唯一可提供实际创建和实际模型证据的主体，仓库单测只验证可分发契约与迁移；
- 独立任务不再能被用于规避原生 worker 创建或低成本模型策略。
