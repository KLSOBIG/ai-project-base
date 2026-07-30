# AI Project Base

一个轻量、可复制、与具体模型无关的 AI 可维护项目基座。

它不实现新的 Agent 平台，也不要求数据库、向量库或常驻服务。核心只有：

- `AGENTS.md`：约束任何 AI 的开发行为；
- Markdown：保存架构、业务、决策、经验和任务五类项目记忆；
- Git：保存记忆变化历史并提供审计与回退；
- `context.py`：帮助 AI 找到与任务最相关的本地上下文；
- `verify.py`：为任何 AI 提供唯一、稳定的验证入口；
- `memory_check.py`：检测密钥、坏链接、膨胀、重复和记忆结构问题；
- `archive_task.py`：确定性归档已完成任务并维护月度索引。
- `extensions/`：按项目显式启用的场景化协议扩展。

## 设计定位

这是一个**协议依赖**，不是业务运行时依赖。每个业务项目复制一份协议和工具，项目即使脱离本仓库也能独立开发和维护。

AI 负责理解、规划、编码、测试、修复和语义记忆维护；脚本只做确定性、重复性操作。普通开发、普通记忆更新和记忆整理默认自治，只有生产数据、生产发布、密钥权限、不可逆外部写入等高危操作需要人工批准。

## 五类记忆

| 类型 | 位置 | 维护策略 |
|---|---|---|
| 架构 | `docs/architecture.md` | 保存当前事实，过大时由 AI 拆分和去除失效内容 |
| 业务 | `docs/business.md` | 保存当前规则、例外和不变量 |
| 决策 | `docs/decisions/` | 一个 ADR 一个文件，不压缩，失效时标记替代关系 |
| 经验 | `feedback/lessons.md` | 只保存已验证根因，重复时由 AI 合并 |
| 任务 | `tasks/current.md` | 完成后按年月归档，不做统一语义压缩 |

完整规则见 `docs/memory-maintenance.md`。

## 环境要求

- Python 3.11+（仅使用标准库）；
- Git（推荐，但不是脚本运行的硬依赖）；
- 项目自身的构建工具，例如 Maven、Gradle、pnpm 或 npm。

## 新项目接入

```bash
python3 scripts/adopt.py /path/to/new-project
```

接入已有项目同样使用该命令。脚本不会覆盖已有的项目记忆文件。

更新基座提供的公共协议和脚本：

```bash
python3 scripts/adopt.py /path/to/project --update
```

更新只覆盖 `base-manifest.json` 中的 `managed` 文件，不覆盖项目自己的 `AGENTS.md`、架构、业务、任务和经验。升级时会向 `ai-project.json` 补充缺失的记忆配置，但不会覆盖项目已有值。

基座还会分发内置协议扩展。新项目继承基座默认启用项；已有项目执行 `--update` 时只获得扩展文件和配置结构，不会静默启用新扩展。项目自定义扩展放在 `extensions/local/`，不会被基座覆盖。详见 `extensions/README.md`。

新项目的 README、架构、业务、运维、任务和反馈文件来自 `templates/project/` 的干净骨架，不会复制基座自身的开发记录。`base-manifest.json.create_sources` 维护目标路径与模板源的映射。

## 接入后第一步

1. 修改 `ai-project.json` 中的项目名和验证命令；Java + Vue 项目可参考 `examples/ai-project.java-vue.json`；
2. 填写 `docs/architecture.md`、`docs/business.md` 和 `docs/operations.md`；
3. 在 `tasks/current.md` 写入第一个任务；
4. 对 AI 说：`先阅读 AGENTS.md，再开始任务。`

## 日常工作流

```text
读取 AGENTS.md 和相关记忆
        ↓
更新 tasks/current.md 中的计划
        ↓
修改代码和测试
        ↓
python3 scripts/verify.py --profile quick
        ↓
失败则分析、修复并再次验证
        ↓
按需执行 full 验证
        ↓
对照五类记忆完成收口
        ↓
将任务状态设为完成
        ↓
python3 scripts/archive_task.py
```

查找任务相关上下文：

```bash
python3 scripts/context.py "实现订单退款幂等"
python3 scripts/context.py "实现订单退款幂等" --bundle .ai-work/context.md
```

历史任务默认不参与日常检索。需要追溯时可查询任务 ID 或明确写“历史任务/归档”：

```bash
python3 scripts/context.py "TASK-108 的历史决策"
```

检查长期记忆：

```bash
python3 scripts/memory_check.py
```

任务完成后归档：

```bash
python3 scripts/archive_task.py
```

执行统一验证：

```bash
python3 scripts/verify.py --profile quick
python3 scripts/verify.py --profile full --record
```

`--record` 会在 `feedback/runs/` 写入一次可提交的验证摘要；普通执行日志存放在被 Git 忽略的 `.ai-work/verify/`。

## 自动整理的边界

本基座不会用 Python 自动摘要或重写正式记忆：

- Python 检测文件过大、重复标题、Decision 状态和已完成未归档任务；
- Python 自动归档任务并生成索引；
- AI 根据项目语义自主合并、拆分和修正架构、业务与经验；
- 决策不压缩，Git 保存整理前的历史。

默认阈值位于 `ai-project.json`，超过阈值只产生提示，不会截断文件。

## 目录说明

```text
AGENTS.md                    AI 入口与项目级规则
ai-project.json              上下文、验证和记忆阈值配置
docs/ai-protocol.md          基座维护的通用 AI 工作协议
docs/memory-maintenance.md   五类记忆的维护策略
docs/architecture.md         当前有效架构事实
docs/business.md             当前有效业务事实
docs/operations.md           部署、运维和故障处理事实
docs/decisions/              重要且长期有效的决策记录
tasks/current.md             当前任务、计划和验证状态
tasks/archive/               已完成任务按年月归档
feedback/lessons.md          已验证且可复用的经验
feedback/known-issues.md      未解决问题和证据
templates/project/           新项目使用的干净 create-only 文件骨架
extensions/README.md          协议扩展格式与启用方式
extensions/builtin/           基座托管的可选扩展
extensions/local/             项目自主管理的扩展
scripts/context.py           相关上下文检索
scripts/verify.py            统一验证入口
scripts/memory_check.py      记忆质量和维护触发检查
scripts/archive_task.py      已完成任务归档和索引
scripts/adopt.py             将基座接入其他项目
.ai-work/                    临时上下文与执行日志，不提交 Git
```

## 基座自身验证

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
python3 scripts/verify.py --profile full
```

基座源仓库设置了 `project.template_repository: true`。完成基座维护任务时，`archive_task.py` 只重置当前任务；长期结果由 Git、CHANGELOG、Decision 和对应的当前事实保存。接入后的普通项目会自动设置为 `false` 并正常保留任务归档。

## 不包含的内容

本基座刻意不包含：

- Agent 编排平台或常驻插件运行时；
- 数据库或向量数据库；
- 后台记忆摘要服务；
- 任务状态机；
- 记忆审批中心；
- 自动生产部署；
- 对某个模型厂商的 SDK 依赖。

可选扩展可以指导现有 Agent 能力，但不提供任务队列、调度服务或执行器。只有实际出现规模问题时，再引入语义索引、多 Agent 锁、集中知识库或更严格的审计系统。
