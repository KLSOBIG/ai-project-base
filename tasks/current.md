# 当前任务

## 标识

- ID：TASK-XXX
- 状态：待 verifier/release（实施已完成）
- 日期：2026-08-03
- 负责人：AI

## 目标

实现 worker 进度“Host 零 Token 优先、worker 直转其次、需唤醒 root 则静默”的分发契约；完成后由 root 按既有协议审核和报告。

## 范围

### 包含

- `codex-model-routing` 配置、安装迁移、分发指令、相关文档与回归测试。

### 不包含

- 不实现或模拟 Codex Host UI、Token 计费、轮询服务或新 worker 创建路径。

## 约束

- 优先 0 根主线程 Token；无法达到时优先消耗 worker Token；若中间输出必须唤醒 root，则关闭中间输出。
- 保留现有原生 worker、模型路由、可见性、fallback、生命周期、预算和完成收据约束。

## 角色分工

- 根主线程（默认 orchestrator）：使用最小上下文确定边界、派发、读取文件统计与有界验收收据、处理高风险升级和最终报告；不得修改实现、运行验证或默认读取完整 diff；
- implementation worker：仅当父线程任务明确包含 `role=implementation worker` 时，才可在限定范围内写入、测试和针对性验证；默认不得再派发；
- verifier-release worker：仅当父线程任务明确包含 `role=verifier-release worker` 时，才可执行最终验证、失败修复、记忆收口和任务归档；用户已授权时同时完成 Git 提交和推送。默认不得再派发，可明确授权同一 worker 继续承担。

启用 orchestrator-only policy 时，worker 只能由当前父任务的 `collaboration.spawn_agent` 创建；`create_thread`、独立任务和新会话不是 worker，不计合规派发且不得 fallback。每次派发从配置选择 profile，显式传入 `model`、`reasoning_effort` 和 `fork_turns="none"` 或有限正整数；记录派发 API、父任务、worker ID、请求 profile/model/effort，并在可观测时记录实际模型与 mismatch。实际模型不匹配或使用主模型时不算合规 `created`，除非用户明确批准升级。主线程完成只读审查，不强制独立 reviewer。每个顶层主任务维护累计创建预算和独立的最大并行数；修复、返工与最终验证优先通过 `followup_task` 复用已完成或空闲 worker。worker 生命周期为 `created -> running -> completed -> summarized -> released`，`released` 仅是调度器逻辑释放，不删除或归档 Codex UI 历史。返回主线程的结构化摘要有长度上限，完整日志写临时工作目录。文字说明、`functions.exec`、错误工具路由或无 Host 返回值均为 `not_attempted`；连续错误路由达到纠正上限后仍保持 `not_attempted` 并 `BLOCKED`，不能谎报接口失败或触发 CLI fallback。只有实际 `spawn_agent` 返回错误才是 `request_error`，返回 worker/task 标识或 Host 创建事件才是 `created`。用户要求可见过程时禁止 fallback；主线程不得降级实施或运行验证。顶层任务归档与子智能体物理删除不得混同。

## 计划

- [x] 阅读相关上下文；
- [x] 确认现有行为和测试；
- [x] 完成并提交已批准设计规格；
- [x] 完成实施计划：`docs/superpowers/plans/2026-08-03-worker-progress-zero-token.md`；
- [x] 实现最小改动；
- [x] 增加或更新测试；
- [x] 执行 quick 验证；
- [x] 执行适用的 full 验证；
- [ ] 对照五类记忆完成收口；
- [ ] 将任务状态设为完成并归档。

## 验证

| 命令或检查 | 状态 | 证据/说明 |
|---|---|---|
| `python3 scripts/verify.py --profile quick` | 通过 | 2026-08-03：23 tests 通过。 |
| `python3 scripts/verify.py --profile full` | 通过 | 2026-08-03：memory check、23 tests、compileall 通过。 |

## 发现与临时假设

> 未确认的内容只能留在这里或 `.ai-work/`，不得直接进入长期记忆。

- Host 是否可以零 Token 显示生命周期、或不唤醒 root 直转 worker 消息，属于 Host 运行时能力；仓库仅分发策略，不能自行证明。

## 完成摘要

- implementation worker 已完成；待 verifier/release 审核、收口和归档。Host 运行时 Token/唤醒行为仍需 Host 集成证据，仓库验证不能证明。
