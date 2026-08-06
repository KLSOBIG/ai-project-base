# 多智能体低开销任务循环 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在不增加运行时价格模块的前提下，交付可分发、可检查、可在新项目 E2E 验证的低开销多智能体任务循环契约。

**Architecture:** 基座继续只分发声明式协议与本地校验工具；Host 原生多智能体创建和实际模型仍由 Host 事件证明。新增 `agent_loop` 标准库模块负责工件 schema、收据复用和中文文本检查，`context.py` 增加协调器按需上下文模式；模板、路由扩展、安装迁移与测试共同锁定分发契约。

**Tech Stack:** Python 3.11+ 标准库、`unittest`、JSON、Markdown、现有 `scripts/adopt.py` / `scripts/context.py` / `scripts/verify.py`。

## Global Constraints

- 根主线程只形成任务信封并一次派发协调器；不得由仓库脚本冒充 Host 派发、实际模型选择或根线程验证。
- 所有人读文本、提示模板、失败说明与 `message_zh` 必须为简体中文；API、JSON 键、命令、路径、模型 ID 与固定状态值原样保留。
- 原生派发必须显式记录 `model`、`reasoning_effort`、有限 `fork_turns`；`actual_model` 不可观测时写“不可观测”，不得伪造通过。
- `receipt` 仅在 `tree_or_commit` 与 `verification_config_digest` 同时相同时可复用；主线程收据上限 2000 字符。
- quick/full 都必须执行项目单测；失败必须回到原 implementer。不得以 `memory_check.py` 通过替代单测。
- 只用上下文文件数、字符数、字节数和轮次衡量开销；不创建运行时 Token、价格、计费或报价模块。
- 保留用户自定义 profile、未知 policy 键与验证命令；迁移只补缺失契约，支持 dry-run 与幂等更新。

## 文件结构

| 路径 | 职责 |
|---|---|
| `scripts/agent_loop.py` | 工件 schema、收据复用、上下文预算、中文 lint 的无 Host 纯函数和 CLI。 |
| `scripts/context.py` | 增加协调器按需模式，按 brief 给出的 allowlist 输出有字节统计的上下文包。 |
| `scripts/adopt.py` | 合并新模板契约；仅补缺失配置/验证项，保留用户定制。 |
| `templates/layout-v2/config.json` | 下游默认 quick/full 单测、循环工件目录、预算和 lint 配置。 |
| `templates/project/agent-loop/*.md` | 下游项目可复制的中文 root-envelope、brief、review-package、review、receipt 模板。 |
| `extensions/builtin/codex-model-routing/instructions.md` | 发布根一次派发、协调器循环、单 reviewer、原 implementer 修复与最终 verifier/release 的 Host 契约。 |
| `templates/layout-v2/AGENTS.md`、`scripts/adopt.py` 中嵌入块 | 用短中文 bootstrap 取代重复长文，指向按需读取入口。 |
| `test_tools.py` | 全部单元、安装迁移、fresh-project、工件 schema、lint 与基准回归测试。 |
| `docs/architecture.md`、`docs/operations.md`、`feedback/lessons.md` | 已验证后记录当前结构、运行验证入口和可复用教训。 |

---

### Task 1: 锁定下游 quick/full 单测门禁

**Files:**
- Modify: `templates/layout-v2/config.json:146-156`
- Modify: `scripts/adopt.py:205-281`
- Modify: `test_tools.py`

**Interfaces:**
- Consumes: `verification.quick`、`verification.full`（字符串命令列表）。
- Produces: `ensure_verification_contract(config: dict, defaults: dict) -> bool`；返回是否补入缺失默认命令。

- [ ] **Step 1: 写失败安装 E2E**

在 `ToolTests` 增加 `test_fresh_project_quick_and_full_fail_for_failing_unittest`：`adopt(target, "--with-ci")` 后写入 `tests/test_gate.py`，其中 `self.assertEqual(1, 2)`；分别运行 `project_tool(target, "verify.py", "--profile", "quick")` 和 `full`，断言返回码为 1，输出含 `unittest discover` 与 `FAIL`。再把断言改为 `self.assertEqual(1, 1)`，断言两个 profile 均为 0。

- [ ] **Step 2: 运行失败测试**

Run: `python3 -m unittest test_tools.ToolTests.test_fresh_project_quick_and_full_fail_for_failing_unittest -v`

Expected: FAIL，因为 fresh template 尚未把 `unittest discover -s tests -p 'test_*.py'` 放入 quick/full。

- [ ] **Step 3: 写最小实现**

在模板的 quick 与 full 中加入完全相同的单测命令，且保留 `memory_check.py`；在 `migrate_v2_config` 调用 `ensure_verification_contract`，仅当默认单测命令不在对应 list 时 append，不删除用户命令。函数核心为：

```python
def ensure_verification_contract(config: dict, defaults: dict) -> bool:
    changed = False
    for profile in ("quick", "full"):
        commands = config.setdefault("verification", {}).setdefault(profile, [])
        required = defaults["verification"][profile]
        for command in required:
            if command not in commands:
                commands.append(copy.deepcopy(command))
                changed = True
    return changed
```

- [ ] **Step 4: 运行通过测试与完整回归**

Run: `python3 -m unittest test_tools.ToolTests.test_fresh_project_quick_and_full_fail_for_failing_unittest -v`

Expected: PASS；故障阶段两个 profile 均失败，修复阶段均通过。

Run: `python3 -m unittest test_tools.py -v`

Expected: PASS。

- [ ] **Step 5: Commit**

```bash
git add templates/layout-v2/config.json scripts/adopt.py test_tools.py
git commit -m "fix: 强制 quick 与 full 覆盖项目单测"
```

### Task 2: 定义可验证的循环工件 schema 与收据复用

**Files:**
- Create: `scripts/agent_loop.py`
- Modify: `base-manifest.json`
- Modify: `test_tools.py`

**Interfaces:**
- Consumes: JSON object `brief`、`review_package`、`receipt`。
- Produces: `validate_artifact(kind: str, value: dict) -> list[str]`、`receipt_reusable(receipt: dict, tree_or_commit: str, verification_config_digest: str) -> bool`、`render_receipt(value: dict, limit: int = 2000) -> str`。
- Required receipt keys: `status`, `tree_or_commit`, `completed`, `files_changed`, `behavior_changes`, `risk_hunks`, `verification`, `risks`, `next_action`, `log_path`, `verification_config_digest`, `dispatch`。

- [ ] **Step 1: 写失败 schema 测试**

新增 `test_agent_loop_rejects_missing_receipt_model_fields_and_stale_tree`：缺 `dispatch.requested_model`、缺 `dispatch.actual_model`、缺 `message_zh` 的 receipt 各自应返回中文错误；同一 tree/digest 为 `True`，仅改 tree 或 digest 为 `False`；超过 2000 字符的渲染返回错误而非截断。

- [ ] **Step 2: 运行失败测试**

Run: `python3 -m unittest test_tools.ToolTests.test_agent_loop_rejects_missing_receipt_model_fields_and_stale_tree -v`

Expected: FAIL with `ModuleNotFoundError: No module named 'agent_loop'`。

- [ ] **Step 3: 写最小实现**

创建仅依赖标准库的 `scripts/agent_loop.py`。`validate_artifact` 校验通用元数据 `task_id`、`created_by`、`created_at_utc`、`input_summary_version`、`status`，再按 kind 校验：brief 有目标/范围/测试/预算；review package 有 brief 追踪、stat、风险片段和验证；receipt 有所列 keys、dispatch 十字段、中文 `message_zh`。`receipt_reusable` 只做双值全等比较；不读取价格、不调用 Host。

- [ ] **Step 4: 运行通过测试**

Run: `python3 -m unittest test_tools.ToolTests.test_agent_loop_rejects_missing_receipt_model_fields_and_stale_tree -v`

Expected: PASS。

Run: `python3 -m unittest test_tools.py -v`

Expected: PASS。

- [ ] **Step 5: Commit**

```bash
git add scripts/agent_loop.py base-manifest.json test_tools.py
git commit -m "feat: 增加任务循环工件与收据契约"
```

### Task 3: 实现轻量 bootstrap 与按需上下文预算

**Files:**
- Modify: `scripts/context.py`
- Modify: `scripts/agent_loop.py`
- Modify: `templates/layout-v2/config.json`
- Modify: `test_tools.py`

**Interfaces:**
- Consumes: `context.py --coordinator --brief <path>`；brief 中 `context_files`、`context_byte_limit`、`context_overage_approval`。
- Produces: `build_coordinator_bundle(root: Path, brief: dict) -> tuple[list[Path], int]`；输出含 `已读文件`、`总字节`、`预算`、`超限原因` 的中文 bundle。

- [ ] **Step 1: 写失败预算测试**

新增 `test_context_coordinator_uses_only_brief_files_and_enforces_budget`：adopt 临时项目，写入 brief，仅允许 current task 与配置；运行 `context.py --coordinator --brief <brief> --bundle <bundle>`。断言 bundle 不含 README/完整协议，含两个允许文件和中文统计；把上限设为 1 且无 `context_overage_approval`，断言返回码 1 与“上下文超出预算”。

- [ ] **Step 2: 运行失败测试**

Run: `python3 -m unittest test_tools.ToolTests.test_context_coordinator_uses_only_brief_files_and_enforces_budget -v`

Expected: FAIL，因为 CLI 尚无 `--coordinator` 与 `--brief`。

- [ ] **Step 3: 写最小实现**

给 `context.py` 增加互斥 `--coordinator`、`--brief` 参数；协调器路径仅解析 `agent_loop.validate_artifact("brief", ...)` 通过的 JSON，拒绝绝对路径、目录逃逸、重复路径和不存在文件。默认预算写为 `14665` B；仅有非空中文 `context_overage_approval` 才允许超限，并在 bundle 中列出原因。常规 `context.py` 行为保持不变。

- [ ] **Step 4: 运行通过测试与边界检查**

Run: `python3 -m unittest test_tools.ToolTests.test_context_coordinator_uses_only_brief_files_and_enforces_budget -v`

Expected: PASS。

Run: `python3 scripts/context.py "系统架构和组件边界" --top 3`

Expected: 退出码 0，保留既有常规检索输出。

- [ ] **Step 5: Commit**

```bash
git add scripts/context.py scripts/agent_loop.py templates/layout-v2/config.json test_tools.py
git commit -m "feat: 按 brief 生成受预算约束的协调器上下文"
```

### Task 4: 分发中文工件模板并 lint 人读文本

**Files:**
- Create: `templates/project/agent-loop/root-envelope.md`
- Create: `templates/project/agent-loop/brief.json`
- Create: `templates/project/agent-loop/review-package.json`
- Create: `templates/project/agent-loop/review.json`
- Create: `templates/project/agent-loop/receipt.json`
- Modify: `base-manifest.json`
- Modify: `scripts/agent_loop.py`
- Modify: `test_tools.py`

**Interfaces:**
- Consumes: `lint_human_text(path: Path, fixed_tokens: set[str]) -> list[str]`。
- Produces: CLI `python3 .ai/base/scripts/agent_loop.py lint --root .ai/project/agent-loop`；每个模板均含 `message_zh` 或中文 Markdown 正文。

- [ ] **Step 1: 写失败中文 lint 测试**

新增 `test_agent_loop_lint_requires_chinese_human_text`：英文 `message_zh: "review failed"` 应失败且指出路径；`message_zh: "审查失败：缺少单元测试"` 应通过；`BLOCKED`、`gpt-5.6-terra`、`tree_or_commit` 单独出现不得触发英文误报。另断言 fresh adopt 后五个模板存在。

- [ ] **Step 2: 运行失败测试**

Run: `python3 -m unittest test_tools.ToolTests.test_agent_loop_lint_requires_chinese_human_text -v`

Expected: FAIL，因为模板和 `lint` 子命令不存在。

- [ ] **Step 3: 写最小实现**

五个模板使用稳定英文 JSON keys、中文值与 `message_zh`；`receipt.json` 预填全部 schema key。`lint_human_text` 对 Markdown 正文和所有 `*_zh` 值要求至少一个汉字；仅含固定常量的机器字段跳过。CLI 遍历 `.md`/`.json` 并以中文错误汇总。把所有模板加入 create-only manifest，目标为 `.ai/project/agent-loop/`。

- [ ] **Step 4: 运行通过测试与安装检查**

Run: `python3 -m unittest test_tools.ToolTests.test_agent_loop_lint_requires_chinese_human_text -v`

Expected: PASS。

Run: `python3 scripts/agent_loop.py lint --root templates/project/agent-loop`

Expected: 退出码 0，输出“中文文本检查通过”。

- [ ] **Step 5: Commit**

```bash
git add templates/project/agent-loop base-manifest.json scripts/agent_loop.py test_tools.py
git commit -m "feat: 分发中文任务循环工件模板"
```

### Task 5: 更新显式路由与根一次派发契约

**Files:**
- Modify: `extensions/builtin/codex-model-routing/instructions.md`
- Modify: `templates/layout-v2/AGENTS.md`
- Modify: `scripts/adopt.py:349-397`
- Modify: `test_tools.py`

**Interfaces:**
- Consumes: policy `native_worker_dispatch_api`、`dispatch_evidence_fields`、`native_dispatch_states`。
- Produces: 中文派发模板：根只 `spawn_agent` 协调器一次；协调器记录 `dispatch_state`，使用 `followup_task` 回原 implementer；Host 可观测性写入 receipt。

- [ ] **Step 1: 写失败契约测试**

新增 `test_installed_routing_declares_single_root_dispatch_and_no_default_fallback`：安装后的 instructions 同时含“根主流程只一次”“协调器”“原 implementer”“单 reviewer”“最终 verifier-release”；仍含 `not_attempted`、`request_error`、`created` 与两次上限；不含“默认 CLI fallback”或“根主线程直接修复”。断言 AGENTS bootstrap 不超过 16 行且包含按需 `context.py --coordinator` 指引。

- [ ] **Step 2: 运行失败测试**

Run: `python3 -m unittest test_tools.ToolTests.test_installed_routing_declares_single_root_dispatch_and_no_default_fallback -v`

Expected: FAIL，因为当前文案未定义协调器循环和短 bootstrap。

- [ ] **Step 3: 写最小实现**

把 extension 时序改为“根一次派发 Terra 协调器 → 协调器 preflight/task loop → reviewer（仅中风险）→ verifier/release”；保留现有 native-only、显式模型、实际模型不伪造、两次调用和可见性规则。压缩模板 AGENTS 与 `integrate_existing_agents` 的注入块为相同的短中文入口，详细规则只链接扩展和工件模板。

- [ ] **Step 4: 运行通过测试**

Run: `python3 -m unittest test_tools.ToolTests.test_installed_routing_declares_single_root_dispatch_and_no_default_fallback -v`

Expected: PASS。

Run: `python3 -m unittest test_tools.py -v`

Expected: PASS。

- [ ] **Step 5: Commit**

```bash
git add extensions/builtin/codex-model-routing/instructions.md templates/layout-v2/AGENTS.md scripts/adopt.py test_tools.py
git commit -m "docs: 定义协调器任务循环与根一次派发"
```

### Task 6: 把 reviewer、修复与最终验证固化为可检查回执

**Files:**
- Modify: `scripts/agent_loop.py`
- Modify: `templates/project/agent-loop/review.json`
- Modify: `templates/project/agent-loop/receipt.json`
- Modify: `test_tools.py`

**Interfaces:**
- Consumes: `review` with `brief_conforms`, `quality_passed`, `decision`, `implementer_worker_id`；`receipt.dispatch.worker_id`。
- Produces: `validate_review_cycle(review: dict, receipt: dict) -> list[str]`。

- [ ] **Step 1: 写失败循环测试**

新增 `test_agent_loop_requires_single_reviewer_dual_decision_and_original_repairer`：review 缺 `brief_conforms` 或 `quality_passed` 必失败；`decision="return"` 时 receipt 的 `next_action.worker_id` 与 `implementer_worker_id` 不同必失败；`decision="approve"` 且 reviewer 数为 2 必失败；全局 verifier receipt 若未有同 tree/digest 局部验证或重新验证记录必失败。

- [ ] **Step 2: 运行失败测试**

Run: `python3 -m unittest test_tools.ToolTests.test_agent_loop_requires_single_reviewer_dual_decision_and_original_repairer -v`

Expected: FAIL，因为 `validate_review_cycle` 尚不存在。

- [ ] **Step 3: 写最小实现**

`validate_review_cycle` 只检查文件化证据，不调用 `followup_task`：中风险的 `reviewer_worker_ids` 长度必须为 1；通过要求两个布尔值均真；退回要求下一执行者等于原 implementer；最终 verifier 的 `verification.mode` 只允许 `reused`（双键匹配）或 `executed`（有 quick、full、退出码）。普通风险允许无 reviewer。

- [ ] **Step 4: 运行通过测试**

Run: `python3 -m unittest test_tools.ToolTests.test_agent_loop_requires_single_reviewer_dual_decision_and_original_repairer -v`

Expected: PASS。

Run: `python3 -m unittest test_tools.py -v`

Expected: PASS。

- [ ] **Step 5: Commit**

```bash
git add scripts/agent_loop.py templates/project/agent-loop/review.json templates/project/agent-loop/receipt.json test_tools.py
git commit -m "feat: 校验审查修复和最终验证回执"
```

### Task 7: 覆盖安装迁移、定制保留与 fresh-project E2E

**Files:**
- Modify: `scripts/adopt.py`
- Modify: `test_tools.py`
- Modify: `templates/layout-v2/config.json`

**Interfaces:**
- Consumes: v2 项目配置和 legacy 配置；用户 profile、未知 policy、用户 verification 命令。
- Produces: 幂等 `adopt.py --update`，补全 agent-loop 目录、预算与单测命令但不替换定制值。

- [ ] **Step 1: 写失败迁移测试**

新增 `test_update_adds_agent_loop_contract_without_overwriting_customization`：首次 adopt 后删除 agent-loop 模板、删除 quick 的 unittest；写入 `verification.quick=["echo custom"]`、`profiles.mechanical.model="custom-model"`、`policy.project_custom_dispatch_label="keep-me"`；先 dry-run 断言文件不变，后 `--update` 断言工件恢复、unittest 加回、custom 命令/profile/未知键保留；再次 update 断言字节不变。

- [ ] **Step 2: 运行失败测试**

Run: `python3 -m unittest test_tools.ToolTests.test_update_adds_agent_loop_contract_without_overwriting_customization -v`

Expected: FAIL，因为 create-only 目录与更新合并尚未覆盖新契约。

- [ ] **Step 3: 写最小实现**

扩展 manifest 与 update 路径，使 `.ai/project/agent-loop/` 缺失模板只补缺失文件；调用 Task 1 合并函数；不重写用户已编辑的工件，输出“保留项目文件”。dry-run 仅报告 actions；更新后调用现有 `memory_check.py` 的必要文件检查。

- [ ] **Step 4: 运行通过测试与 E2E 集合**

Run: `python3 -m unittest test_tools.ToolTests.test_update_adds_agent_loop_contract_without_overwriting_customization -v`

Expected: PASS。

Run: `python3 -m unittest test_tools.py -v`

Expected: PASS，包含 fresh-project 故障/修复门禁和迁移幂等测试。

- [ ] **Step 5: Commit**

```bash
git add scripts/adopt.py templates/layout-v2/config.json test_tools.py base-manifest.json
git commit -m "feat: 迁移任务循环契约并保留项目定制"
```

### Task 8: 增加基准记录与 Host E2E 边界

**Files:**
- Create: `scripts/benchmark_agent_loop.py`
- Create: `examples/agent-loop-host-e2e.md`
- Modify: `test_tools.py`
- Modify: `README.md`

**Interfaces:**
- Consumes: `--sample-dir`、`--brief`、`--output`。
- Produces: JSON `{context_bundle_bytes, context_bundle_chars, local_command_wall_seconds, command_count, host_evidence_status}`；Host checklist 不产生伪造事件。

- [ ] **Step 1: 写失败基准测试**

新增 `test_agent_loop_benchmark_reports_local_metrics_without_token_claim`：使用临时 brief/sample 运行脚本，断言 JSON 有五个字段、`host_evidence_status == "not_observed"`、无 `token_cost`、无 `price`；对超过 14,665 B 的 bundle 断言退出码 1 与中文预算错误。

- [ ] **Step 2: 运行失败测试**

Run: `python3 -m unittest test_tools.ToolTests.test_agent_loop_benchmark_reports_local_metrics_without_token_claim -v`

Expected: FAIL，因为基准脚本不存在。

- [ ] **Step 3: 写最小实现**

脚本调用 Task 3 的 bundle 函数，使用 `time.monotonic()` 测本地命令，不读取模型、网络或价格。Host E2E 文档列出人工/Host 自动检查：`spawn_agent` 事件、显式 model/effort/fork、根只创建协调器、实际模型可观测时比对、不可观测时记录。README 仅链接脚本和边界，不声称性能或 Token 改善。

- [ ] **Step 4: 运行通过测试**

Run: `python3 -m unittest test_tools.ToolTests.test_agent_loop_benchmark_reports_local_metrics_without_token_claim -v`

Expected: PASS。

Run: `python3 scripts/benchmark_agent_loop.py --help`

Expected: 退出码 0；帮助为中文且没有价格参数。

- [ ] **Step 5: Commit**

```bash
git add scripts/benchmark_agent_loop.py examples/agent-loop-host-e2e.md README.md test_tools.py
git commit -m "feat: 记录任务循环本地基准和 Host E2E 边界"
```

### Task 9: 文档记忆收口与最终验证

**Files:**
- Modify: `docs/architecture.md`
- Modify: `docs/operations.md`
- Modify: `feedback/lessons.md`
- Modify: `tasks/current.md`
- Modify: `CHANGELOG.md`

**Interfaces:**
- Consumes: Tasks 1–8 的已通过验证、tree、命令与基准 JSON。
- Produces: 当前架构/运维/经验事实；完成任务可归档记录。

- [ ] **Step 1: 写失败文档契约测试**

新增 `test_agent_loop_documentation_records_verified_boundaries`：在所有实现通过后，断言 architecture 记录“工件 schema 与收据复用”，operations 记录 quick/full 与 Host E2E 证据边界，lessons 记录“配置映射不等于实际模型”，CHANGELOG 有版本条目；禁止任何文档声称本地 Python 已验证 Host 创建或实际模型。

- [ ] **Step 2: 运行失败测试**

Run: `python3 -m unittest test_tools.ToolTests.test_agent_loop_documentation_records_verified_boundaries -v`

Expected: FAIL，因为当前长期文档未记录本实现的最终事实。

- [ ] **Step 3: 写最小实现与任务收口**

只写已经由 Tasks 1–8 证明的结论；把未运行的 Host E2E 留在 `feedback/known-issues.md`（若有实际证据）或任务发现区。将 `tasks/current.md` 状态改为“完成”，填写验证命令/结果和变更摘要，运行 `python3 scripts/archive_task.py`；模板仓库会 reset current task，不生成历史归档。更新 CHANGELOG 版本说明。

- [ ] **Step 4: 运行最终验证**

Run: `python3 scripts/verify.py --profile quick`

Expected: PASS，且输出 `unittest discover`。

Run: `python3 scripts/verify.py --profile full`

Expected: PASS，且输出 `unittest discover` 与 `compileall`。

Run: `python3 -m unittest test_tools.py -v`

Expected: PASS。

Run: `python3 scripts/memory_check.py`

Expected: 0 errors；任务已按模板仓库规则 reset。

- [ ] **Step 5: Commit**

```bash
git add docs/architecture.md docs/operations.md feedback/lessons.md tasks/current.md CHANGELOG.md test_tools.py
git commit -m "docs: 收口任务循环实现与验证证据"
```

## 规格覆盖自审

| 规格要求 | 计划任务 |
|---|---|
| quick/full 漏单测修复与新项目 E2E | 1、7、9 |
| 轻量 bootstrap、按需上下文、14,665 B 门槛 | 3、5、8 |
| 中文强制与 lint | 4 |
| brief/review package/receipt schema 与 tree/config 复用 | 2、4、6 |
| 显式模型、无默认 fallback、实际模型可观测边界 | 2、5、8 |
| Terra coordinator、单 reviewer 双判定、原 implementer 修复、最终 verifier | 5、6 |
| 迁移兼容、基准、记忆收口 | 7、8、9 |
| 无运行时价格模块 | 全局约束、8 |

未覆盖项：无。Host 原生派发和实际模型只能按 Task 8 的 Host E2E 检查，未被本地 Python 测试虚假覆盖。

## 计划自审

- 占位符：无未完成标记；每项有精确路径、接口、失败测试、命令、最小实现、通过标准和 commit。
- 类型一致性：全部任务使用 `verification_config_digest`、`tree_or_commit`、`message_zh`、`dispatch`、`implementer_worker_id` 与 `reviewer_worker_ids`；定义先于使用。
- 范围：没有运行时价格、模型计费、Host API 调用、生产发布或未授权接口破坏。
