# Codex Orchestrator-Only 调度与模型成本路由

## 目标与边界

本扩展把根主线程默认限定为编排者：分析需求、确定范围和验收标准、拆分、派发、只读审查、验收与 Git 发布，并可维护任务编排元数据。它不得修改产品、框架、文档、配置或测试实现，也不得运行格式化、构建、测试、验证或失败修复。只有父线程任务明确包含 `role=implementation worker` 或 `role=verifier-release worker` 时，对应 worker 才可在限定范围内写入和验证；worker 默认不得再派发，避免递归委派。

这是仓库分发的强约束，不是运行时编排服务。它不能自行调用 Codex Host API，也不能用 Python 单测证明 Host 真的创建了子线程。真实派发必须由当前 Host 的子线程 API 执行，并以 Host 事件、任务记录或可观察的子线程结果作为证据。

用户指令、系统限制和安全边界始终优先。若 Host 没有可用的子线程能力，主线程必须停止并报告 `BLOCKED`，说明所缺能力；不得直接实施、直接运行测试或以“降级”为由绕过本策略。

## 不可委派给主线程的工作

主线程不得执行以下实际工作：

- 修改、创建、删除或格式化产品、框架、文档、配置、测试或任务实现文件；
- 编写或修复代码、测试、迁移、构建配置或文档内容；
- 运行构建、格式化、静态检查、测试、验证或为失败进行修复；
- 先自行实现或验证，再创建只复述结果的子线程。

主线程可以维护任务编排元数据、读取文件统计和有界验收收据、派发后续工作并作出验收决定。默认不得读取完整 diff、完整搜索输出或测试日志；只有风险触发或收据冲突时才定点读取 worker 标出的代码片段。任务归档和最终验证属于 worker 工作；用户已授权 Git 发布时，verifier-release worker 同时完成提交和推送，避免高成本主线程为机械发布继续占用上下文。

## 高成本主线程最小化

根主线程默认只读取项目入口、当前任务和调度配置，不运行 `context.py`，不默认加载 README、完整协议、业务记忆或历史 Decision。它把用户需求、范围、约束和验收标准组成最小任务信封；implementation worker 负责上下文检索、代码分析、实施和针对性验证。

主线程默认只接收 `git diff --stat` 级别的文件统计和不超过 `worker_summary_max_chars` 的结构化验收收据。完整 diff、搜索结果、构建和测试日志由 worker 消化并写入临时目录。收据必须包含 tree/commit 标识、文件列表、行为变化、风险代码位置、验证命令与结果、未解决项和日志路径。只有存在配置中的高成本升级触发项时，才允许 Sol 或其他高成本模型定点处理歧义、决策或关键代码片段。

## 必须执行的时序

1. 主线程只读了解需求、接口、当前任务和最小必要上下文，记录目标、边界、风险与验收标准。
2. 主线程把所有会产生写入的实施工作派发给一个 worker。默认只启动一个 worker；派发前先检查当前顶层主任务的 worker 台账并优先复用。
3. worker 在限定范围内修改实现、编写测试并运行最相关验证；失败时由 worker 修复并重跑。
4. worker 返回有界验收收据。普通风险任务由同一 worker 自查并继续验证；中风险任务派发独立低成本 reviewer；只有命中高成本升级触发项时主线程才定点读取风险片段或升级模型。
5. 修复、返工和最终验证优先通过 `followup_task` 复用原 worker。若 Host 没有成功发出真实 `followup_task`，但 `spawn_agent` 能力可用、创建预算和并发槽位允许，可新建同 profile 的原生 worker继续；这不是 CLI 或独立任务 fallback。
6. verifier-release worker 复用与当前 tree、验证配置摘要完全一致的验证收据，避免重复 quick/full；tree 或验证配置变化后收据立即失效。它负责失败修复、最终验证、任务收口与归档。
7. 用户已授权 Git 发布时，verifier-release worker 完成提交、推送和远端引用核对；主线程只接收最终收据并报告。

只有两个以上子任务修改集互不重叠、接口依赖清晰且并行确实减少总时长时，才并行派发；同时运行数不得超过 `max_parallel_implementation_agents`。该并行上限独立于 `native_worker_creation_budget_per_task`：前者限制瞬时并发，后者限制一个顶层主任务从开始到结束累计成功创建的原生 worker 数。不要为形式拆出会竞争同一文件或重复读取完整上下文的子线程。

## 创建预算、复用与生命周期

每个顶层主任务累计创建预算默认为 4，并维护一份 worker 台账，至少记录 worker/task 标识、当前状态、累计创建数、当前任务、摘要位置和完整日志位置。`spawn_agent` 成功返回 `created` 时才消耗一个名额，请求错误和错误路由不消耗创建预算。预算不会因 worker 完成或逻辑释放而返还，也不会被子任务、返工轮次或角色切换重置。

每次准备派发时按以下顺序选择：

1. 修复和返工优先 `followup_task` 给产生该实现的原 worker；
2. 其他后续工作优先复用已完成、已摘要、逻辑释放或 Host 明确显示为空闲且能力匹配的 worker；
3. 只有没有合适的可复用 worker、并发槽位允许且累计创建预算尚未用尽时，才调用 `spawn_agent`；
4. 需要新 worker 却已耗尽预算时保持现状并报告 `BLOCKED`，说明复用不可行的具体原因，不得无理由新建或转入 CLI fallback。

worker 首次创建采用 `created -> running -> completed -> summarized -> released` 生命周期。`completed` 表示工作停止且结果可收集；`summarized` 表示有界结构化摘要已经返回主线程；`released` 只表示调度器解除活跃占用和所有权，可再次通过 `followup_task` 取得并进入新的 `running -> completed -> summarized -> released` 工作周期。`released` 不删除、不归档 Codex UI 中的 worker 或历史，也不返还累计创建预算。当前 Host 没有删除或归档原生子智能体的 API 时，必须把这一能力边界记入任务结果；顶层任务的 `archive_task.py` 归档与子智能体的物理删除是不同操作，不得混同或声称后者已发生。

## 可见的 Codex Host 派发

在 Codex Desktop 或任何支持原生 multi-agent 的 Host 中，worker 只能由当前父任务实际调用 Host 原生 multi-agent API 创建；Codex Desktop 必须使用 `collaboration.spawn_agent`。`create_thread`、独立任务或新会话属于用户拥有的并列任务，不是当前任务的 worker，不计为合规派发，绝不得作为原生 worker 的 fallback。不得只在文本中计划“应当派发”，也不得把临时 Codex CLI 进程说成与界面可见的原生 worker 相同。

派发前从启用配置选择最低足够的 profile：机械工作使用 `mechanical`，清晰的单模块实施使用 `standard`，跨模块局部设计使用 `complex`，高风险独立审查使用 `critical`。每次 `spawn_agent` 必须显式传入所选 profile 的 `model` 和 `reasoning_effort`；不得省略参数而继承主线程模型。为使这种显式低成本路由可用，`fork_turns` 必须为 `none` 或有限正整数，禁止 `all` 或完整继承路径。指定模型不可用时，只能选择当前 Host 支持的最低成本 profile；不得静默升级到主模型。

派发台账必须记录 `dispatch_api`、`parent_task`、`worker_id`、`requested_profile`、`requested_model`、`requested_reasoning_effort`、`actual_model` 和 `model_mismatch_status`。`actual_model` 仅在 Host 可观测时记录；不可观测时必须明确为不可观测，并至少保留真实请求参数作为证据，绝不得伪造实际模型。Host 可观测到实际模型不匹配、或 worker 使用主模型时，该 worker 不算合规 `created`，停止并报告 `BLOCKED`，除非用户明确批准该次模型升级。

### 派发状态机与证据门槛

每个待派发 worker 必须维护以下状态，并在 commentary 记录状态转换和真实返回：

1. `not_attempted`：尚未成功发出原生 `spawn_agent` 工具调用。文字说明、`functions.exec`、其他错误工具调用、工具选择/路由错误或没有 Host 返回值都属于此状态，不是接口失败。必须纠正工具选择后重试原生调用，绝不得因此触发 CLI fallback。
2. `request_error`：实际 `spawn_agent` 调用已经发出，且 Host 返回明确错误。记录每次调用的真实错误类别和摘要；参数或 schema 错误应修正参数后重试，能力不可用或服务端错误才可进入 fallback 判定。
3. `created`：实际 `collaboration.spawn_agent` 返回当前父任务的 worker/task 标识，或 Host 提供可观察的 worker 创建事件，且请求参数已显式包含启用 profile 的 `model` 和 `reasoning_effort`、`fork_turns` 为 `none` 或有限正整数，并且没有可观测的模型不匹配。只有这些证据才可声明合规原生 worker 已创建；随后继续报告可见进展和最终结果。

同一原生派发最多尝试两次。第一次若是参数/schema 错误，修正后再调用一次；第二次仍返回明确错误时，才按错误类别判定能力不可用、服务端失败或 `BLOCKED`。不得把“没有发出工具调用”计入尝试次数或伪造 `request_error`。若 Host 不提供 `spawn_agent`，可将该能力缺失记录为明确的不可用证据。

错误路由纠正次数与真实原生调用次数分别计数。连续发生文字说明、`functions.exec`、错误工具命名或其他未实际发出目标工具的路由错误时，每次仍保持 `not_attempted`，不得谎报为 Host 接口失败。目标是 `spawn_agent` 且达到纠正上限时停止并 `BLOCKED`。目标是复用 `followup_task` 且达到纠正上限时，只把复用路径标记为不可用；若原生 `spawn_agent` 能力已有成功证据、预算和并发允许，则可新建同 profile worker，否则 `BLOCKED`。任何情况都不得因此进入 CLI、`create_thread` 或主线程实施 fallback。

临时 Codex CLI worker 只在原生 multi-agent 能力有明确不可用证据，或两次以内的真实原生调用最终处于 `request_error` 且错误属于能力不可用或服务端错误后，才可作为 fallback。启动前主线程必须在 commentary 中说明真实失败证据、CLI worker 不会显示为独立任务以及用户将无法看到实时进度；Host 支持请求确认时必须先确认。用户明确要求可见子智能体、可感知进度或界面可见过程时，禁止 CLI fallback，`request_error` 后即停止并报告 `BLOCKED`。

进度通道按 `worker_progress_fallback_order` 固定选择：`host_lifecycle`（Host 生命周期事件，零 root Token）→ `worker_direct`（仅 Host 能直接转发且不会唤醒 root）→ `silent`。Host 能力未知或直转需要 root 参与时必须选择 `silent`。root 不得轮询、转述或生成中间进度；只在 worker 完成收据到达后恢复，执行既有审核和最终报告。仓库测试只验证分发文本、配置迁移与安装入口，不能替代 Host 端到端派发、Token 计量或唤醒行为证明。

## 有界返回与日志

worker 返回主线程的内容不得超过 `worker_summary_max_chars`，并使用固定字段：`status`、`completed`、`files_changed`、`verification`、`risks`、`next_action`、`log_path`。只返回验收需要的结论、命令与通过/失败状态，不粘贴完整 diff、测试逐行输出或探索记录。完整日志写入 `worker_log_directory`：基座源码工作树默认为 `.ai-work/workers/`，v2 下游项目默认为 `.ai/work/workers/`；两者都是临时目录，不进入长期记忆或提交。主线程需要细节时按 `log_path` 定点读取，不要求 worker 重发全部上下文。

验收收据还必须包含 `tree_or_commit`、`behavior_changes` 和 `risk_hunks`。验证记录包含验证配置摘要；仅当 tree/commit 与验证配置摘要都未变化时才可复用。主线程不得为“确认一下”重复读取完整 diff 或重跑验证。

## Worker 派发模板

```text
角色：implementation worker 或 verifier-release worker
任务目标：一句话说明可验收结果
修改范围：允许读取或修改的文件、模块或符号
不要做：无关重构、依赖升级和范围扩张；implementation worker 不做 Git 发布
已知信息：必要错误、调用关系、决定和失败证据
验收标准：行为、测试、兼容与文档要求
执行要求：
- implementation worker：仅在父线程任务明确写明 `role=implementation worker` 时，完成限定写入、必要测试和最相关验证；失败自行修复并重跑；不得派发子线程。
- verifier-release worker：仅在父线程任务明确写明 `role=verifier-release worker` 时，运行适用最终验证，修复失败，更新任务收口并归档；用户已授权时完成 Git 提交、推送和远端核对；不得派发子线程。
返回格式：不超过配置上限的结构化摘要，包含 status、tree_or_commit、completed、files_changed、behavior_changes、risk_hunks、verification、risks、next_action、log_path；完整日志仅写临时工作目录。
```

## 配置契约

从 `extensions.settings.codex-model-routing.policy` 读取：

- `orchestrator_only: true`：主线程仅编排与审查；
- `delegate_all_mutations: true`：所有写入派发给 worker；
- `delegate_all_verification: true`：所有验证和失败修复派发给 worker；
- `unavailable_behavior: "block"`：无子线程能力时停止；
- `native_worker_strategy: "prefer"`：优先使用 Host 界面可见的原生 multi-agent worker；
- `cli_worker_fallback: "notify_and_confirm"`：仅原生能力不可用或创建失败时可使用 CLI worker，并先告知影响、可请求时确认；
- `require_native_when_user_requests_visibility: true`：用户要求可见过程时禁止 CLI fallback；
- `worker_progress_reporting: "host_lifecycle_zero_token_preferred"`：优先 Host 生命周期事件，不生成 root 中间文本；
- `worker_progress_fallback_order: ["host_lifecycle", "worker_direct", "silent"]`：仅在不唤醒 root 时允许 worker 直转，否则静默；
- `worker_progress_root_wakeup: "completion_only"`：root 仅在完成收据到达后恢复；
- `native_worker_dispatch_api: "collaboration.spawn_agent"`：当前父任务创建 worker 的唯一合规 API；
- `independent_thread_worker_fallback: "forbidden"`：`create_thread`、独立任务和新会话不是 worker，不能作为 fallback；
- `require_explicit_worker_profile: true`：每次派发先选择启用配置中的 profile；
- `require_explicit_worker_model_and_reasoning_effort: true`：`spawn_agent` 必须显式传入 profile 的模型和推理强度；
- `worker_fork_turns: "none_or_positive_integer"`：禁止 `all`/完整上下文继承，以支持显式低成本模型；
- `dispatch_evidence_fields`：台账必须记录派发 API、父任务、worker ID、请求 profile/model/effort、实际模型和不匹配状态；实际模型不可观测时保留请求参数证据；
- `model_mismatch_behavior: "block_unless_user_approved_upgrade"`：实际模型不匹配或使用主模型时不算合规 `created`，除非用户明确批准升级；
- `orchestrator_context_mode: "minimal"`：根线程只读取入口、当前任务和调度设置；
- `orchestrator_diff_mode: "stat_receipt_and_risk_hunks"`：根线程默认只读统计、收据和风险片段；
- `review_strategy: "risk_tiered"`：普通任务同 worker 验证，中风险独立低成本审查，高风险才升级；
- `verification_reuse: "same_tree_and_verification_config"`：tree 和验证配置未变化时复用验证收据；
- `authorized_release_worker_git_publish: true`：用户授权后由 release worker 完成 Git 发布；
- `followup_route_failure_behavior: "spawn_native_within_budget"`：复用路由不可用时允许预算内新建同 profile 原生 worker；
- `high_cost_escalation_triggers`：允许高成本模型介入的客观风险条件；
- `native_dispatch_states: ["not_attempted", "request_error", "created"]`：原生派发的唯一状态与证据门槛；
- `native_dispatch_max_attempts: 2`：同一原生派发最多两次真实 `spawn_agent` 调用；
- `native_tool_route_correction_max_attempts: 2`：连续错误路由的纠正上限；`spawn_agent` 达到后 `BLOCKED`，`followup_task` 达到后可按预算新建同 profile 原生 worker；
- `native_worker_creation_budget_per_task: 4`：每个顶层主任务累计成功创建的原生 worker 上限，不因释放而返还；
- `worker_reuse_strategy: "followup_first"`：修复、返工和后续角色优先使用 `followup_task` 复用已有 worker；
- `worker_lifecycle_states: ["created", "running", "completed", "summarized", "released"]`：worker 的调度生命周期；
- `worker_summary_max_chars: 2000`：worker 返回主线程的结构化验收收据长度上限；
- `worker_log_directory`：完整 worker 日志所在的临时目录；
- `default_implementation_agents: 1`：默认一个实施 worker；
- `max_parallel_implementation_agents: 2`：确实独立时最多两个并行 worker。

不得配置、恢复或解释任何 `direct` 路径、文件数/模块数阈值，或主线程的验证/降级实施路径。
