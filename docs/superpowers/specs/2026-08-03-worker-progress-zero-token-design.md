# Worker 进度零 Token 优先设计

## 目标

让 worker 执行期间的用户可见进度优先由 Codex Host 生命周期事件提供，不消耗根主线程模型 Token。Host 无法直接显示时，允许 Host 直接转发 worker 生成的短进度；若该转发会唤醒根主线程，则禁止中间输出，根主线程只在 worker 完成后恢复，进行既有验收和最终报告。

## 已确认约束

- 适用于 `codex-model-routing` 的 orchestrator-only 策略。
- 保留原生 `collaboration.spawn_agent`、显式低成本 profile、派发证据、创建预算、生命周期和有界完成收据。
- 根主线程不得轮询 worker、转述 worker 进度或生成中间进度文案。
- worker 执行期间，不以“满足可见过程”为由唤醒根主线程。
- Host 生命周期事件是唯一可达的零模型 Token 进度路径；仓库规则不能伪造或单测证明 Host 端事件实际发生。
- 本变更只调整进度报告契约，不改变 CLI fallback、可见性请求、模型不匹配阻断或完成后的主线程验收责任。

## 方案选择

1. **推荐：Host 生命周期事件优先。** Host 直接显示 `created`、`running`、`completed` 等原生 worker 事件。根主线程不生成任何中间文本，模型成本为 0。
2. **次选：Host 直接转发 worker 短消息。** 仅当 Host 可将消息交给用户而不恢复根主线程时启用；文本成本归 worker，且必须短小、阶段化、非日志化。
3. **安全降级：静默执行。** 无法证明转发不会唤醒根主线程时，禁止中间消息。Host 仍可显示其已有生命周期 UI；否则用户只收到最终完成结果。

选择顺序固定为 1 → 2 → 3。禁止把根主线程 commentary 作为第 2 或第 3 路径的替代品。

## 运行时契约

### Host 能力判定

Host 在 worker 创建时确定本轮进度通道：

| 条件 | 通道 | Token 归属 | 根主线程状态 |
| --- | --- | --- | --- |
| 可展示原生生命周期 | `host_lifecycle` | 0 | 不唤醒 |
| 可直接转发 worker 消息，且不恢复根主线程 | `worker_direct` | worker | 不唤醒 |
| 其他全部情形 | `silent` | 0 | 不唤醒 |

能力未知视为 `silent`，不得推断 `worker_direct`。通道是单个 worker 工作周期的不可变选择；发生错误时可停止显示中间进度，但不得切回根主线程生成文本。

### 可见事件和消息

- `host_lifecycle`：Host 可显示创建、运行、完成、失败等真实 UI 事件。事件内容由 Host 提供，不要求 worker 生成进度文案。
- `worker_direct`：worker 最多发送有限、简短的阶段消息，例如“上下文已读取”“实现与验证中”。不得粘贴命令输出、diff、机密或完成收据。Host 必须直接交付给用户，不能先请求根主线程解释或改写。
- `silent`：worker 不发送用户可见中间消息；完整日志仍写 `.ai-work/workers/`。这不是失败，也不改变 worker 生命周期。

所有路径在 worker 结束时都转入既有 `completed -> summarized`：Host 只在完成结果到达后恢复根主线程。根主线程读取不超过上限的结构化收据，进行既有风险判断、审核、收口和最终报告；不回填、补发或汇总先前进度。

## 配置与分发文本

实现将把当前笼统的 `worker_progress_reporting: "required"` 替换为以下声明式、可安装的进度策略：

```json
{
  "worker_progress_reporting": "host_lifecycle_zero_token_preferred",
  "worker_progress_fallback_order": ["host_lifecycle", "worker_direct", "silent"],
  "worker_progress_root_wakeup": "completion_only"
}
```

字段语义：

- `host_lifecycle` 为首选且零 Token；
- `worker_direct` 仅在不唤醒 root 时允许；
- 能力未知或需 root 参与时为 `silent`；
- root 只接收完成收据；
- 禁止 root polling、relay、intermediate commentary generation。

安装迁移依照现有 JSON 迁移模式：旧的 `worker_progress_reporting: "required"` 升级为这三个默认键；已经指定非默认 `worker_progress_reporting` 的下游项目保留该值，并只补齐缺失的新键。下游自定义 profile、预算和其他 policy 键必须保持不变。

扩展指令、README、架构/决策说明和 worker 派发模板将同步改为此优先级。文档明确 Host 行为边界：仓库只能分发该契约，不能创建事件、识别 Token 消耗或保证不唤醒根主线程。

## 错误、兼容与边界

- Worker 创建失败、模型不匹配、Host 不支持原生 worker、用户要求可见过程时的 fallback 规则保持原样；本设计不把静默进度视为绕过 `BLOCKED` 的权限。
- `silent` 仅抑制执行中的进度，不抑制 worker 的最终有界收据或根主线程最终报告。
- Worker 仍可写完整临时日志；根主线程仍不得因想获得进度而轮询或读取这些日志。
- 真实 Host 行为只能通过 Host 事件/集成验证确认。仓库单测只验证 policy、安装迁移和分发文本。

## 验收标准

1. 新安装项目默认采用“Host 生命周期 → worker 直转 → 静默”的策略，并保留所有既有原生派发约束。
2. 更新安装能补齐新默认，且不覆盖下游自定义进度策略或自定义 profile/预算。
3. 分发说明明确：中间进度不唤醒根主线程；不能保证这一点时静默；完成后才恢复根主线程。
4. 回归测试覆盖默认配置、迁移保留和关键文案；不把 Python 单测当作 Host 运行时证明。
5. worker 完成收据和最终根主线程验收流程未被删改或扩大。

## 非目标

- 不开发或模拟 Codex Host 生命周期 UI。
- 不实现跨 Host 的 Token 计费测量。
- 不增加轮询、消息队列、常驻编排服务或新的 worker 创建路径。
- 不更改 worker 生命周期、创建预算、CLI fallback 或 Git 发布授权。

## 自检

- Placeholder：无 `TBD`、`TODO` 或待补写需求。
- 一致性：三层降级均不唤醒根主线程；最终收据仍会唤醒根主线程，和“中间阶段静默”不冲突。
- 范围：限于分发契约、配置迁移、文档与回归测试；Host 实现明确排除。
- 歧义处理：能力未知一律 `silent`；“直接转发”定义为不调用根主线程。
