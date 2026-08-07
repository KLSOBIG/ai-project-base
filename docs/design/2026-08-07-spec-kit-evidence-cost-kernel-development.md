# Spec Kit 轻量适配开发文档

状态：设计完成，等待实现确认

来源：gstack Office Hours approved design

## 1. 产品目标

本项目只有两个产品目标：

1. 用 Harness Engineering 管理编码项目，保证输出可靠、一致、长期可维护。
2. 减少项目构建时间、总费用和高级模型使用。

本项目不是新的多智能体运行时，不接管 Host 调度，不自建完整规格生命周期。

## 2. 产品定义

这是一个基于 GitHub Spec Kit 的轻量项目适配层：

```text
用户需求 → Constitution → Spec → Plan → Tasks → Implement → Verify
```

它只负责把这些阶段映射到当前项目已有的文档、任务和验证入口。Host、模型、worker 和代码执行仍由现有环境负责。

## 3. 当前范围

### 必须做

1. 将 Spec Kit 的 Constitution、Spec、Plan、Tasks、Workflow 映射到当前项目目录。
2. 提供简体中文的人读模板和提示。
3. 保留现有用户配置、模型 profile、验证命令、记忆和反馈文件。
4. 提供最小迁移说明：dry-run、幂等执行、变更清单和回滚方式。
5. 确认 quick/full 包含目标项目测试，不得只运行 memory check。
6. 文档说明主流程只管理需求边界、任务状态和结果，不从事编码。

### 明确不做

- 不新增多智能体调度器、协调器或 reviewer 体系。
- 不新增 Host Adapter、Token 采集、费用服务或模型路由服务。
- 不新增 Evidence Kernel、Manifest、attestation、signer 或权限隔离层。
- 不新增 TaskLedger、benchmark harness、四臂实验或长时间 E2E 任务。
- 不把 Superpowers、gstack 的运行机制注入项目。
- 不改现有业务代码、公共 API、生产数据或发布流程。

## 4. 最小改动清单

### A. 文档映射

只新增或调整 Spec Kit 所需的中文文档模板，并为每份模板标注：输入、输出、负责人、完成条件和下一阶段入口。

### B. 迁移入口

只修改现有迁移入口，使其能够：

- 预览变更；
- 只补缺失文件和字段；
- 重复执行结果一致；
- 保留用户已有内容；
- 在失败时恢复迁移前状态。

### C. 验证契约

只补齐 quick/full 的项目测试门禁。验证失败时报告实际失败命令，不增加新的 Agent 或运行时组件。

## 5. 开发顺序

### 第一步：现状映射

输出固定字段映射表：`阶段`、`当前入口`、`目标入口`、`缺口`、`是否 create-only`、`最小改动`、`验收命令`。

| Spec Kit 阶段 | 当前入口 | 目标入口 | 本期动作 |
|---|---|---|---|
| Constitution | `docs/ai-protocol.md`、`AGENTS.md` 模板 | `.ai/base/protocol/ai-protocol.md`、项目根 `AGENTS.md` bootstrap | 只映射和补中文导航 |
| Spec | `docs/design/` | `.ai/project/specs/` | 新目录和模板 create-only，先 dry-run |
| Plan | `docs/superpowers/plans/`（历史计划） | `.ai/project/plans/` | 不迁移历史计划，只提供模板 |
| Tasks | `tasks/current.md`、`tasks/template.md` | `.ai/project/tasks/current.md`、`.ai/project/tasks/template.md` | 保留现有任务，补缺失模板 |
| Workflow | `scripts/verify.py`、`templates/layout-v2/config.json` | `.ai/project/config.json` 的 `verification` 与现有 Host 流程 | 只补缺失 quick/full 测试命令 |

`templates/project/` 是下游文件源，`templates/layout-v2/` 是布局/配置源，`base-manifest.json` 是安装清单。现有 `agent-loop` 工件不属于 Spec Kit 阶段，不在本期迁移范围内。此阶段不改代码。

### 第二步：模板与迁移

只实现映射表中确认的缺口。每个缺口先增加失败验收，再做最小改动，再运行对应 quick/full。

实际入口和命令固定为：

```bash
python3 scripts/adopt.py TARGET --dry-run
python3 scripts/adopt.py TARGET --update --dry-run
python3 scripts/adopt.py TARGET --update
python3 scripts/adopt.py TARGET --migrate-layout --dry-run
python3 scripts/adopt.py TARGET --migrate-layout
```

`--migrate-layout` 仅用于检测到 v1 `ai-project.json` 的项目。正式迁移会把旧配置备份到 `TARGET/.ai/project/migrations/ai-project.v1.json`，旧 `AGENTS.md` 备份到 `TARGET/.ai/project/migrations/AGENTS.v1.md`。dry-run 必须零写入，二次执行目标文件字节不变；失败时用备份和 dry-run 变更清单回滚。

### 第三步：新项目检查

在临时项目中确认：

- 初始化不会覆盖用户文件；
- 重复迁移不会重复追加；
- dry-run 不写入；
- quick/full 会执行项目测试；
- 回滚能恢复迁移前状态。

### 第四步：收口

只提交已验证的模板、迁移和验证契约。未验证的优化想法写入待办，不进入实现。

## 6. 验收标准

- Spec Kit 五个阶段指 Constitution、Spec、Plan、Tasks、Workflow；Implement/Verify 由现有 Host 和验证契约执行。
- 新增的人读文档和提示全部使用简体中文。
- 现有自定义配置、记忆、验证命令和反馈不会被覆盖。
- dry-run、幂等、回滚均有可复现验收。
- quick/full 均覆盖目标项目测试。
- 开发者或 CI 执行验证；主流程只维护阶段链接、任务状态并读取结果，不编码、不运行验证、不读取完整 diff。
- 基座源码验证：`python3 scripts/verify.py --profile quick|full`；安装后验证：`python3 .ai/base/scripts/verify.py --profile quick|full`。
- 命令来自 `.ai/project/config.json` 的 `verification` 字段；迁移只补缺失测试命令，保留用户自定义命令和未知字段。
- 可选 CI 只执行 full：`.github/workflows/ai-project-base.yml`。
- 失败回到产生该任务改动的 implementer；文档/迁移失败回到对应迁移步骤，不新增 Agent。
- 没有新增运行时 Agent、Token、费用或安全组件。

## 7. 成本与速度边界

本阶段只保留可直接观测的本地指标：上下文字节、文件数、命令数和本地墙钟时间。

没有 Host/API 遥测时，不输出 token、费用、实际模型或性能提升百分比。任何未来优化必须先得到用户明确授权，并单独设计小范围验证，不得自动扩展本项目范围。

## 8. 当前决策

- 采用：Spec Kit 轻量适配层。
- 删除：Evidence/Cost Kernel 及所有运行时扩展。
- 暂停：所有多智能体性能实验和长时间任务测试。
- 当前状态：只完成设计，未实现。
- 下一步：先完成现状映射表；映射表未确认前不修改代码。
