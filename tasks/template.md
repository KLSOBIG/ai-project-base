# 当前任务

## 标识

- ID：TASK-XXX
- 状态：待开始
- 日期：YYYY-MM-DD
- 负责人：AI / Human

## 目标

待填写一个可验收的目标。

## 范围

### 包含

- 待填写。

### 不包含

- 待填写。

## 约束

- 待填写兼容性、安全性、性能或时间约束。

## 角色分工

- 根主线程（默认 orchestrator）：分析、范围与计划、拆分、派发、只读审查、验收、Git 发布和任务编排元数据；不得修改实现或运行验证；
- implementation worker：仅当父线程任务明确包含 `role=implementation worker` 时，才可在限定范围内写入、测试和针对性验证；默认不得再派发；
- verifier-release worker：仅当父线程任务明确包含 `role=verifier-release worker` 时，才可执行最终验证、失败修复、记忆收口和任务归档；默认不得再派发。可明确授权同一 worker 继续承担。

启用 orchestrator-only policy 时，主线程完成只读审查，不强制独立 reviewer。Host 无子线程能力应记录为 `BLOCKED`；主线程不得降级实施或运行验证。

## 计划

- [ ] 阅读相关上下文；
- [ ] 确认现有行为和测试；
- [ ] 实现最小改动；
- [ ] 增加或更新测试；
- [ ] 执行 quick 验证；
- [ ] 执行适用的 full 验证；
- [ ] 对照五类记忆完成收口；
- [ ] 将任务状态设为完成并归档。

## 验证

| 命令或检查 | 状态 | 证据/说明 |
|---|---|---|
| `python3 scripts/verify.py --profile quick` | 未执行 | |

## 发现与临时假设

> 未确认的内容只能留在这里或 `.ai-work/`，不得直接进入长期记忆。

- 暂无。

## 完成摘要

- 待完成后填写。
