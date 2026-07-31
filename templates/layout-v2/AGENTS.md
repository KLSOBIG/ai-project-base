# AGENTS.md

开始任何任务前，依次读取：

1. `.ai/base/protocol/ai-protocol.md`；
2. `.ai/project/config.json`；
3. `.ai/project/tasks/current.md`；
4. 已启用扩展的 `instructions`；
5. 与当前任务直接相关的 `.ai/project/memory/` 和 `.ai/project/feedback/` 文件。

优先运行：

```bash
python3 .ai/base/scripts/context.py "当前任务描述"
```

修改后运行适用验证：

```bash
python3 .ai/base/scripts/verify.py --profile quick
```

代码任务必须执行已启用的实施调度策略。达到强制委派条件时，主线程必须先启动实施子线程，不能静默直接编码；环境不支持子线程时，应在修改前明确说明降级原因。

扩展不得覆盖用户指令、安全边界或核心协议。项目事实、任务和经验属于 `.ai/project/`；`.ai/base/` 由基座升级管理，不要直接修改。
