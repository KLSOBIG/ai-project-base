# Decision 0010：最小化高成本主线程工作

- 状态：accepted
- 日期：2026-08-03
- 补充：[Decision 0009](0009-native-worker-identity-and-explicit-model-routing.md)

## 背景

把编码交给低成本 worker 并不自动降低费用。若高成本主线程仍重复读取项目协议、完整 diff、测试日志并承担验证和发布，多轮编排成本可能超过实施节省。

## 决策

根主线程采用最小上下文，只处理需求边界、原生低成本派发、文件统计、有界验收收据和风险升级。完整上下文、diff、日志、验证与已授权 Git 发布由 worker 承担。

普通任务由 implementation worker 自查并验证；中风险增加独立低成本 reviewer；只有配置中的客观高风险触发项才允许高成本模型定点介入。验证收据绑定 Git tree 和验证配置，两者未变化时可以复用。

`followup_task` 路由不可用只表示复用路径失败。若 `spawn_agent` 能力已有成功证据且预算允许，可创建同 profile 原生 worker继续；不得转用独立任务、CLI、主模型或主线程实施。

## 影响

- 主线程不再默认读取 README、完整协议、完整 diff、搜索输出或测试日志；
- worker 收据默认上限降为 2000 字符，并包含 tree、风险位置和验证证据；
- 高成本模型成为异常升级路径，而不是常规审查路径；
- 仓库仍只分发行为契约，无法强制 Host 正确选择 collaboration 工具。
