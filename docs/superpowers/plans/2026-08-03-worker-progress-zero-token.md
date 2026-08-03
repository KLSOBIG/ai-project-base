# Worker Progress Zero-Token Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Distribute an enforceable repository-side contract that prefers Host lifecycle progress at zero root-model Token cost, then worker-only direct forwarding, then silence.

**Architecture:** Policy defaults declare deterministic progress routing. `adopt.py` migrates legacy defaults while preserving custom policy values. Instructions and docs define Host-only runtime boundaries; Python tests verify distributed configuration, migration, and wording rather than Host behavior.

**Tech Stack:** Python 3.11 standard library, JSON, unittest, Markdown.

---

## File map

- Modify: `ai-project.json`, `templates/layout-v2/config.json` — source and installed default policy.
- Modify: `scripts/adopt.py` — migration-key list and legacy-default conversion.
- Modify: `tests/test_tools.py` — install/update/migration regressions.
- Modify: `extensions/builtin/codex-model-routing/instructions.md`, `AGENTS.md`, `docs/ai-protocol.md`, `README.md`, `docs/architecture.md` — distributed contract.
- Create: `docs/decisions/0009-worker-progress-zero-token-preference.md` — durable routing rationale.

### Task 1: Add failing policy and migration tests

**Files:**
- Modify: `tests/test_tools.py`

- [ ] **Step 1: Add default-policy assertions**

Add beside existing `worker_progress_reporting` assertions:

```python
self.assertEqual(policy["worker_progress_reporting"], "host_lifecycle_zero_token_preferred")
self.assertEqual(
    policy["worker_progress_fallback_order"],
    ["host_lifecycle", "worker_direct", "silent"],
)
self.assertEqual(policy["worker_progress_root_wakeup"], "completion_only")
```

- [ ] **Step 2: Add legacy and custom update cases**

In the update fixture, set legacy `worker_progress_reporting` to `"required"`, remove the two new keys, then assert all three new defaults. Add a separate fixture with `worker_progress_reporting: "project-custom-progress"` and `worker_progress_fallback_order: ["silent"]`; assert update preserves both custom values and adds missing `worker_progress_root_wakeup: "completion_only"`.

- [ ] **Step 3: Run focused failures**

Run: `rtk python3 -m unittest tests.test_tools.AdoptTests.test_routing_policy_is_orchestrator_only tests.test_tools.AdoptTests.test_v240_update_to_v250_adds_cost_controls_without_overriding_customization`

Expected: FAIL because defaults and migration keys are absent.

- [ ] **Step 4: Commit test-first state**

```bash
rtk git add tests/test_tools.py
rtk git commit -m "test: define zero-token worker progress policy"
```

### Task 2: Implement defaults and safe migration

**Files:**
- Modify: `ai-project.json`
- Modify: `templates/layout-v2/config.json`
- Modify: `scripts/adopt.py`

- [ ] **Step 1: Replace each source default**

Replace the old policy entry in both JSON files with:

```json
"worker_progress_reporting": "host_lifecycle_zero_token_preferred",
"worker_progress_fallback_order": ["host_lifecycle", "worker_direct", "silent"],
"worker_progress_root_wakeup": "completion_only",
```

- [ ] **Step 2: Migrate only legacy default values**

Add constants and migration logic in `scripts/adopt.py` so legacy `"required"` becomes the new reporting value, while existing non-default values remain untouched:

```python
LEGACY_WORKER_PROGRESS_REPORTING = "required"
WORKER_PROGRESS_POLICY_KEYS = (
    "worker_progress_reporting",
    "worker_progress_fallback_order",
    "worker_progress_root_wakeup",
)
```

After missing-key fill, replace `policy["worker_progress_reporting"]` only when it equals `LEGACY_WORKER_PROGRESS_REPORTING`; do not replace a non-default value. Include `WORKER_PROGRESS_POLICY_KEYS` in the later-policy fill loop.

- [ ] **Step 3: Run focused tests**

Run: `rtk python3 -m unittest tests.test_tools.AdoptTests.test_routing_policy_is_orchestrator_only tests.test_tools.AdoptTests.test_v240_update_to_v250_adds_cost_controls_without_overriding_customization`

Expected: PASS.

- [ ] **Step 4: Commit implementation**

```bash
rtk git add ai-project.json templates/layout-v2/config.json scripts/adopt.py tests/test_tools.py
rtk git commit -m "feat: prefer zero-token worker progress"
```

### Task 3: Distribute runtime contract and decision

**Files:**
- Modify: `AGENTS.md`
- Modify: `docs/ai-protocol.md`
- Modify: `README.md`
- Modify: `docs/architecture.md`
- Modify: `extensions/builtin/codex-model-routing/instructions.md`
- Create: `docs/decisions/0009-worker-progress-zero-token-preference.md`

- [ ] **Step 1: Replace root intermediate-progress requirement**

In every routing document, state this exact priority:

```text
Host lifecycle event (zero root-model Token)
-> direct worker message only when Host does not wake root
-> silent execution
-> completion receipt wakes root for audit and final report
```

State root must not poll, relay, or generate intermediate progress. State unknown Host capability selects `silent`.

- [ ] **Step 2: Add durable decision**

Create Decision 0009 with accepted status, date `2026-08-03`, alternatives (root commentary, worker direct forwarding, Host lifecycle), selected ordering, migration impact, and explicit Host boundary: repository tests cannot prove token accounting or wakeup behavior.

- [ ] **Step 3: Extend text regression checks**

Assert installed routing instructions contain `host_lifecycle_zero_token_preferred`, `worker_direct`, `silent`, `不得轮询`, and `完成收据`; assert old mandatory root-commentary wording is absent.

- [ ] **Step 4: Run focused documentation tests**

Run: `rtk python3 -m unittest tests.test_tools.AdoptTests.test_routing_policy_is_orchestrator_only`

Expected: PASS.

- [ ] **Step 5: Commit documentation**

```bash
rtk git add AGENTS.md docs/ai-protocol.md README.md docs/architecture.md \
  extensions/builtin/codex-model-routing/instructions.md \
  docs/decisions/0009-worker-progress-zero-token-preference.md tests/test_tools.py
rtk git commit -m "docs: define silent worker progress fallback"
```

### Task 4: Verify distribution and close task

**Files:**
- Modify: `tasks/current.md`

- [ ] **Step 1: Run style and full repository verification**

Run: `rtk git diff --check && rtk python3 scripts/verify.py --profile quick && rtk python3 scripts/verify.py --profile full`

Expected: every command exits 0.

- [ ] **Step 2: Check migration behavior manually**

Run: `rtk python3 -m unittest discover -s tests -p 'test_*.py'`

Expected: PASS; tests demonstrate only repository contract and migration, not Host runtime behavior.

- [ ] **Step 3: Record closure and archive**

Update task evidence with exact verification results, note no runtime Host proof is available, set status to completed, then run:

```bash
rtk python3 scripts/archive_task.py
```

- [ ] **Step 4: Commit task closure**

```bash
rtk git add tasks
rtk git commit -m "docs: close zero-token progress task"
```

## Plan self-review

- **Spec coverage:** Tasks 1–2 cover defaults/migration; Task 3 covers contract, docs, decision, and non-Host boundary; Task 4 covers validation and archive. All five acceptance criteria map to a task.
- **Placeholder scan:** No unfinished markers or unspecified filenames, commands, values, or policy names.
- **Type consistency:** Policy keys and values are identical across test, JSON, migration, and document steps: `worker_progress_reporting`, `worker_progress_fallback_order`, `worker_progress_root_wakeup`; `host_lifecycle`, `worker_direct`, `silent`; `completion_only`.
