# 当前任务

## 标识

- ID：TASK-2026-08-04-rollback-worker-progress
- 状态：待 verifier 收口
- 日期：2026-08-04
- 负责人：AI

## 目标

撤销已放弃的 worker progress zero-token 功能，恢复其引入前的策略、安装和测试行为。

## 范围

### 包含

- 反转 `c22c967`、`c3df52f` 与合并提交 `58ccaae` 的功能改动。
- 删除对应规格、计划与 Decision 0009。

### 不包含

- 不改动早于该功能的原生 worker 生命周期、低成本派发与最小上下文策略。
- 不归档当前任务；留给 verifier。

## 约束

- 仅使用可回退的反向提交；不推送远端。

## 角色分工

- 根主线程（默认 orchestrator）：使用最小上下文确定边界、派发、读取文件统计与有界验收收据、处理高风险升级和最终报告；不得修改实现、运行验证或默认读取完整 diff；
- implementation worker：仅当父线程任务明确包含 `role=implementation worker` 时，才可在限定范围内写入、测试和针对性验证；默认不得再派发；
- verifier-release worker：仅当父线程任务明确包含 `role=verifier-release worker` 时，才可执行最终验证、失败修复、记忆收口和任务归档；用户已授权时同时完成 Git 提交和推送。默认不得再派发，可明确授权同一 worker 继续承担。

启用 orchestrator-only policy 时，worker 只能由当前父任务的 `collaboration.spawn_agent` 创建；`create_thread`、独立任务和新会话不是 worker，不计合规派发且不得 fallback。每次派发从配置选择 profile，显式传入 `model`、`reasoning_effort` 和 `fork_turns="none"` 或有限正整数；记录派发 API、父任务、worker ID、请求 profile/model/effort，并在可观测时记录实际模型与 mismatch。实际模型不匹配或使用主模型时不算合规 `created`，除非用户明确批准升级。主线程完成只读审查，不强制独立 reviewer。每个顶层主任务维护累计创建预算和独立的最大并行数；修复、返工与最终验证优先通过 `followup_task` 复用已完成或空闲 worker。worker 生命周期为 `created -> running -> completed -> summarized -> released`，`released` 仅是调度器逻辑释放，不删除或归档 Codex UI 历史。返回主线程的结构化摘要有长度上限，完整日志写临时工作目录。文字说明、`functions.exec`、错误工具路由或无 Host 返回值均为 `not_attempted`；连续错误路由达到纠正上限后仍保持 `not_attempted` 并 `BLOCKED`，不能谎报接口失败或触发 CLI fallback。只有实际 `spawn_agent` 返回错误才是 `request_error`，返回 worker/task 标识或 Host 创建事件才是 `created`。用户要求可见过程时禁止 fallback；主线程不得降级实施或运行验证。顶层任务归档与子智能体物理删除不得混同。

## 计划

- [x] 阅读相关上下文；
- [x] 确认功能提交边界和测试；
- [x] 生成最小反向改动；
- [x] 执行 quick 验证；
- [ ] 执行适用的 full 验证；
- [ ] 对照五类记忆完成收口；
- [ ] 将任务状态设为完成并归档。

## 验证

| 命令或检查 | 状态 | 证据/说明 |
|---|---|---|
| `python3 scripts/verify.py --profile quick` | 通过 | memory check 通过；23 个单元测试通过。 |

## 发现与临时假设

> 未确认的内容只能留在这里或 `.ai-work/`，不得直接进入长期记忆。

- 功能前基线为 `c191999`；反向暂存改动已与该基线逐文件比对。

## 完成摘要

- implementation rollback 与 quick 已完成；verifier 负责最终收口与归档。
