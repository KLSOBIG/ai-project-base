# 多智能体低开销任务循环重设计

## 1. 结论与边界

本规格定义下一版“任务循环”行为，不实现它。目标是：根主流程保持 Sol 级最小化；一个 Terra 协调器在单次派发内完成预检、任务循环和局部收口；必要时只增加一名同时检查规格与质量的 reviewer；修复永远回到原 implementer；最后仅一次全局 verifier/release。根主流程不得编码、读完整 diff、运行测试或验证。

流程采用 Superpowers 已证实的六类机制，但只保留适合本仓库的部分：按触发加载、设计/计划门禁、任务级可验证步骤、测试先行与调试闭环、独立规格加质量审查、完成前验证。它不复制其每任务新 worktree/新 worker，也不复制 gstack 的命令集合、浏览器副作用或英文流程。

本规格不引入运行时价格、Token 计费或报价模块；成本只以可采集的上下文和轮次指标治理。

## 2. 证据基线与问题重整

BENCH-001 是唯一可比较的本地样本：框架强制入口集为 32,063 B / 16,960 字符，`context.py` 包为 29,330 B / 14,756 字符，运行 0.22 s；quick 与 full 分别 0.23 s、0.22 s；同一一行缺陷的直接单测为 0.08 s。框架生命周期命令为 8 条，最少有创建、实现收据、最终验证收据三次跨 agent 往返。没有 API Token 计数、模型执行时间或 Host 派发延迟，字节除以四仅是粗略估算，不可当作 Token 实测或性能承诺。

根因实验还确认：旧 fresh-template 的 quick/full 仅执行 `memory_check.py`，即使项目单测失败也会通过；当前基座配置已经加入 `unittest discover`，但安装迁移与新项目 E2E 尚须锁定此契约。配置能证明请求 profile 映射，不能证明 Host 实际模型；真实模型只能来自 Host 事件或收据。五个强制入口均为中文主导；四份以上文档重复根主线程、派发、显式模型和收据规则。

因此需求改写为四项可验证结果：

1. 根主流程的常规输入只含用户需求、`tasks/current.md`、调度设置和不超过上限的回执；其余上下文由 Terra 协调器按需加载。
2. 每个写入任务都产出文件化 `brief`、`review package` 与 `receipt`，且能按 tree 与验证配置判定是否可复用。
3. 每个修复循环同时包含目标项目单测和项目 quick/full，不能只以记忆检查宣称通过。
4. 请求模型、实际模型可观测性和不匹配状态始终可审计；不可观测不是通过证据。

## 3. 非目标

- 不把模型选择、Token、成本或 Host 调度做成运行时服务。
- 不承诺特定 API Token、Host 延迟或模型执行时长。
- 不将 `create_thread`、新会话或 CLI 伪装成当前父任务原生 worker。
- 不要求小修复使用 worktree、多名并行 worker、浏览器 QA 或 Sol 审查。
- 不在本次设计中改变公共 API、生产数据、权限或发布策略。

## 4. 架构、角色与文件化数据流

| 角色 | 允许工作 | 禁止工作 | 默认模型 |
|---|---|---|---|
| Sol 根主流程 | 最小边界、一次派发、读取统计和有界收据、最终报告 | 编码、测试、验证、读完整 diff | Sol；不得作为 worker 继承给下游 |
| Terra 协调器 | 预检、按需上下文、拆分 task loop、创建/复用 worker、收集包与回执 | 产品写入、替 implementer 修复、最终全局验证 | `complex` / `gpt-5.6-terra` / `medium` |
| Terra implementer | 任务范围内 TDD、实现、局部验证、记录包、按 reviewer 意见修复 | 派发子 agent、发布、范围外重构 | `standard`，复杂局部设计才 `complex` |
| Terra reviewer | 同一轮同时核对 brief/验收与代码质量/测试证据，给出可执行结论 | 直接改实现、与 implementer 竞争修复 | `standard`；命中高风险才升级 |
| Terra verifier/release | 最终一次全局验证、复用有效收据、失败回派原 implementer、任务收口、获授权时发布 | 绕过失败、重复无效验证、任意扩张范围 | `standard`；高风险条件才 `critical` |

所有持久化交换文件均在临时工作目录（源码仓库为 `.ai-work/agent-loop/<task-id>/`，下游为 `.ai/work/agent-loop/<task-id>/`）：

```text
用户需求
  -> root-envelope.md（Sol，最小范围和验收）
  -> brief.md（协调器，任务、风险、上下文预算）
  -> implementer 的 change-set + verification.json
  -> review-package.md（变更摘要、风险片段、测试证据）
  -> review.md（通过 / 退回及精确理由）
  -> receipt.json（tree、配置摘要、模型证据、结论）
  -> verifier/release 最终 receipt
  -> 根主流程仅读取 stat + 最终有界 receipt
```

文件必须有任务 ID、创建者、UTC 时间、Git tree/commit（无 Git 时为工作树指纹）、输入摘要版本和状态。`brief` 定义目标、包含/不含、验收、最多必要文件、测试命令和风险；`review package` 只含文件统计、行为变化、风险 hunk、测试结果和对 brief 的追踪表；`receipt` 固定包含 `status`、`tree_or_commit`、`completed`、`files_changed`、`behavior_changes`、`risk_hunks`、`verification`、`risks`、`next_action`、`log_path`，长度不超过 2000 字符。完整日志不提交。

## 5. 状态机与快速路径

```text
已接收 -> 预检 -> 已派发协调器 -> 任务循环中
任务循环中 -> 已实现 -> 已审查 ->（通过）下一任务或全局验证
已审查 ->（退回）原 implementer 修复 -> 已实现
全局验证 ->（通过）已交付
全局验证 ->（失败）原 implementer 修复 -> 已审查
任一状态 -> BLOCKED（缺少原生能力、模型不匹配、需求/证据无法满足）
```

预检只在协调器内做一次：读取任务、路由配置和被 brief 点名的文件；检查是否已有同 tree 加同验证配置的有效 receipt；确认可用 profile、累计创建预算、原生 API 及用户是否要求可见过程。根主流程只做一次 `collaboration.spawn_agent` 给协调器，显式给出 `model`、`reasoning_effort` 和有限 `fork_turns`。

协调器按任务循环处理互相依赖的最小变更单元：写 brief，派发或复用 implementer，取得变更与局部验证，按风险决定是否派 reviewer，失败一律 `followup_task` 给原 implementer。只有 followup 没有成功实际发出、原生 spawn 已有能力证据、预算未耗尽且并发槽可用时，才新建同 profile worker。仅两个以上变更集无重叠、接口清晰且并行可减少总时长时并行；否则串行避免重复上下文。

普通风险由 implementer 自查后进入最终验证；中风险或涉及多文件行为/测试边界时使用一个 reviewer，同时判定“是否符合 brief”与“质量、回归、测试证据是否足够”，避免两轮审查。仅需求歧义、公共 API/架构、安全支付生产数据、并发一致性、reviewer 冲突、关键行为缺少测试证据时允许 Sol 定点审查；审查范围仅限争议和 risk hunk。

## 6. 模型路由、可观测性与预算

每次原生派发均记录如下字段，未填字段即不可验收：`dispatch_api`、`parent_task`、`worker_id`、`requested_profile`、`requested_model`、`requested_reasoning_effort`、`actual_model`、`model_mismatch_status`、`fork_turns`、`dispatch_state`。请求 profile 从配置选择最低充分档；禁止 `all` 继承和隐式主模型。

`actual_model` 只有 Host 返回时才填写实际值；否则为“不可观测”，`model_mismatch_status` 为“不可判定（请求参数已记录）”。实际模型不匹配或为根主模型时为 `BLOCKED`，除非用户对该次升级明确授权。派发状态只能是 `not_attempted`、`request_error`、`created`；同一原生派发最多两次真实调用，错误路由不计入调用。用户要求可见过程时禁用 CLI fallback。

上下文预算以字符和文件数管理、不是 Token 计费：根主流程不得加载 README、完整协议、完整 diff、搜索结果或日志；协调器先读 root envelope、当前任务、路由设置、brief 指向文件和现有 receipt，再按不足补读。每份 brief 记录“已读文件、字符数、为何必要、上限、超限批准者”；默认目标是相对 BENCH-001 的 29,330 B bundle 至少减少 50%，即不高于 14,665 B；超过时必须列出不可省略文件和风险，不可静默扩大。该阈值是后续样本验收目标，不是本次实测。

## 7. 中文强制约束

所有人读文本、提示模板、任务状态、brief/review/receipt 的说明字段、失败原因、验收报告和新项目 E2E fixture 必须使用简体中文。允许且必须原样保留 API 名称、命令、文件路径、Git tree、JSON 键、固定状态值（如 `BLOCKED`、`created`）和模型 ID。机器可解析字段用稳定英文键，中文说明另存 `message_zh`；禁止用英文自由文本替代它。验证扫描应检查所有新建人读文本含中文，并对固定常量白名单排除。

## 8. 验证、修复模板与新项目 E2E

每个 implementer 的修复模板必须按顺序执行：

1. 在目标项目新增或定位能失败的最小单测；运行该单测并保存失败证据。
2. 做最小实现；重跑同一单测并保存通过证据。
3. 运行项目配置声明的 quick；运行 full（若项目配置区分二者）；记录命令、退出码、tree 和验证配置摘要。
4. 任一失败由原 implementer 修复并从失败命令重跑；不得以 `memory_check.py` 通过替代目标单测。
5. reviewer 对照 brief 和上述四类证据；verifier 只复用同 tree 且同验证配置摘要的 receipt，否则运行一次全局验证。

新项目 E2E 使用临时目录：`adopt.py --with-ci` 创建项目；加入一个必失败的 `unittest`；断言 quick 与 full 都失败且输出该测试命令；修复为通过后断言 quick/full 均通过；再检查根流程只创建协调器、协调器记录完整 dispatch 台账、receipt 与 tree/config 绑定、中文字段存在。Host E2E 另行在支持原生 worker 的环境跑，断言 `spawn_agent` 事件、显式模型/推理/有限 fork、可观测时的实际模型；本地 Python E2E 不得伪造这项通过。

## 9. 失败策略

| 条件 | 必须动作 | 禁止动作 |
|---|---|---|
| 缺少原生 worker 能力 | `BLOCKED`，写明能力缺口 | 根主流程自行实施或验证 |
| `spawn_agent` 明确错误 | 修正参数后最多再试一次；按真实错误记录 | 把未调用工具说成接口错误 |
| followup 不可用 | 有能力/预算/槽位时新建同 profile 原生 worker | 转 CLI 或独立任务冒充 worker |
| 单测、quick 或 full 失败 | 原 implementer 修复并重跑失败命令 | reviewer 或根主流程直接修复 |
| receipt/tree/config 不一致 | 使收据失效，重新验证 | 复用陈旧通过结果 |
| 实际模型不匹配 | `BLOCKED`，等待用户授权升级 | 静默接受或改写证据 |
| 需求、接口或安全风险升级 | 只将争议片段升级 Sol | 把整个任务上下文升级给 Sol |

## 10. 兼容与迁移

先保持现有 `codex-model-routing` policy 和 profile 名称兼容；新增循环文件、schema、中文字段和 E2E fixture，旧 receipt 缺少新字段时一律不可复用而非猜测补全。安装器迁移必须保留用户自定义 profile、未知 policy 键和自定义验证命令；只补充缺失的单测命令与新默认字段。老项目若没有可发现的测试命令，迁移报告“需项目确认”，不猜测语言或框架；确认前 quick/full 不可标记为测试覆盖充分。采用一次版本化迁移，提供 dry-run、变更清单、幂等重跑和回滚说明；本规格不执行迁移。

## 11. 量化验收标准

实现后至少在三种样本任务（单文件缺陷、跨文件局部功能、失败修复）重复测量，并分别报告中位数和逐次原始数据：

| 指标 | 门槛 | 证据 |
|---|---|---|
| 根主流程写入/验证行为 | 0 次 | Host 事件、收据和变更归属 |
| 根主流程原生首次派发 | 仅 1 次给协调器 | dispatch 台账 |
| 普通风险 reviewer 数 | 0；中风险最多 1 | task loop 台账 |
| 修复执行者 | 100% 为原 implementer 或其 followup 周期 | worker ID 与 review 关联 |
| 强制上下文 bundle | 对 BENCH-001 不高于 14,665 B | context 测量日志 |
| 单测覆盖门禁 | 故意失败项目单测时 quick 与 full 均失败 | 新项目 E2E 日志 |
| 收据可复用性 | tree 与验证配置相同才复用；改变任一项时 100% 失效 | 两组 E2E 断言 |
| 模型证据 | 100% 有请求字段；Host 不可观测时 100% 标“不可观测” | dispatch 台账 |
| 中文约束 | 100% 新增人读流程文案含中文，固定常量除外 | 文案扫描 |

性能只报告本地命令墙钟时间、上下文字节和 Host 事件时间；没有 API 遥测时不得输出“Token 降低百分比”或“模型更快”的结论。任一硬门槛失败即不得将流程标为完成，必须保留失败证据和下一步。

## 12. 规格自审

- 占位符：未发现未完成标记、待填字段或未定义流程阶段。
- 一致性：根主流程始终只一次派发且不实施；协调器负责循环；最终全局验证仅一次；失败回原 implementer，与各章节一致。
- 歧义消除：明确“实际模型不可观测”不等于通过；“默认 50%”是验收目标不是事实；quick/full 均需跑目标项目测试；reviewer 同时审规格与质量。
- 范围：仅规格和任务记录；没有代码、配置、运行时价格、迁移执行、归档或发布。

## 13. 待用户确认

1. 14,665 B 的上下文上限是否作为所有后续任务默认，还是只适用于 BENCH-001 同类小任务。
2. 三类 E2E 样本的具体语言/项目骨架和 Host E2E 的可用 CI 环境。
3. 新循环 schema 的最终目录与版本号；本规格给出临时目录约定，未锁定实现 API。
