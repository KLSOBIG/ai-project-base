# 协议扩展

扩展用于承载只适用于某类 Agent、模型供应商或工作场景的补充规则。它是轻量协议包，不是插件运行时或 Agent 编排服务。

## 目录与优先级

```text
.ai/
├── base/extensions/builtin/ 基座托管，`adopt.py --update` 可覆盖
│   └── <extension-id>/
│       ├── extension.json
│       └── instructions.md
└── project/extensions/      项目自主管理，基座不覆盖
    └── <extension-id>/
        ├── extension.json
        └── instructions.md
```

搜索路径由 `.ai/project/config.json` 的 `extensions.search_paths` 定义，先出现者优先。默认让项目扩展覆盖同名内置扩展。

## 清单格式

```json
{
  "schema_version": 1,
  "id": "example-extension",
  "name": "示例扩展",
  "version": "1.0.0",
  "description": "说明扩展解决的场景",
  "instructions": "instructions.md"
}
```

扩展 ID 仅允许小写字母、数字、点、下划线和连字符。`instructions` 必须位于当前扩展目录内。

## 启用与配置

在 `.ai/project/config.json` 中显式启用：

```json
{
  "extensions": {
    "enabled": ["example-extension"],
    "search_paths": [".ai/project/extensions", ".ai/base/extensions/builtin"],
    "settings": {
      "example-extension": {}
    }
  }
}
```

`settings` 由扩展指令解释，核心工具不执行其中的任意命令或代码。修改后运行：

```bash
python3 .ai/base/scripts/context.py "当前任务"
python3 .ai/base/scripts/memory_check.py
```

## 编写原则

- 只写该场景独有的增量规则，避免复制核心协议；
- 说明适用条件、退出条件、失败时的保守回退和验证方式；
- 不在扩展中保存密钥、生产数据或不可逆操作授权；
- 易变的模型名、命令和档位映射放入 `.ai/project/config.json`；
- 若内容无法独立适用或会与核心规则冲突，就不要做成扩展。
