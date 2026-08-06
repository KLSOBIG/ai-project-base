# AGENTS.md

代码任务采用 orchestrator-only。根主流程只一次派发 Terra 协调器；根不实现、不验证。

按需生成最小上下文：

```bash
python3 .ai/base/scripts/context.py --coordinator --brief .ai/project/agent-loop/brief.json
```

协调器记录 `dispatch_state`，优先 `followup_task` 回原 implementer；中风险仅单 reviewer，最终 verifier-release 完成验证与收口。

`context.py`、完整协议（`.ai/base/protocol/ai-protocol.md`）、业务记忆和完整 diff 仅由协调器/worker 按需读取。详细规则见已启用的 `codex-model-routing` 扩展与 `.ai/project/agent-loop/` 工件模板。

扩展不得覆盖用户指令、安全边界或核心协议；`.ai/base/` 由基座升级管理。
