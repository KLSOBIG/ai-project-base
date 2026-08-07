# Spec Kit + 薄 Evidence/Cost Kernel 开发文档

状态：设计阶段，不执行实现

来源：`/home/romensclouddev_10023/.gstack/projects/KLSOBIG-ai-project-base/romensclouddev_10023-main-design-20260807-212906.md`

## 1. 目标

本项目只解决两个问题：

1. 用 Spec Kit 管理意图、计划、任务、验收和生命周期，保证输出可靠、一致、可维护。
2. 用可验证证据和成本采集减少无效上下文、重复派发、返工和高级模型使用。

主流程不编码，不读取完整 diff，不运行验证；主流程只处理任务边界、风险、派发和有界收据。

## 2. 设计边界

### 保留

- Spec Kit 的 Constitution、Spec、Plan、Tasks、Workflow。
- 当前项目的本地记忆、quick/full 验证和中文文档约束。
- Host 原生 worker 派发；请求模型、推理强度、有限上下文必须显式记录。
- 文件化 `brief`、`review-package`、`review`、`receipt`。

### 新增

- 只读 Host Probe：采集实际可观测的模型、token、缓存 token、耗时、工具调用和退出状态。
- Evidence Manifest：把验收条件、冻结源码树、命令、退出码和产物绑定。
- Completion Gate：没有可追溯证据，不得标记完成。
- Cost Ledger：按 `initial`、`retry`、`rework`、`review` 归因成本和耗时。
- 上下文引用策略：大内容通过文件路径和 digest 引用，不复制进 coordinator 历史。

### 明确不做

- 不自建完整多智能体运行时。
- 不把 Superpowers 或 gstack 全量注入项目。
- 不创建运行时 Token、价格或计费服务。
- 不把本地 Python 测试伪装成 Host 实际模型、token 或 worker 证据。
- 不做每任务新 worktree、并行 worker 或浏览器流程。

## 3. 推荐架构

### Control Plane：Spec Kit

Spec Kit 负责需求和生命周期；项目扩展只补充本项目的中文约束、验证门禁和证据字段。

### Execution Plane：Host Adapter

首版只读采集 Host 事件，不接管调度。默认一个 implementation worker；只有复用有明确成本收益时才复用原 worker，否则创建干净上下文。Host 不支持某项观测时写 `unobservable`，不得推断。

### Evidence Plane：薄 Kernel

首版只实现：

1. 只读 Host Probe；
2. Manifest schema；
3. verifier attestation；
4. Completion Gate；
5. 基线采集。

Worker 无权写最终 Manifest 或受保护证据。验证在冻结输入快照上执行，结果由可信 supervisor 采集，签名由隔离 signer 完成。Phase 0 通过且用户确认后，生产实现先完成权限边界和伪造拒绝测试。

## 4. 小范围开发顺序

### Phase 0：验证前置门禁

在任何生产迁移或 Kernel 实现前，先创建独立 `harness-smoke` seed 项目，运行 T1-A、T1-B、T2-A、T2-B 四次 Smoke。A 是当前框架默认流程；B 只改变默认单 Worker、文件交接和一个合并 Reviewer。四臂固定 Host、模型、reasoning effort、seed 和任务文本，采集隐藏验收、端到端时间、输入/缓存/输出 token、请求/实际模型、估算费用和重试次数。无法观测的字段写 `unavailable`，不猜测。

Smoke 为基准隔离例外，可以从同一 seed 创建独立 worktree；生产流程本身不因此引入每任务 worktree。旧 CLI prompt 批次（`.ai-work/harness-smoke/runs-final/`）无原生派发证据，标记为 `invalid`，不代表新的 Smoke 设计。

决策门：B 质量下降即停止；质量相同且时间或费用至少改善 20%、另一项不恶化超过 10% 才进入下一阶段；三项指标均无明显改善则停止。四次 Smoke 只能判断方向，不能宣称普遍性能。

### Phase 0.5：冻结基线

只记录现有流程：上下文字节/字符数、文件数、命令数量、本地墙钟和 Host 证据状态。没有 API 遥测时不得输出 token 或费用结论。

只有 Phase 0 通过决策门且用户确认继续，才执行以下生产设计阶段。

### Phase 1：Spec Kit 兼容性 Spike

- 确认 Spec Kit 的 Constitution、Spec、Plan、Tasks、Workflow 与现有 `adopt.py` 的迁移边界。
- 只补缺失模板和配置，不覆盖用户自定义 profile、验证命令和记忆。
- 加入 dry-run、幂等迁移和回滚说明。
- fresh project 必须能生成一个故意失败的测试，并让 quick/full 都失败。

### Phase 2：Evidence MVP

- 定义 `brief`、`review-package`、`review`、`receipt` 和 Manifest schema。
- receipt 绑定 `tree_or_commit` 与验证配置 digest；任一变化都使旧 receipt 失效。
- 增加 stale、replay、换代码、篡改结果、伪造退出码拒绝测试。
- 验证 Host 不可观测字段必须保留原因，不得填默认模型或估算 token。

### Phase 3：可选 review/context policy

- Smoke 对照中的 Reviewer 是成本假设；生产 policy 仍按风险决定是否启用。启用时，一个 reviewer 同时输出需求符合性和代码质量 verdict。
- reviewer 读取预生成 package，不重复扫描仓库。
- 大内容只通过路径和 hash 引用。
- 只有 Phase 0/1/2 证据显示重复上下文是瓶颈时，才实现该阶段。

### Phase 4：成本闭环

- 记录任务级和功能级总成本、耗时、重试、返工、Agent 数、高级模型占比。
- `billed_cost` 与 `estimated_cost` 分开，价格表必须带版本和时间。
- 无权威账单时，不把 estimated cost 作为硬性发布门槛。

## 5. 验收门禁

Evidence MVP 必须全部满足：

1. Worker 不能写 attestation、Manifest 或受保护证据目录。
2. 伪造退出码、产物清单、旧 nonce、换代码和篡改日志均被拒绝。
3. 通过结果可追溯到冻结输入、锁定 oracle、签名 attestation 和产物 digest。
4. Capability Matrix 区分 diagnostic 与 anti-forgery 能力。
5. quick/full 都执行目标项目单测，不能只执行 memory check。
6. 所有人读的流程文案和提示使用中文；API、命令、路径、JSON key 和模型 ID 保留原样。

## 6. 优化发布门槛

只有重复基准满足以下条件，才允许替代旧流程：

- 通过率和缺陷检出率不下降；
- 中位端到端时间降低至少 25%；
- 每个通过任务总费用降低至少 30%；
- 非缓存输入 token 降低至少 40%；
- 高级模型费用占比降低至少 50%；
- 所有通过结果有完整可追溯证据。

这些是发布门槛，不是当前事实。首轮只做 pilot，不承诺复现 Superpowers 的宣传数字。

## 7. 正确验证方式

旧 CLI prompt 批次不属于本设计验证，必须标记为 `invalid`，不得用于判断 Spec Kit 或 Kernel。新的 `harness-smoke` 四次 Smoke 是生产改造前的方向门禁，不是生产实现，也不能替代后续三类真实任务的重复验证。

Smoke 通过后，正式优化验证应覆盖三类真实任务：单文件缺陷、跨文件局部功能、失败修复；每类多次交错运行，固定 Host、模型、机器、网络、冷热缓存和 oracle，报告中位数、逐次原始数据、失败/超时/返工和总 makespan。

在 API token 或账单不可观测时，报告 `unavailable`，不猜测费用和 token 百分比。

## 8. 当前决策

- 采用方向：Spec Kit + 薄 Evidence/Cost Kernel。
- 当前状态：只完成设计，不进入实现。
- 旧 CLI 4 臂批次：无效证据，禁止引用；新的 Smoke 必须按 Phase 0 重新登记并满足决策门。
- 当前项目自动入口：已停用；恢复实现前必须重新确认范围、入口和基线。
- 下一步：恢复入口后先执行 Phase 0 Smoke；未通过决策门，不执行 Spec Kit 迁移或 Kernel 实现。
