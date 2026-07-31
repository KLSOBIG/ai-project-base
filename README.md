# AI Project Base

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

默认启动一个低成本 implementation worker；只有修改集与接口依赖确实独立时才并行，最多两个。主线程负责只读审查，不强制独立 reviewer；最终验证、失败修复、任务收口和归档由 verifier-release worker 完成，也可在父线程任务中明确让同一 worker 继续承担。

在 Codex Desktop 或支持原生 multi-agent 的 Host 中，必须优先使用界面可见的原生 worker。用户能在侧边栏或 Host 任务界面看到创建、进度和结果，主线程还必须在 commentary 中报告派发、阶段进展、审查和验证状态。不要把临时 Codex CLI worker 与原生可见 worker 混为一谈：前者虽然是独立上下文，却只在终端后台运行，通常不会显示为独立任务。

只有原生 multi-agent 能力不可用或实际创建失败后，临时 CLI worker 才可作为 fallback。启动前必须明确说明原因、不可见性和影响；Host 能请求确认时必须先确认。用户明确要求可见子智能体、可感知进度或界面可见过程时，禁止 CLI fallback，原生创建失败即报告 `BLOCKED`。Host 无法创建任何子线程时，任务也必须停止，不能降级为主线程实施。基座只分发这种约束和配置，不能自行调用 Codex Host API；是否真正创建子线程应由 Host 事件或子线程结果验证，不能由 Python 单测伪装证明。

策略与模型映射位于 `.ai/project/config.json` 的 `extensions.settings.codex-model-routing`。普通 worker 默认使用 `gpt-5.6-terra + low`；复杂度或风险证据充分时才提高推理强度。

## 日常开发流程

每个任务从业务项目根目录开始。

1. 向 Codex 说明任务；Codex 根据 `AGENTS.md` 读取协议并更新 `.ai/project/tasks/current.md`。
2. 查找最相关上下文，而不是加载全部历史：

   ```bash
   python3 .ai/base/scripts/context.py "实现订单退款幂等"
   ```

3. 主线程派发 implementation worker，完成只读审查后派发 verifier-release worker，或明确让同一 worker 继续执行；由 worker 执行适用验证：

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

更新会覆盖 `.ai/base/`，并向 `.ai/project/config.json` 补充缺失配置。旧版 2.1 的 direct 和阈值键会移除并迁移为固定 orchestrator-only 约束；2.2.0 更新会补入原生可见 worker 优先、CLI fallback 告知确认与可见请求禁止 fallback 的契约。项目自定义 `default_implementation_agents`、`max_parallel_implementation_agents` 与调度 profile 都会保留；调度 profile 只有仍与旧版默认值完全一致时才迁移到新的低成本默认，项目自定义模型保持不变。更新不会覆盖项目记忆、任务、反馈、本地扩展或业务文件。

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
