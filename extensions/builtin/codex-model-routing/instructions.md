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

主线程可以维护任务编排元数据、读取 diff 和结果、派发后续工作、作出验收决定，以及在用户已授权时执行 Git 提交与推送。任务归档和最终验证同样属于 worker 工作，不能由主线程代做。

## 必须执行的时序

1. 主线程只读了解需求、接口、当前任务和最小必要上下文，记录目标、边界、风险与验收标准。
2. 主线程把所有会产生写入的实施工作派发给一个 worker。默认只启动一个 worker。
3. worker 在限定范围内修改实现、编写测试并运行最相关验证；失败时由 worker 修复并重跑。
4. 主线程只读审查 worker 的 diff、接口变化、测试输出和风险。发现问题时派发给原 worker 或新的修复 worker，不自行修改。
5. 主线程已经完成只读审查；不要强制独立 reviewer。
6. 主线程派发 `role=verifier-release worker` 的 worker 执行最终适用验证、处理验证失败、更新任务收口与归档；也可明确授权同一 worker 继续承担。主线程只接收证据并验收。
7. 验收通过后，主线程可执行 Git 提交、推送或其他已获授权的发布操作。

只有两个以上子任务修改集互不重叠、接口依赖清晰且并行确实减少总时长时，才并行派发；并行数不得超过配置的 `max_parallel_implementation_agents`。不要为形式拆出会竞争同一文件或重复读取完整上下文的子线程。

## 可见的 Codex Host 派发

在 Codex Desktop 或任何支持原生 multi-agent 的 Host 中，主线程必须实际调用 Host 原生 multi-agent API 创建 worker；Codex Desktop 使用 `spawn_agent`。不得只在文本中计划“应当派发”，也不得把临时 Codex CLI 进程说成与界面可见的原生 worker 相同。派发前选择配置中最低足够的 profile：机械工作使用 `mechanical`，清晰的单模块实施使用 `standard`，跨模块局部设计使用 `complex`，高风险独立审查使用 `critical`。指定模型不可用时，在原生子智能体中选择当前 Host 支持的最低成本 profile。

临时 Codex CLI worker 只在原生 multi-agent 能力不可用，或实际创建原生 worker 失败后，才可作为 fallback。启动前主线程必须在 commentary 中说明原生能力为何不可用或失败、CLI worker 不会显示为独立任务以及用户将无法看到实时进度；Host 支持请求确认时必须先确认。用户明确要求可见子智能体、可感知进度或界面可见过程时，禁止 CLI fallback，原生创建失败即停止并报告 `BLOCKED`。

主线程必须在 commentary 和 Host 可见事件中报告派发、阶段进展、只读审查和验证状态；不得以结束后的总结冒充已经可见的执行过程。仓库测试只验证分发文本、配置迁移与安装入口，不能替代 Host 端到端派发测试。

## Worker 派发模板

```text
角色：implementation worker 或 verifier-release worker
任务目标：一句话说明可验收结果
修改范围：允许读取或修改的文件、模块或符号
不要做：无关重构、依赖升级、Git 发布和范围扩张
已知信息：必要错误、调用关系、决定和失败证据
验收标准：行为、测试、兼容与文档要求
执行要求：
- implementation worker：仅在父线程任务明确写明 `role=implementation worker` 时，完成限定写入、必要测试和最相关验证；失败自行修复并重跑；不得派发子线程。
- verifier-release worker：仅在父线程任务明确写明 `role=verifier-release worker` 时，运行适用最终验证，修复失败，更新任务收口并归档；不得派发子线程。
返回格式：完成内容、修改文件、验证结果、已知风险、待确认事项。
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
- `worker_progress_reporting: "required"`：主线程在 commentary 中报告派发、进展、审查和验证；
- `default_implementation_agents: 1`：默认一个实施 worker；
- `max_parallel_implementation_agents: 2`：确实独立时最多两个并行 worker。

不得配置、恢复或解释任何 `direct` 路径、文件数/模块数阈值，或主线程的验证/降级实施路径。
