# AI Project Base

一个轻量、可复制、与具体模型无关的 AI 可维护项目基座。

它是协议依赖，不是业务运行时依赖，也不是 Agent 编排平台。接入后，业务项目根目录只增加一个 AI 入口；协议、工具、项目记忆和临时文件集中在 `.ai/`。

## v2 布局

```text
project/
├── AGENTS.md                 唯一的 AI 根目录入口
├── README.md                 业务项目自己的说明
├── src/                      业务代码
└── .ai/
    ├── base/                 基座托管，更新时允许覆盖
    │   ├── VERSION
    │   ├── manifest.json
    │   ├── protocol/
    │   ├── scripts/
    │   ├── extensions/
    │   └── templates/
    ├── project/              当前项目拥有，普通更新永不覆盖
    │   ├── config.json
    │   ├── memory/
    │   ├── tasks/
    │   ├── feedback/
    │   └── extensions/
    └── work/                 临时日志和上下文，Git 忽略
```

| 目录 | 所有者 | 更新策略 |
|---|---|---|
| `.ai/base/` | AI Project Base | `--update` 覆盖到新版本 |
| `.ai/project/` | 业务项目 | 只补充缺失配置，不覆盖记忆和自定义值 |
| `.ai/work/` | 本地执行 | 可随时删除，不提交 |
| 根目录其他文件 | 业务项目 | 基座不管理 |

内置扩展位于 `.ai/base/extensions/`，本地扩展位于 `.ai/project/extensions/`。新项目默认不会创建 `.github/` 工作流。

## 五类记忆

| 类型 | v2 位置 | 维护策略 |
|---|---|---|
| 架构 | `.ai/project/memory/architecture.md` | 保存当前事实，过大时按模块拆分 |
| 业务 | `.ai/project/memory/business.md` | 保存当前规则、例外和不变量 |
| 决策 | `.ai/project/memory/decisions/` | 一个 ADR 一个文件，保留替代关系 |
| 经验 | `.ai/project/feedback/lessons.md` | 只保存已验证、可复用的根因 |
| 任务 | `.ai/project/tasks/current.md` | 完成后按年月归档 |

## 环境要求

- Python 3.11+，仅使用标准库；
- Git，推荐但不是脚本硬依赖；
- 项目自身的构建工具。

## 新项目接入

不要克隆本仓库作为业务项目目录。先创建正常业务项目，再从基座仓库执行：

```bash
python3 /path/to/ai-project-base/scripts/adopt.py /path/to/project
```

安装 GitHub Actions 验证工作流：

```bash
python3 /path/to/ai-project-base/scripts/adopt.py /path/to/project --with-ci
```

接入已有业务项目同样使用该命令。已存在的 `AGENTS.md` 不会被覆盖，安装器只追加一个可辨识且幂等的基座入口块；`README.md` 和 `.ai/project/` 文件也不会被覆盖。

## 更新基座

使用新版基座仓库更新：

```bash
python3 /path/to/new-ai-project-base/scripts/adopt.py /path/to/project --update
```

更新只替换 `.ai/base/`，并向 `.ai/project/config.json` 补充缺失的配置结构。项目记忆、任务、反馈、本地扩展和业务文件保持不变。

已安装的 `.ai/base` 是自包含包，可以用于接入另一个项目；更新当前项目本身时应使用外部的新版本基座作为源，避免用目录内部文件覆盖自身。

## 从 v1 平铺布局迁移

旧项目若根目录存在 `ai-project.json`，安装器不会静默混装。先预览：

```bash
python3 /path/to/ai-project-base/scripts/adopt.py /path/to/project --migrate-layout --dry-run
```

确认后执行：

```bash
python3 /path/to/ai-project-base/scripts/adopt.py /path/to/project --migrate-layout
```

迁移流程：

1. 安装并验证 `.ai/base/`；
2. 复制旧架构、业务、运维、Decision、任务、反馈和本地扩展到 `.ai/project/`；
3. 将旧配置转换为 schema v2；
4. 备份旧 `AGENTS.md` 和 `ai-project.json` 到 `.ai/project/migrations/`；
5. 校验关键目标存在后，清理已知旧基座文件；
6. 保留 README、源码、未知文档和自定义脚本。

## 日常工作流

查找最相关上下文：

```bash
python3 .ai/base/scripts/context.py "实现订单退款幂等"
python3 .ai/base/scripts/context.py "实现订单退款幂等" --bundle .ai/work/context.md
```

执行验证：

```bash
python3 .ai/base/scripts/verify.py --profile quick
python3 .ai/base/scripts/verify.py --profile full --record
```

完成任务后归档：

```bash
python3 .ai/base/scripts/archive_task.py
```

验证原始日志写入 `.ai/work/verify/`；`--record` 摘要写入 `.ai/project/feedback/runs/`。

## 更新边界

- `managed` 文件全部安装到 `.ai/base/`，可以安全覆盖；
- `create_only` 文件安装到根入口或 `.ai/project/`，已有文件默认保留；
- `--force` 会覆盖 create-only 文件，只用于明确的重建场景；
- `--dry-run` 不创建、修改或删除文件；
- 模板源路径、安装目标和迁移路径都限制在对应项目目录内；
- v1 迁移先复制和校验，再清理已知文件。

## 基座源码仓库

本仓库本身保留展开的源码布局，方便开发和测试；这不是下游安装布局。

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
python3 scripts/verify.py --profile full
```

基座源码仓库设置 `project.template_repository: true`，完成任务时只重置当前任务。长期演进由 Git、CHANGELOG、Decision、架构和经验保存。

## 不包含的内容

- Agent 编排平台或常驻插件运行时；
- 数据库、向量数据库或后台摘要服务；
- 自动生产部署；
- 全局 pip/npm 安装要求；
- Git submodule；
- 对某个模型厂商 SDK 的运行时依赖。
