# 项目已停用

`ai-project-base` 已停止使用，不应再作为 Agent 工作框架、项目模板或默认上下文加载。

停用原因：实际测试任务的端到端执行约 50 分钟，流程调度和证据维护开销超过可接受范围；现有测试又无法观测实际 token 与费用，不能证明成本收益。

为避免自动加载，以下入口已改名：

- `AGENTS.md` → `AGENTS.md.disabled`
- `CLAUDE.md` → `CLAUDE.md.disabled`
- `ai-project.json` → `ai-project.json.disabled`

除非用户明确要求恢复，否则不得重新启用这些入口。
