# AI Project Base

> **已停用：** 本项目不再作为 Agent 框架或模板使用。自动入口已禁用；原因与恢复限制见 [DEPRECATED.md](DEPRECATED.md)。

## 任务循环基准与 Host E2E

本地基准脚本仅记录上下文字节/字符数、命令墙钟时间和 Host 证据状态：

```bash
python3 scripts/benchmark_agent_loop.py --sample-dir /path/to/project --brief brief.json --output metrics.json
```

Host 派发证据请按 [agent-loop-host-e2e.md](examples/agent-loop-host-e2e.md) 人工或 Host 自动检查；该基座不声称 Token、价格或性能改善。

一个轻量、可复制、与具体模型无关的 AI 项目维护基座。

它把 AI 协议、工具、项目记忆和临时产物集中到业务项目的 `.ai/` 目录，让业务根目录保持清晰。它不是业务运行时依赖，也不是 Agent 编排平台。

> 不要直接在本仓库里开发业务。本仓库是基座的源码和安装源；业务代码应放在独立项目中，再通过 `adopt.py` 接入。

## 环境要求

- Python 3.11+，基座工具仅使用标准库；
- Git，推荐在接入前提交或暂存现有改动；
- 项目自身需要的构建工具。

## 已有项目接入

这是最常见的使用方式。假设：

```text
/path/to/ai-project-base   基座源码仓库
/path/to/my-project       已有业务项目
```

先预览安装操作，不写文件：

```bash
cd /path/to/ai-project-base
python3 scripts/adopt.py /path/to/my-project --dry-run
```

确认后接入：

```bash
python3 scripts/adopt.py /path/to/my-project
```

安装器会：

- 将基座协议和工具安装到 `/path/to/my-project/.ai/base/`；
- 在 `.ai/project/` 创建项目配置、记忆、任务和反馈模板；
- 在 `.gitignore` 中加入 `.ai/work/` 临时目录；
- 保留已有代码、配置、README 和其他业务文件；
- 保留已有 `AGENTS.md`，只追加一个可辨识且幂等的基座入口块。

接入完成后，应当关闭基座仓库，使用编辑器或 Codex 打开业务项目 `/path/to/my-project`。

## 初始化项目记忆

`adopt.py` 只负责可靠地安装结构，不会根据文件名猜测架构或业务规则。首次接入后，需要让 Codex 在业务项目中完成一次语义初始化。

在 Codex 中打开业务项目，然后发送：

```text
初始化当前项目的 AI 项目记忆。

先读取 AGENTS.md 和 .ai/base/protocol/ai-protocol.md，建立初始化任务。
以最小必要范围分析 README、构建清单、依赖配置、源码入口、核心模块、
测试、数据库迁移、CI 和部署配置。

将确认后的当前事实分别写入：
- .ai/project/memory/architecture.md
- .ai/project/memory/business.md
- .ai/project/memory/operations.md

要求：
- 不把猜测写入长期记忆；
- 不逐文件罗列代码；
- 架构记录模块边界、依赖方向、入口和关键数据流；
- 业务记录能够由代码、测试或现有文档证实的规则和不变量；
- 运维记录构建、运行、配置、部署和外部依赖；
- 无法确认的问题写入 .ai/project/tasks/current.md；
- 完成后运行 quick 验证并归档初始化任务。
```

Codex 应优先读取清单、入口、测试和配置，再按调用关系深入相关模块，而不是一次性读取整个仓库。初始化结果包括：

| 内容 | 位置 | 应保存的信息 |
|---|---|---|
| 架构 | `.ai/project/memory/architecture.md` | 模块边界、依赖、入口、数据流和技术约束 |
| 业务 | `.ai/project/memory/business.md` | 已证实的术语、规则、不变量和例外 |
| 运维 | `.ai/project/memory/operations.md` | 构建、配置、运行、部署、监控和外部依赖 |
| 决策 | `.ai/project/memory/decisions/` | 需要长期保留原因和替代关系的 ADR |
| 经验 | `.ai/project/feedback/lessons.md` | 已验证且未来可复用的根因与处理方式 |
| 当前任务 | `.ai/project/tasks/current.md` | 当前目标、计划、验证和待确认问题 |

初始化后验证：

```bash
cd /path/to/my-project
python3 .ai/base/scripts/verify.py --profile quick
```

## 新项目接入

先创建正常的业务项目，再安装基座：

```bash
mkdir -p /path/to/my-project
python3 /path/to/ai-project-base/scripts/adopt.py /path/to/my-project
```

然后在业务项目中创建代码、测试和构建配置。有了可以验证的项目骨架后，再按“初始化项目记忆”流程生成第一版记忆，避免空项目产生无意义的占位描述。

需要同时安装 GitHub Actions 验证工作流时：

```bash
python3 /path/to/ai-project-base/scripts/adopt.py /path/to/my-project --with-ci
```

## 代码实施调度

默认启用的 `codex-model-routing` 扩展采用 orchestrator-only。根主线程默认是 orchestrator，只负责需求分析、范围和计划、拆分、派发、只读审查、验收和 Git 发布，并且只可维护任务编排元数据；不得改产品、框架、文档、配置或测试实现，也不得运行测试、构建或验证。只有父线程任务明确包含 `role=implementation worker` 或 `role=verifier-release worker` 时，该 worker 才获准进行限定写入和验证，且默认不得再派发。

默认启动一个低成本 implementation worker；只有修改集与接口依赖确实独立时才并行，默认最多两个。每个顶层主任务累计最多创建 4 个原生 worker，该创建预算与最大并行数独立，且不会因 worker 完成而返还。修复、返工和最终验证优先通过 `followup_task` 复用原 worker；真实复用路由不可用时可在预算内新建同 profile 原生 worker，不得转用独立任务、CLI 或主模型。

根主线程采用最小上下文：默认只读入口、当前任务、调度设置、文件统计和不超过 2000 字符的验收收据，不读取完整 diff、搜索结果和测试日志。普通任务由 Terra worker 实施并验证，中风险增加独立低成本 reviewer；只有需求歧义、公共接口/架构、安全支付生产数据、并发事务一致性、reviewer 冲突或关键行为缺少测试证据时才允许 Sol 定点介入。验证收据绑定 Git tree 与验证配置，未变化时不重复运行；用户授权后由 verifier-release worker 完成提交和推送。

在 Codex Desktop 或支持原生 multi-agent 的 Host 中，worker 只能由当前父任务实际调用 `collaboration.spawn_agent` 创建。`create_thread`、独立任务或新会话是用户拥有的并列任务，不是 worker，不计为合规派发且不得作为 fallback。用户能在侧边栏或 Host 任务界面看到原生 worker 的创建、进度和结果，主线程还必须在 commentary 中报告派发、阶段进展、审查和验证状态。不要把临时 Codex CLI worker 与原生可见 worker 混为一谈：前者虽然是独立上下文，却只在终端后台运行，通常不会显示为独立任务。

派发前从启用配置选择 profile，并显式指定 `model`、`reasoning_effort` 和 `fork_turns="none"` 或有限正整数。禁止省略模型参数或使用 `all`/完整继承路径，使 worker 沿用主模型。台账至少记录派发 API、父任务、worker ID、请求 profile/model/effort；Host 可观测时还记录实际模型和 mismatch 状态，不可观测时只验证真实请求参数，不能伪造实际模型。实际模型不匹配或使用主模型时不算合规创建，必须 `BLOCKED`，除非用户明确批准升级。

派发状态只能是 `not_attempted`、`request_error` 或 `created`：文字说明、`functions.exec`、错误工具路由或没有 Host 返回值均为 `not_attempted`；只有实际 `spawn_agent` 返回明确错误才是 `request_error`，返回 worker/task 标识或 Host 创建事件才是 `created`。同一派发最多两次真实原生调用。连续未实际发出 `followup_task`/`spawn_agent` 的错误路由达到纠正上限后，仍保持 `not_attempted` 并报告 `BLOCKED`，不能谎报接口失败或触发 CLI fallback。

worker 生命周期为 `created -> running -> completed -> summarized -> released`。其中 `released` 仅解除调度器的活跃占用，不删除或归档 Codex UI 中的任务历史；逻辑释放后的 worker 仍可由 `followup_task` 复用。当前 Host 没有删除/归档原生子智能体 API 时应明确记录边界，不能把 `archive_task.py` 对顶层任务的归档说成子智能体物理删除。worker 只向主线程返回不超过配置上限的结构化摘要，完整日志写入 `.ai/work/workers/`；基座源码仓库对应 `.ai-work/workers/`。

只有原生 multi-agent 能力有明确不可用证据，或两次以内真实调用最终因能力不可用或服务端错误处于 `request_error` 后，临时 CLI worker 才可作为 fallback。启动前必须说明真实失败证据、不可见性和影响；Host 能请求确认时必须先确认。用户明确要求可见子智能体、可感知进度或界面可见过程时，禁止 CLI fallback，真实原生请求失败即报告 `BLOCKED`。Host 无法创建任何子线程时，任务也必须停止，不能降级为主线程实施。基座只分发这种约束和配置，不能自行调用 Codex Host API；是否真正创建子线程应由 Host 事件或子线程结果验证，不能由 Python 单测伪装证明。

策略与模型映射位于 `.ai/project/config.json` 的 `extensions.settings.codex-model-routing`。普通 worker 默认使用 `gpt-5.6-terra + low`；复杂度或风险证据充分时才提高推理强度。

## 日常开发流程

每个任务从业务项目根目录开始。

1. 向 Codex 说明任务；Codex 根据 `AGENTS.md` 读取协议并更新 `.ai/project/tasks/current.md`。
2. 查找最相关上下文，而不是加载全部历史：

   ```bash
   python3 .ai/base/scripts/context.py "实现订单退款幂等"
   ```

3. 主线程派发 implementation worker，完成只读审查后优先用 `followup_task` 让同一 worker 承担 verifier-release；由 worker 执行适用验证：

   ```bash
   python3 .ai/base/scripts/verify.py --profile quick
   python3 .ai/base/scripts/verify.py --profile full --record
   ```

4. 将确认后的架构、业务、决策或经验变化写回 `.ai/project/`。
5. 完成任务并归档：

   ```bash
   python3 .ai/base/scripts/archive_task.py
   ```

临时上下文和验证日志写入 `.ai/work/`，不提交；`--record` 生成的验证摘要写入 `.ai/project/feedback/runs/`。

## 更新基座

拉取或获取新版基座后，从新版基座源码仓库执行：

```bash
python3 /path/to/new-ai-project-base/scripts/adopt.py /path/to/my-project --update
```

更新会覆盖 `.ai/base/`，并向 `.ai/project/config.json` 补充缺失配置。2.3.0 加入预算与复用，2.4.0 加入显式低成本原生派发，2.5.0 加入主线程最小上下文、分级审查、验证收据复用和 release worker 发布。项目自定义模型 profile、worker 数量、并行上限、未知 policy 和非默认策略值都会保留；旧默认摘要上限会迁移到新的 2000 字符。更新不会覆盖项目记忆、任务、反馈、本地扩展或业务文件。

建议先预览：

```bash
python3 /path/to/new-ai-project-base/scripts/adopt.py /path/to/my-project --update --dry-run
```

## 安装后的目录

```text
my-project/
├── AGENTS.md                 AI 根目录入口
├── README.md                 业务项目说明
├── src/                      业务代码，示例
├── tests/                    业务测试，示例
└── .ai/
    ├── base/                 基座拥有，更新时允许覆盖
    │   ├── VERSION
    │   ├── manifest.json
    │   ├── protocol/
    │   ├── scripts/
    │   ├── extensions/
    │   └── templates/
    ├── project/              业务项目拥有，普通更新不覆盖
    │   ├── config.json
    │   ├── memory/
    │   ├── tasks/
    │   ├── feedback/
    │   └── extensions/
    └── work/                 临时产物，Git 忽略
```

| 位置 | 所有者 | 规则 |
|---|---|---|
| `.ai/base/` | AI Project Base | 使用 `--update` 升级，不直接修改 |
| `.ai/project/` | 业务项目 | 保存配置和长期记忆，基座更新不覆盖 |
| `.ai/work/` | 本地执行 | 可随时清理，不提交 |
| 根目录其他文件 | 业务项目 | 基座不管理 |

内置扩展位于 `.ai/base/extensions/builtin/`；项目自定义扩展位于 `.ai/project/extensions/`。扩展通过 `.ai/project/config.json` 显式启用。

## 安全边界

- `managed` 文件只安装到 `.ai/base/`，可以安全覆盖；
- `create_only` 文件只在缺失时创建，已有项目内容默认保留；
- `--dry-run` 不创建、修改或删除文件；
- `--force` 会覆盖 create-only 文件，只用于明确的重建场景；
- 模板源路径和安装目标都限制在对应目录内；
- 生产发布、生产数据、密钥和不可逆外部写操作仍需要人工批准。

## 开发基座本身

本仓库保留展开的源码布局，方便开发、测试和发布；它与业务项目安装后的紧凑布局不同。

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
python3 scripts/verify.py --profile full
```

基座源码仓库设置 `project.template_repository: true`，完成任务后只重置当前任务，不保留模板开发任务档案。长期演进记录在 Git、CHANGELOG、架构文档和 Decision 中。

## 不包含的内容

- Agent 编排平台或常驻插件运行时；
- 数据库、向量数据库或后台摘要服务；
- 自动生产部署；
- 全局 pip/npm 安装要求；
- Git submodule；
- 对特定模型厂商 SDK 的运行时依赖。
