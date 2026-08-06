from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable
sys.path.insert(0, str(ROOT / "scripts"))

from agent_loop import (
    lint_human_text,
    receipt_reusable,
    render_receipt,
    validate_artifact,
    validate_review_cycle,
)


class ToolTests(unittest.TestCase):
    def run_tool(self, *args: str, cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [PYTHON, *args],
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )

    def adopt(self, target: Path, *args: str) -> subprocess.CompletedProcess[str]:
        return self.run_tool("scripts/adopt.py", str(target), *args)

    def project_tool(
        self, target: Path, name: str, *args: str
    ) -> subprocess.CompletedProcess[str]:
        return self.run_tool(f".ai/base/scripts/{name}", *args, cwd=target)

    def config_path(self, target: Path) -> Path:
        return target / ".ai/project/config.json"

    def write(self, target: Path, rel: str, content: str) -> Path:
        path = target / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_manifest_sources_and_packages_are_complete(self) -> None:
        manifest = json.loads((ROOT / "base-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["schema_version"], 2)
        managed = manifest["managed"]
        self.assertEqual(
            [entry["source"] for entry in managed if not (ROOT / entry["source"]).is_file()],
            [],
        )
        packages = {entry["package"] for entry in managed}
        consumers = [*manifest["create_only"]]
        consumers.extend(manifest.get("optional", {}).get("ci", []))
        self.assertEqual(
            [entry["package"] for entry in consumers if entry["package"] not in packages],
            [],
        )
        targets = [entry["target"] for entry in managed]
        self.assertEqual(len(targets), len(set(targets)))

    def test_adopt_v2_has_clean_root_and_self_contained_package(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)

            root_names = {path.name for path in target.iterdir()}
            self.assertEqual(
                root_names, {".ai", ".gitignore", "AGENTS.md", "README.md", "tests"}
            )
            self.assertTrue((target / "tests/__init__.py").is_file())
            self.assertFalse((target / ".github").exists())
            self.assertFalse((target / "scripts").exists())
            self.assertFalse((target / "docs").exists())
            self.assertFalse((target / "tasks").exists())
            self.assertFalse((target / "feedback").exists())
            self.assertFalse((target / "ai-project.json").exists())
            self.assertIn(
                ".ai/base/scripts/__pycache__/",
                (target / ".gitignore").read_text(encoding="utf-8"),
            )

            architecture = (target / ".ai/project/memory/architecture.md").read_text(
                encoding="utf-8"
            )
            lessons = (target / ".ai/project/feedback/lessons.md").read_text(
                encoding="utf-8"
            )
            config = json.loads(self.config_path(target).read_text(encoding="utf-8"))
            self.assertNotIn("基座协议扩展", architecture)
            self.assertNotIn("分发清单必须验证源文件存在", lessons)
            self.assertEqual(config["schema_version"], 2)
            self.assertFalse(config["project"]["template_repository"])

            installed_manifest = json.loads(
                (target / ".ai/base/manifest.json").read_text(encoding="utf-8")
            )
            missing_packages = [
                entry["package"]
                for entry in installed_manifest["managed"]
                if not (target / ".ai/base" / entry["package"]).is_file()
            ]
            self.assertEqual(missing_packages, [])

    def test_installed_package_can_adopt_another_project(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            first = Path(temp) / "first"
            second = Path(temp) / "second"
            adopted = self.adopt(first)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)

            redistributed = self.run_tool(
                str(first / ".ai/base/scripts/adopt.py"), str(second), cwd=first
            )
            self.assertEqual(redistributed.returncode, 0, redistributed.stdout)
            self.assertTrue((second / ".ai/base/manifest.json").is_file())
            self.assertTrue((second / ".ai/project/config.json").is_file())

    def test_ci_is_optional(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            without_ci = Path(temp) / "without-ci"
            with_ci = Path(temp) / "with-ci"
            self.assertEqual(self.adopt(without_ci).returncode, 0)
            result = self.adopt(with_ci, "--with-ci")
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertFalse((without_ci / ".github").exists())
            self.assertTrue(
                (with_ci / ".github/workflows/ai-project-base.yml").is_file()
            )

    def test_agent_loop_rejects_missing_receipt_model_fields_and_stale_tree(self) -> None:
        receipt = {
            "task_id": "TASK-1",
            "created_by": "implementation worker",
            "created_at_utc": "2026-08-06T00:00:00Z",
            "input_summary_version": "1",
            "status": "completed",
            "tree_or_commit": "abc123",
            "completed": True,
            "files_changed": ["scripts/agent_loop.py"],
            "behavior_changes": ["验证循环工件"],
            "risk_hunks": [],
            "verification": [{"command": "python3 test_tools.py -v", "status": "passed"}],
            "risks": [],
            "next_action": "交付",
            "log_path": ".ai-work/workers/task-1.log",
            "verification_config_digest": "digest-1",
            "message_zh": "验证通过。",
            "dispatch": {
                "dispatch_api": "collaboration.spawn_agent",
                "parent_task": "/root",
                "worker_id": "/root/worker",
                "requested_profile": "standard",
                "requested_model": "gpt-5.6-terra",
                "requested_reasoning_effort": "low",
                "actual_model": "不可观测",
                "model_mismatch_status": "不可观测",
                "state": "created",
                "attempts": 1,
            },
        }
        for field in ("requested_model", "actual_model"):
            missing = copy.deepcopy(receipt)
            del missing["dispatch"][field]
            errors = validate_artifact("receipt", missing)
            self.assertTrue(any(field in error and "缺少" in error for error in errors))

        missing_message = copy.deepcopy(receipt)
        del missing_message["message_zh"]
        errors = validate_artifact("receipt", missing_message)
        self.assertTrue(any("message_zh" in error and "缺少" in error for error in errors))

        forged_model = copy.deepcopy(receipt)
        forged_model["dispatch"]["actual_model"] = "gpt-5.6-terra"
        forged_model["dispatch"]["model_mismatch_status"] = "matched"
        errors = validate_artifact("receipt", forged_model)
        self.assertTrue(any("actual_model" in error and "不可观测" in error for error in errors))

        self.assertTrue(receipt_reusable(receipt, "abc123", "digest-1"))
        self.assertFalse(receipt_reusable(receipt, "def456", "digest-1"))
        self.assertFalse(receipt_reusable(receipt, "abc123", "digest-2"))

        rendered = render_receipt({**receipt, "message_zh": "长" * 2001})
        self.assertIn("错误", rendered)
        self.assertLess(len(rendered), 2000)

    def test_agent_loop_lint_requires_chinese_human_text(self) -> None:
        fixed_tokens = {"BLOCKED", "gpt-5.6-terra", "tree_or_commit"}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            english = self.write(root, "english.json", '{"message_zh": "review failed"}\n')
            self.assertTrue(any("english.json" in error for error in lint_human_text(english, fixed_tokens)))

            chinese = self.write(root, "chinese.json", '{"message_zh": "审查失败：缺少单元测试"}\n')
            self.assertEqual(lint_human_text(chinese, fixed_tokens), [])

            markdown = self.write(root, "english.md", "# 中文标题\n\nreview failed\n")
            self.assertTrue(any("english.md" in error for error in lint_human_text(markdown, fixed_tokens)))

            for index, token in enumerate(sorted(fixed_tokens)):
                token_message = self.write(
                    root, f"message-{index}.json", json.dumps({"message_zh": token})
                )
                self.assertTrue(
                    any(f"message-{index}.json" in error for error in lint_human_text(token_message, fixed_tokens))
                )
                machine = self.write(root, f"machine-{index}.json", json.dumps({"value": token}))
                self.assertEqual(lint_human_text(machine, fixed_tokens), [])

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            template_root = target / ".ai/project/agent-loop"
            self.assertEqual(
                sorted(path.name for path in template_root.iterdir()),
                [
                    "brief.json",
                    "receipt.json",
                    "review-package.json",
                    "review.json",
                    "root-envelope.md",
                ],
            )
            lint = self.project_tool(target, "agent_loop.py", "lint", "--root", template_root.as_posix())
            self.assertEqual(lint.returncode, 0, lint.stdout)
            self.assertIn("中文文本检查通过", lint.stdout)

    def test_agent_loop_requires_single_reviewer_dual_decision_and_original_repairer(self) -> None:
        review = {
            "risk_level": "medium",
            "reviewer_worker_ids": ["reviewer-1"],
            "brief_conforms": True,
            "quality_passed": True,
            "decision": "return",
            "implementer_worker_id": "implementer-1",
        }
        receipt = {
            "tree_or_commit": "abc123",
            "verification_config_digest": "digest-1",
            "dispatch": {"worker_id": "implementer-1"},
            "next_action": {"worker_id": "implementer-1"},
        }
        for field in ("brief_conforms", "quality_passed"):
            missing = copy.deepcopy(review)
            del missing[field]
            self.assertTrue(any(field in error for error in validate_review_cycle(missing, receipt)))

        wrong_repairer = copy.deepcopy(receipt)
        wrong_repairer["next_action"]["worker_id"] = "other-worker"
        self.assertTrue(any("原 implementer" in error for error in validate_review_cycle(review, wrong_repairer)))

        too_many_reviewers = copy.deepcopy(review)
        too_many_reviewers["decision"] = "approve"
        too_many_reviewers["reviewer_worker_ids"].append("reviewer-2")
        self.assertTrue(any("单 reviewer" in error for error in validate_review_cycle(too_many_reviewers, receipt)))

        final_receipt = copy.deepcopy(receipt)
        final_receipt["is_final_verifier"] = True
        final_receipt["verification"] = {"mode": "reused"}
        self.assertTrue(any("verification" in error for error in validate_review_cycle(too_many_reviewers, final_receipt)))

        valid_final = copy.deepcopy(receipt)
        valid_final["is_final_verifier"] = True
        valid_final["verification"] = {
            "mode": "reused",
            "tree_or_commit": "abc123",
            "verification_config_digest": "digest-1",
        }
        approved = copy.deepcopy(review)
        approved["decision"] = "approve"
        self.assertEqual(validate_review_cycle(approved, valid_final), [])

    def test_fresh_project_quick_and_full_pass_without_unit_tests(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            self.assertTrue((target / "tests/__init__.py").is_file())

            for profile in ("quick", "full"):
                result = self.project_tool(target, "verify.py", "--profile", profile)
                self.assertEqual(result.returncode, 0, result.stdout)
                self.assertIn("unittest discover", result.stdout)

    def test_fresh_project_quick_and_full_fail_for_failing_unittest(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target, "--with-ci")
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            self.write(target, "tests/__init__.py", "")
            gate = self.write(
                target,
                "tests/test_gate.py",
                """import unittest


class GateTests(unittest.TestCase):
    def test_gate_fails(self) -> None:
        self.assertEqual(1, 2)
""",
            )

            for profile in ("quick", "full"):
                failed = self.project_tool(target, "verify.py", "--profile", profile)
                self.assertEqual(failed.returncode, 1, failed.stdout)
                self.assertIn("unittest discover", failed.stdout)
                self.assertIn("FAIL", failed.stdout)

            gate.write_text(
                gate.read_text(encoding="utf-8").replace(
                    "self.assertEqual(1, 2)", "self.assertEqual(1, 1)"
                )
                + "\n# fixed\n",
                encoding="utf-8",
            )
            for profile in ("quick", "full"):
                passed = self.project_tool(target, "verify.py", "--profile", profile)
                self.assertEqual(passed.returncode, 0, passed.stdout)

    def test_existing_agents_is_preserved_and_integrated_once(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            target.mkdir()
            agents = target / "AGENTS.md"
            agents.write_text("# 业务规则\n\n只能修改 src。\n", encoding="utf-8")

            first = self.adopt(target)
            self.assertEqual(first.returncode, 0, first.stdout)
            content = agents.read_text(encoding="utf-8")
            self.assertIn("# 业务规则", content)
            self.assertIn(".ai/project/config.json", content)
            self.assertIn("`context.py`、完整协议", content)
            self.assertIn("orchestrator-only", content)
            self.assertEqual(content.count("<!-- >>> AI Project Base >>> -->"), 1)

            agents.write_text(
                content.replace(
                    "代码任务采用 orchestrator-only：主线程只做分析、范围与计划、拆分、派发、只读审查、验收和 Git 发布。所有产品、框架、文档与配置写入，测试编写、格式化、构建、测试、验证和失败修复必须派发给工作子线程；主线程不得直接编码、修改文件或执行验证。Host 不支持子线程时必须停止并报告 BLOCKED，不得降级实施。",
                    "旧调度入口。",
                ),
                encoding="utf-8",
            )

            second = self.adopt(target, "--update")
            self.assertEqual(second.returncode, 0, second.stdout)
            updated = agents.read_text(encoding="utf-8")
            self.assertIn("# 业务规则", updated)
            self.assertIn("orchestrator-only", updated)
            self.assertNotIn("旧调度入口", updated)
            self.assertEqual(updated.count("<!-- >>> AI Project Base >>> -->"), 1)

            third = self.adopt(target, "--update")
            self.assertEqual(third.returncode, 0, third.stdout)
            self.assertEqual(agents.read_text(encoding="utf-8"), updated)

    def test_routing_policy_is_orchestrator_only(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)

            config = json.loads(self.config_path(target).read_text(encoding="utf-8"))
            routing = config["extensions"]["settings"]["codex-model-routing"]
            policy = routing["policy"]
            self.assertTrue(policy["orchestrator_only"])
            self.assertTrue(policy["delegate_all_mutations"])
            self.assertTrue(policy["delegate_all_verification"])
            self.assertEqual(policy["unavailable_behavior"], "block")
            self.assertEqual(policy["native_worker_strategy"], "prefer")
            self.assertEqual(policy["cli_worker_fallback"], "notify_and_confirm")
            self.assertTrue(policy["require_native_when_user_requests_visibility"])
            self.assertEqual(policy["worker_progress_reporting"], "required")
            self.assertEqual(
                policy["native_worker_dispatch_api"], "collaboration.spawn_agent"
            )
            self.assertEqual(policy["independent_thread_worker_fallback"], "forbidden")
            self.assertTrue(policy["require_explicit_worker_profile"])
            self.assertTrue(policy["require_explicit_worker_model_and_reasoning_effort"])
            self.assertEqual(policy["worker_fork_turns"], "none_or_positive_integer")
            self.assertEqual(
                policy["dispatch_evidence_fields"],
                [
                    "dispatch_api",
                    "parent_task",
                    "worker_id",
                    "requested_profile",
                    "requested_model",
                    "requested_reasoning_effort",
                    "actual_model",
                    "model_mismatch_status",
                ],
            )
            self.assertEqual(
                policy["model_mismatch_behavior"],
                "block_unless_user_approved_upgrade",
            )
            self.assertEqual(policy["orchestrator_context_mode"], "minimal")
            self.assertEqual(
                policy["orchestrator_diff_mode"], "stat_receipt_and_risk_hunks"
            )
            self.assertEqual(policy["review_strategy"], "risk_tiered")
            self.assertEqual(
                policy["verification_reuse"], "same_tree_and_verification_config"
            )
            self.assertTrue(policy["authorized_release_worker_git_publish"])
            self.assertEqual(
                policy["followup_route_failure_behavior"],
                "spawn_native_within_budget",
            )
            self.assertEqual(
                policy["native_dispatch_states"],
                ["not_attempted", "request_error", "created"],
            )
            self.assertEqual(policy["native_dispatch_max_attempts"], 2)
            self.assertEqual(policy["native_tool_route_correction_max_attempts"], 2)
            self.assertEqual(policy["native_worker_creation_budget_per_task"], 4)
            self.assertEqual(policy["worker_reuse_strategy"], "followup_first")
            self.assertEqual(
                policy["worker_lifecycle_states"],
                ["created", "running", "completed", "summarized", "released"],
            )
            self.assertEqual(policy["worker_summary_max_chars"], 2000)
            self.assertEqual(policy["worker_log_directory"], ".ai/work/workers")
            self.assertNotIn("default_delegate_implementation", policy)
            self.assertNotIn("direct_max_implementation_files", policy)
            self.assertNotIn("mandatory_delegate_implementation_files", policy)
            self.assertNotIn("mandatory_delegate_modules", policy)
            self.assertEqual(routing["profiles"]["standard"]["reasoning_effort"], "low")
            self.assertNotEqual(routing["profiles"]["critical"]["model"], "gpt-5.6-sol")

            instructions = (
                target
                / ".ai/base/extensions/builtin/codex-model-routing/instructions.md"
            ).read_text(encoding="utf-8")
            self.assertIn("主线程不得执行以下实际工作", instructions)
            self.assertIn("停止并报告 `BLOCKED`", instructions)
            self.assertIn("不能用 Python 单测证明 Host 真的创建了子线程", instructions)
            self.assertIn("role=implementation worker", instructions)
            self.assertIn("role=verifier-release worker", instructions)
            self.assertIn("worker 默认不得再派发", instructions)
            self.assertIn("中风险任务派发独立低成本 reviewer", instructions)
            self.assertIn("原生 multi-agent API", instructions)
            self.assertIn("用户明确要求可见子智能体", instructions)
            self.assertIn("commentary", instructions)
            self.assertIn("`not_attempted`", instructions)
            self.assertIn("`request_error`", instructions)
            self.assertIn("`created`", instructions)
            self.assertIn("最多尝试两次", instructions)
            self.assertIn("不得因此触发 CLI fallback", instructions)
            self.assertIn("`followup_task`", instructions)
            self.assertIn("每个顶层主任务累计创建", instructions)
            self.assertIn("`released`", instructions)
            self.assertIn("不删除、不归档 Codex UI", instructions)
            self.assertIn("结构化摘要", instructions)
            self.assertIn("连续错误路由", instructions)
            self.assertIn("`create_thread`、独立任务或新会话", instructions)
            self.assertIn("`collaboration.spawn_agent`", instructions)
            self.assertIn("显式传入所选 profile 的 `model` 和 `reasoning_effort`", instructions)
            self.assertIn("`fork_turns` 必须为 `none` 或有限正整数", instructions)
            self.assertIn("实际模型不匹配", instructions)
            self.assertIn("## 高成本主线程最小化", instructions)
            self.assertIn("stat_receipt_and_risk_hunks", instructions)
            self.assertIn("same_tree_and_verification_config", instructions)
            self.assertIn("spawn_native_within_budget", instructions)
            self.assertNotIn("或等价 " + "API", instructions)
            self.assertNotIn("允许直接实施", instructions)

    def test_installed_routing_declares_single_root_dispatch_and_no_default_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)

            instructions = (
                target
                / ".ai/base/extensions/builtin/codex-model-routing/instructions.md"
            ).read_text(encoding="utf-8")
            for phrase in (
                "根主流程只一次",
                "协调器",
                "原 implementer",
                "单 reviewer",
                "最终 verifier-release",
                "not_attempted",
                "request_error",
                "created",
                "最多尝试两次",
            ):
                self.assertIn(phrase, instructions)
            self.assertNotIn("默认 CLI fallback", instructions)
            self.assertNotIn("根主线程直接修复", instructions)

            bootstrap = (target / "AGENTS.md").read_text(encoding="utf-8")
            self.assertLessEqual(len(bootstrap.splitlines()), 16)
            self.assertIn("context.py --coordinator", bootstrap)

    def test_create_thread_and_sol_are_not_valid_worker_routing(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)

            config = json.loads(self.config_path(target).read_text(encoding="utf-8"))
            routing = config["extensions"]["settings"]["codex-model-routing"]
            policy = routing["policy"]
            self.assertEqual(
                policy["native_worker_dispatch_api"], "collaboration.spawn_agent"
            )
            self.assertEqual(policy["independent_thread_worker_fallback"], "forbidden")
            self.assertTrue(
                policy["require_explicit_worker_model_and_reasoning_effort"]
            )
            self.assertEqual(policy["worker_fork_turns"], "none_or_positive_integer")
            self.assertTrue(
                all(
                    profile["model"] != "gpt-5.6-sol"
                    for profile in routing["profiles"].values()
                )
            )
            lessons = (ROOT / "feedback/lessons.md").read_text(encoding="utf-8")
            self.assertIn("`create_thread`", lessons)
            self.assertIn("`GPT-5.6 Sol`", lessons)

    def test_marker_only_agents_update_has_no_leading_blank_lines(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            target.mkdir()
            self.write(
                target,
                "AGENTS.md",
                "<!-- >>> AI Project Base >>> -->\n旧入口。\n<!-- <<< AI Project Base <<< -->\n",
            )

            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            content = (target / "AGENTS.md").read_text(encoding="utf-8")
            self.assertTrue(content.startswith("<!-- >>> AI Project Base >>> -->"))
            self.assertIn("orchestrator-only", content)
            self.assertNotIn("旧入口", content)

    def test_existing_agents_with_protocol_path_but_no_marker_is_integrated(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            target.mkdir()
            self.write(
                target,
                "AGENTS.md",
                "# 项目规则\n\n请读取 .ai/base/protocol/ai-protocol.md。\n",
            )

            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            content = (target / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("# 项目规则", content)
            self.assertIn("<!-- >>> AI Project Base >>> -->", content)
            self.assertIn("orchestrator-only", content)

    def test_memory_check_base_passes(self) -> None:
        result = self.run_tool("scripts/memory_check.py")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("汇总：0 error(s)", result.stdout)

    def test_context_finds_architecture_and_writes_bundle(self) -> None:
        bundle = ROOT / ".ai-work" / "test-context.md"
        if bundle.exists():
            bundle.unlink()
        result = self.run_tool(
            "scripts/context.py",
            "系统架构和组件边界",
            "--bundle",
            bundle.relative_to(ROOT).as_posix(),
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("docs/architecture.md", result.stdout)
        self.assertTrue(bundle.is_file())
        self.assertIn("临时上下文包", bundle.read_text(encoding="utf-8"))

    def test_context_coordinator_uses_only_brief_files_and_enforces_budget(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            brief_path = self.write(
                target,
                "brief.json",
                json.dumps(
                    {
                        "task_id": "TASK-3",
                        "created_by": "coordinator",
                        "created_at_utc": "2026-08-06T00:00:00Z",
                        "input_summary_version": "1",
                        "status": "ready",
                        "goal": "限制协调器上下文",
                        "scope": ["context"],
                        "tests": ["unittest"],
                        "budget": "small",
                        "context_files": [
                            ".ai/project/tasks/current.md",
                            ".ai/project/config.json",
                        ],
                        "context_byte_limit": 14665,
                        "context_overage_approval": "",
                    },
                    ensure_ascii=False,
                ),
            )
            bundle = ".ai/work/coordinator.md"

            result = self.project_tool(
                target,
                "context.py",
                "--coordinator",
                "--brief",
                brief_path.relative_to(target).as_posix(),
                "--bundle",
                bundle,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            content = (target / bundle).read_text(encoding="utf-8")
            self.assertIn(".ai/project/tasks/current.md", content)
            self.assertIn(".ai/project/config.json", content)
            self.assertNotIn("## `README.md`", content)
            self.assertNotIn("## `.ai/base/protocol/ai-protocol.md`", content)
            self.assertIn("已读文件", content)
            self.assertIn("总字节", content)
            self.assertIn("预算", content)
            self.assertIn("超限原因", content)

            config_path = self.config_path(target)
            config = json.loads(config_path.read_text(encoding="utf-8"))
            config["context"]["coordinator_context_byte_limit"] = 1
            config_path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
            brief = json.loads(brief_path.read_text(encoding="utf-8"))
            brief.pop("context_byte_limit")
            brief_path.write_text(json.dumps(brief, ensure_ascii=False), encoding="utf-8")
            denied_bundle = ".ai/work/denied-coordinator.md"
            over_budget = self.project_tool(
                target,
                "context.py",
                "--coordinator",
                "--brief",
                brief_path.relative_to(target).as_posix(),
                "--bundle",
                denied_bundle,
            )
            self.assertEqual(over_budget.returncode, 1, over_budget.stdout)
            self.assertIn("上下文超出预算", over_budget.stdout)
            self.assertFalse((target / denied_bundle).exists())
            self.assertNotIn(".ai/project/config.json", over_budget.stdout)

    def test_agent_loop_benchmark_reports_local_metrics_without_token_claim(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            brief_path = self.write(
                target,
                "benchmark-brief.json",
                json.dumps(
                    {
                        "task_id": "TASK-8",
                        "created_by": "benchmark",
                        "created_at_utc": "2026-08-06T00:00:00Z",
                        "input_summary_version": "1",
                        "status": "ready",
                        "goal": "记录本地基准",
                        "scope": ["benchmark"],
                        "tests": ["unittest"],
                        "budget": "local",
                        "context_files": [".ai/project/tasks/current.md"],
                        "context_byte_limit": 14665,
                        "context_overage_approval": "",
                        "local_commands": [f"{PYTHON} -c \"pass\""],
                    },
                    ensure_ascii=False,
                ),
            )
            output = target / "metrics.json"
            result = self.run_tool(
                "scripts/benchmark_agent_loop.py",
                "--sample-dir",
                str(target),
                "--brief",
                str(brief_path),
                "--output",
                str(output),
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            metrics = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(
                set(metrics),
                {
                    "context_bundle_bytes",
                    "context_bundle_chars",
                    "local_command_wall_seconds",
                    "command_count",
                    "host_evidence_status",
                },
            )
            self.assertEqual(metrics["host_evidence_status"], "not_observed")
            self.assertNotIn("token_cost", metrics)
            self.assertNotIn("price", metrics)

            config_path = self.config_path(target)
            config = json.loads(config_path.read_text(encoding="utf-8"))
            config["context"]["coordinator_context_byte_limit"] = 1
            config_path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
            brief = json.loads(brief_path.read_text(encoding="utf-8"))
            brief.pop("context_byte_limit")
            brief_path.write_text(json.dumps(brief, ensure_ascii=False), encoding="utf-8")
            over_budget = self.run_tool(
                "scripts/benchmark_agent_loop.py",
                "--sample-dir",
                str(target),
                "--brief",
                str(brief_path),
                "--output",
                str(output),
            )
            self.assertEqual(over_budget.returncode, 1, over_budget.stdout)
            self.assertIn("上下文超出预算", over_budget.stdout)

    def test_agent_loop_documentation_records_verified_boundaries(self) -> None:
        architecture = (ROOT / "docs/architecture.md").read_text(encoding="utf-8")
        operations = (ROOT / "docs/operations.md").read_text(encoding="utf-8")
        lessons = (ROOT / "feedback/lessons.md").read_text(encoding="utf-8")
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("工件 schema 与收据复用", architecture)
        self.assertIn("quick/full", operations)
        self.assertIn("Host E2E", operations)
        self.assertIn("配置映射不等于实际模型", lessons)
        self.assertIn("## 2.6.0", changelog)
        documented = "\n".join((architecture, operations, lessons, changelog))
        self.assertNotIn("本地 Python 已验证 Host 创建", documented)
        self.assertNotIn("本地 Python 已验证实际模型", documented)

    def test_context_uses_v2_memory_and_local_extension_override(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)

            builtin = self.project_tool(target, "context.py", "普通任务")
            self.assertEqual(builtin.returncode, 0, builtin.stdout)
            self.assertIn(
                ".ai/base/extensions/builtin/codex-model-routing/instructions.md",
                builtin.stdout,
            )
            self.assertIn(".ai/project/tasks/current.md", builtin.stdout)

            local = target / ".ai/project/extensions/codex-model-routing"
            local.mkdir(parents=True)
            (local / "extension.json").write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "id": "codex-model-routing",
                        "instructions": "instructions.md",
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (local / "instructions.md").write_text("# 本地成本策略\n", encoding="utf-8")

            overridden = self.project_tool(target, "context.py", "普通任务")
            self.assertEqual(overridden.returncode, 0, overridden.stdout)
            self.assertIn(
                ".ai/project/extensions/codex-model-routing/instructions.md",
                overridden.stdout,
            )
            self.assertNotIn(
                ".ai/base/extensions/builtin/codex-model-routing/instructions.md",
                overridden.stdout,
            )

    def test_invalid_enabled_extension_and_search_path_are_errors(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            config_path = self.config_path(target)
            config = json.loads(config_path.read_text(encoding="utf-8"))
            config["extensions"]["enabled"].append("missing-extension")
            config["extensions"]["search_paths"].insert(0, "../outside")
            config_path.write_text(
                json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )

            check = self.project_tool(target, "memory_check.py")
            self.assertEqual(check.returncode, 1, check.stdout)
            self.assertIn("已启用扩展不存在：missing-extension", check.stdout)
            self.assertIn("扩展搜索路径逃逸项目目录：../outside", check.stdout)

            context = self.project_tool(target, "context.py", "普通任务")
            self.assertEqual(context.returncode, 2, context.stdout)

    def test_context_excludes_v2_archived_tasks_unless_requested(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            rel = ".ai/project/tasks/archive/2026/07/TASK-108.md"
            archive = self.write(target, rel, "# 历史退款任务\n\n特殊词：退款火星标记\n")

            normal = self.project_tool(target, "context.py", "退款火星标记")
            self.assertEqual(normal.returncode, 0, normal.stdout)
            self.assertNotIn(rel, normal.stdout)

            history = self.project_tool(target, "context.py", "TASK-108 的历史任务")
            self.assertEqual(history.returncode, 0, history.stdout)
            self.assertIn(archive.relative_to(target).as_posix(), history.stdout)

    def test_verify_lists_profiles(self) -> None:
        result = self.run_tool("scripts/verify.py", "--profile", "quick", "--list")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("memory_check.py", result.stdout)

    def test_v2_verify_keeps_logs_and_records_under_ai(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            self.write(target, "tests/__init__.py", "")

            result = self.project_tool(
                target, "verify.py", "--profile", "quick", "--record"
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("原始日志：.ai/work/verify/", result.stdout)
            self.assertIn("验证摘要：.ai/project/feedback/runs/", result.stdout)
            self.assertTrue(any((target / ".ai/work/verify").glob("*/summary.json")))
            self.assertTrue(any((target / ".ai/project/feedback/runs").glob("*.md")))
            self.assertFalse((target / ".ai-work").exists())
            self.assertFalse((target / "feedback").exists())

    def test_archive_completed_v2_task_and_create_month_index(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            current = target / ".ai/project/tasks/current.md"
            current.write_text(
                """# 当前任务

## 标识

- ID：TASK-108
- 状态：完成
- 日期：2026-07-20
- 负责人：AI

## 目标

实现订单退款幂等。

## 完成摘要

- 验证通过。
""",
                encoding="utf-8",
            )
            before = self.project_tool(target, "memory_check.py")
            self.assertEqual(before.returncode, 0, before.stdout)
            self.assertIn("当前任务已完成但尚未归档", before.stdout)

            result = self.project_tool(
                target, "archive_task.py", "--date", "2026-07-24"
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            archived = target / ".ai/project/tasks/archive/2026/07/TASK-108.md"
            index = target / ".ai/project/tasks/archive/2026/07/README.md"
            self.assertTrue(archived.is_file())
            self.assertIn("归档日期：2026-07-24", archived.read_text(encoding="utf-8"))
            self.assertIn("TASK-108：实现订单退款幂等。", index.read_text(encoding="utf-8"))
            reset = current.read_text(encoding="utf-8")
            self.assertIn("ID：TASK-XXX", reset)
            self.assertIn("日期：2026-07-24", reset)

    def test_template_repository_resets_without_task_archive(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            config_path = self.config_path(target)
            config = json.loads(config_path.read_text(encoding="utf-8"))
            config["project"]["template_repository"] = True
            config_path.write_text(
                json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            current = target / ".ai/project/tasks/current.md"
            current.write_text(
                """# 当前任务

## 标识

- ID：TASK-CLEAN
- 状态：完成
- 日期：2026-07-30
- 负责人：AI

## 目标

清理模板任务。
""",
                encoding="utf-8",
            )
            result = self.project_tool(
                target, "archive_task.py", "--date", "2026-07-30"
            )
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("reset-only", result.stdout)
            self.assertFalse((target / ".ai/project/tasks/archive/2026").exists())
            self.assertIn("日期：YYYY-MM-DD", current.read_text(encoding="utf-8"))

    def test_memory_check_v2_reports_duplicate_heading_and_bad_decision(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            (target / ".ai/project/feedback/lessons.md").write_text(
                "# 已验证经验\n\n## Maven 内存\n\nA\n\n## Maven 内存\n\nB\n",
                encoding="utf-8",
            )
            decision = target / ".ai/project/memory/decisions/0001-test.md"
            decision.write_text("# Decision 0001\n\n- 状态：unknown\n", encoding="utf-8")
            result = self.project_tool(target, "memory_check.py")
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("重复标题", result.stdout)
            self.assertIn("未知 Decision 状态", result.stdout)

    def test_v2_update_overwrites_base_and_preserves_project(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            first = self.adopt(target)
            self.assertEqual(first.returncode, 0, first.stdout)
            self.assertEqual((target / ".ai/base/VERSION").read_text().strip(), "2.5.0")
            manifest = json.loads(
                (target / ".ai/base/manifest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(manifest["version"], "2.5.0")

            architecture = target / ".ai/project/memory/architecture.md"
            architecture.write_text("# 自定义架构\n", encoding="utf-8")
            protocol = target / ".ai/base/protocol/ai-protocol.md"
            protocol.write_text("old managed file\n", encoding="utf-8")
            config_path = self.config_path(target)
            config = json.loads(config_path.read_text(encoding="utf-8"))
            config["memory"].pop("thresholds", None)
            config["memory"]["required_files"] = ["AGENTS.md"]
            config["verification"]["quick"] = ["echo custom"]
            routing = config["extensions"]["settings"]["codex-model-routing"]
            routing["policy"] = {
                "default_delegate_implementation": True,
                "direct_max_implementation_files": 2,
                "mandatory_delegate_implementation_files": 3,
                "mandatory_delegate_modules": 2,
                "default_implementation_agents": 3,
                "max_parallel_implementation_agents": 4,
                "project_custom_dispatch_label": "keep-me",
            }
            routing["profiles"]["standard"] = {
                "model": "gpt-5.6-terra",
                "reasoning_effort": "medium",
            }
            routing["profiles"]["complex"] = {
                "model": "gpt-5.6-terra",
                "reasoning_effort": "high",
            }
            routing["profiles"]["critical"] = {
                "model": "gpt-5.6-sol",
                "reasoning_effort": "high",
            }
            routing["profiles"]["mechanical"]["model"] = "project-custom-model"
            config_path.write_text(
                json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )

            before_dry_run = config_path.read_text(encoding="utf-8")
            dry_run = self.adopt(target, "--update", "--dry-run")
            self.assertEqual(dry_run.returncode, 0, dry_run.stdout)
            self.assertIn("migrate  .ai/project/config.json defaults", dry_run.stdout)
            self.assertEqual(config_path.read_text(encoding="utf-8"), before_dry_run)

            update = self.adopt(target, "--update")
            self.assertEqual(update.returncode, 0, update.stdout)
            self.assertEqual(architecture.read_text(encoding="utf-8"), "# 自定义架构\n")
            self.assertIn("AI 开发与记忆协议", protocol.read_text(encoding="utf-8"))
            updated = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertEqual(
                updated["verification"]["quick"],
                [
                    "echo custom",
                    "{python} .ai/base/scripts/memory_check.py",
                    "{python} -m unittest discover -s tests -p 'test_*.py'",
                ],
            )
            self.assertIn("thresholds", updated["memory"])
            self.assertIn(".ai/base/protocol/ai-protocol.md", updated["memory"]["required_files"])
            updated_policy = updated["extensions"]["settings"]["codex-model-routing"]["policy"]
            self.assertTrue(updated_policy["orchestrator_only"])
            self.assertTrue(updated_policy["delegate_all_mutations"])
            self.assertTrue(updated_policy["delegate_all_verification"])
            self.assertEqual(updated_policy["unavailable_behavior"], "block")
            self.assertEqual(updated_policy["native_worker_strategy"], "prefer")
            self.assertEqual(updated_policy["cli_worker_fallback"], "notify_and_confirm")
            self.assertTrue(updated_policy["require_native_when_user_requests_visibility"])
            self.assertEqual(updated_policy["worker_progress_reporting"], "required")
            self.assertEqual(
                updated_policy["native_worker_dispatch_api"],
                "collaboration.spawn_agent",
            )
            self.assertEqual(
                updated_policy["independent_thread_worker_fallback"], "forbidden"
            )
            self.assertTrue(updated_policy["require_explicit_worker_profile"])
            self.assertTrue(
                updated_policy["require_explicit_worker_model_and_reasoning_effort"]
            )
            self.assertEqual(
                updated_policy["worker_fork_turns"], "none_or_positive_integer"
            )
            self.assertEqual(
                updated_policy["model_mismatch_behavior"],
                "block_unless_user_approved_upgrade",
            )
            self.assertEqual(
                updated_policy["native_dispatch_states"],
                ["not_attempted", "request_error", "created"],
            )
            self.assertEqual(updated_policy["native_dispatch_max_attempts"], 2)
            self.assertEqual(updated_policy["native_tool_route_correction_max_attempts"], 2)
            self.assertEqual(updated_policy["native_worker_creation_budget_per_task"], 4)
            self.assertEqual(updated_policy["worker_reuse_strategy"], "followup_first")
            self.assertEqual(
                updated_policy["worker_lifecycle_states"],
                ["created", "running", "completed", "summarized", "released"],
            )
            self.assertEqual(updated_policy["worker_summary_max_chars"], 2000)
            self.assertEqual(updated_policy["worker_log_directory"], ".ai/work/workers")
            self.assertNotIn("direct_max_implementation_files", updated_policy)
            self.assertNotIn("mandatory_delegate_implementation_files", updated_policy)
            self.assertEqual(updated_policy["default_implementation_agents"], 3)
            self.assertEqual(updated_policy["max_parallel_implementation_agents"], 4)
            self.assertEqual(updated_policy["project_custom_dispatch_label"], "keep-me")
            updated_profiles = updated["extensions"]["settings"][
                "codex-model-routing"
            ]["profiles"]
            self.assertEqual(updated_profiles["standard"]["reasoning_effort"], "low")
            self.assertEqual(updated_profiles["complex"]["reasoning_effort"], "medium")
            self.assertEqual(updated_profiles["critical"]["model"], "gpt-5.6-terra")
            self.assertEqual(
                updated_profiles["mechanical"]["model"], "project-custom-model"
            )

    def test_update_adds_agent_loop_contract_without_overwriting_customization(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            agent_loop = target / ".ai/project/agent-loop"
            edited_template = agent_loop / "root-envelope.md"
            edited_template.write_text("# 用户定制循环入口\n", encoding="utf-8")
            edited_bytes = edited_template.read_bytes()
            (agent_loop / "receipt.json").unlink()
            config_path = self.config_path(target)
            config = json.loads(config_path.read_text(encoding="utf-8"))
            config["verification"]["quick"] = ["echo custom"]
            routing = config["extensions"]["settings"]["codex-model-routing"]
            routing["profiles"]["mechanical"]["model"] = "custom-model"
            routing["policy"]["project_custom_dispatch_label"] = "keep-me"
            config_path.write_text(
                json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            before = config_path.read_bytes()

            dry_run = self.adopt(target, "--update", "--dry-run")
            self.assertEqual(dry_run.returncode, 0, dry_run.stdout)
            self.assertEqual(config_path.read_bytes(), before)
            self.assertEqual(edited_template.read_bytes(), edited_bytes)
            self.assertFalse((agent_loop / "receipt.json").exists())

            update = self.adopt(target, "--update")
            self.assertEqual(update.returncode, 0, update.stdout)
            self.assertEqual(
                sorted(path.name for path in agent_loop.iterdir()),
                [
                    "brief.json",
                    "receipt.json",
                    "review-package.json",
                    "review.json",
                    "root-envelope.md",
                ],
            )
            self.assertEqual(edited_template.read_bytes(), edited_bytes)
            updated = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertIn("echo custom", updated["verification"]["quick"])
            self.assertIn(
                "{python} -m unittest discover -s tests -p 'test_*.py'",
                updated["verification"]["quick"],
            )
            updated_routing = updated["extensions"]["settings"]["codex-model-routing"]
            self.assertEqual(updated_routing["profiles"]["mechanical"]["model"], "custom-model")
            self.assertEqual(updated_routing["policy"]["project_custom_dispatch_label"], "keep-me")
            self.assertEqual(self.project_tool(target, "memory_check.py").returncode, 0)

            snapshot = {
                path.name: path.read_bytes() for path in agent_loop.iterdir()
            }
            repeated = self.adopt(target, "--update")
            self.assertEqual(repeated.returncode, 0, repeated.stdout)
            self.assertIn("保留项目文件", repeated.stdout)
            self.assertEqual(
                {path.name: path.read_bytes() for path in agent_loop.iterdir()}, snapshot
            )

    def test_v240_update_to_v250_adds_cost_controls_without_overriding_customization(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)

            config_path = self.config_path(target)
            config = json.loads(config_path.read_text(encoding="utf-8"))
            routing = config["extensions"]["settings"]["codex-model-routing"]
            policy = routing["policy"]
            for key in (
                "native_worker_strategy",
                "cli_worker_fallback",
                "require_native_when_user_requests_visibility",
                "worker_progress_reporting",
                "native_worker_dispatch_api",
                "independent_thread_worker_fallback",
                "require_explicit_worker_profile",
                "require_explicit_worker_model_and_reasoning_effort",
                "worker_fork_turns",
                "dispatch_evidence_fields",
                "model_mismatch_behavior",
                "orchestrator_context_mode",
                "orchestrator_diff_mode",
                "review_strategy",
                "verification_reuse",
                "authorized_release_worker_git_publish",
                "followup_route_failure_behavior",
                "high_cost_escalation_triggers",
                "native_dispatch_states",
                "native_dispatch_max_attempts",
                "native_tool_route_correction_max_attempts",
                "native_worker_creation_budget_per_task",
                "worker_reuse_strategy",
                "worker_lifecycle_states",
                "worker_summary_max_chars",
                "worker_log_directory",
            ):
                policy.pop(key)
            policy["default_implementation_agents"] = 3
            policy["max_parallel_implementation_agents"] = 4
            policy["native_worker_creation_budget_per_task"] = 7
            policy["worker_summary_max_chars"] = 2500
            routing["profiles"]["standard"] = {
                "model": "project-custom-model",
                "reasoning_effort": "high",
            }
            config_path.write_text(
                json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )

            update = self.adopt(target, "--update")
            self.assertEqual(update.returncode, 0, update.stdout)
            updated = json.loads(config_path.read_text(encoding="utf-8"))
            updated_routing = updated["extensions"]["settings"]["codex-model-routing"]
            updated_policy = updated_routing["policy"]
            self.assertEqual(updated_policy["native_worker_strategy"], "prefer")
            self.assertEqual(updated_policy["cli_worker_fallback"], "notify_and_confirm")
            self.assertTrue(updated_policy["require_native_when_user_requests_visibility"])
            self.assertEqual(updated_policy["worker_progress_reporting"], "required")
            self.assertEqual(
                updated_policy["native_worker_dispatch_api"],
                "collaboration.spawn_agent",
            )
            self.assertEqual(
                updated_policy["independent_thread_worker_fallback"], "forbidden"
            )
            self.assertTrue(updated_policy["require_explicit_worker_profile"])
            self.assertTrue(
                updated_policy["require_explicit_worker_model_and_reasoning_effort"]
            )
            self.assertEqual(
                updated_policy["worker_fork_turns"], "none_or_positive_integer"
            )
            self.assertEqual(
                updated_policy["model_mismatch_behavior"],
                "block_unless_user_approved_upgrade",
            )
            self.assertEqual(updated_policy["orchestrator_context_mode"], "minimal")
            self.assertEqual(
                updated_policy["orchestrator_diff_mode"],
                "stat_receipt_and_risk_hunks",
            )
            self.assertEqual(updated_policy["review_strategy"], "risk_tiered")
            self.assertEqual(
                updated_policy["verification_reuse"],
                "same_tree_and_verification_config",
            )
            self.assertTrue(updated_policy["authorized_release_worker_git_publish"])
            self.assertEqual(
                updated_policy["followup_route_failure_behavior"],
                "spawn_native_within_budget",
            )
            self.assertEqual(
                updated_policy["native_dispatch_states"],
                ["not_attempted", "request_error", "created"],
            )
            self.assertEqual(updated_policy["native_dispatch_max_attempts"], 2)
            self.assertEqual(updated_policy["native_tool_route_correction_max_attempts"], 2)
            self.assertEqual(updated_policy["native_worker_creation_budget_per_task"], 7)
            self.assertEqual(updated_policy["worker_reuse_strategy"], "followup_first")
            self.assertEqual(
                updated_policy["worker_lifecycle_states"],
                ["created", "running", "completed", "summarized", "released"],
            )
            self.assertEqual(updated_policy["worker_summary_max_chars"], 2500)
            self.assertEqual(updated_policy["worker_log_directory"], ".ai/work/workers")
            self.assertEqual(updated_policy["default_implementation_agents"], 3)
            self.assertEqual(updated_policy["max_parallel_implementation_agents"], 4)
            self.assertEqual(
                updated_routing["profiles"]["standard"]["model"], "project-custom-model"
            )

    def test_v240_default_worker_summary_limit_migrates_to_v250(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)

            config_path = self.config_path(target)
            config = json.loads(config_path.read_text(encoding="utf-8"))
            policy = config["extensions"]["settings"]["codex-model-routing"]["policy"]
            policy["worker_summary_max_chars"] = 4000
            config_path.write_text(
                json.dumps(config, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

            update = self.adopt(target, "--update")
            self.assertEqual(update.returncode, 0, update.stdout)
            updated = json.loads(config_path.read_text(encoding="utf-8"))
            updated_policy = updated["extensions"]["settings"]["codex-model-routing"][
                "policy"
            ]
            self.assertEqual(updated_policy["worker_summary_max_chars"], 2000)

    def test_v1_layout_requires_explicit_migration_and_preserves_content(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "legacy-project"
            target.mkdir()
            legacy = json.loads((ROOT / "ai-project.json").read_text(encoding="utf-8"))
            legacy["project"] = {
                "name": "legacy-project",
                "description": "旧项目",
                "template_repository": False,
            }
            legacy["verification"]["quick"] = [
                "{python} scripts/memory_check.py",
                "make test",
            ]
            self.write(
                target,
                "ai-project.json",
                json.dumps(legacy, ensure_ascii=False, indent=2) + "\n",
            )
            self.write(target, "AGENTS.md", "# 自定义旧 AGENTS\n")
            self.write(target, "README.md", "# 业务 README\n")
            self.write(target, "docs/README.md", "# 旧记忆索引\n")
            self.write(target, "docs/architecture.md", "# 订单架构\n")
            self.write(target, "docs/business.md", "# 订单业务\n")
            self.write(target, "docs/operations.md", "# 订单运维\n")
            self.write(target, "docs/decisions/README.md", "# 决策\n")
            self.write(
                target,
                "docs/decisions/0001-order.md",
                "# Decision\n\n- 状态：accepted\n",
            )
            self.write(target, "docs/guide.md", "# 业务指南\n")
            self.write(target, "docs/ai-protocol.md", "legacy managed\n")
            self.write(target, "docs/memory-maintenance.md", "legacy managed\n")
            self.write(target, "tasks/current.md", (ROOT / "tasks/template.md").read_text())
            self.write(target, "tasks/template.md", (ROOT / "tasks/template.md").read_text())
            self.write(target, "tasks/archive/.gitkeep", "")
            self.write(target, "feedback/lessons.md", "# 订单经验\n")
            self.write(target, "feedback/known-issues.md", "# 订单问题\n")
            self.write(target, "feedback/runs/README.md", "# 运行记录\n")
            self.write(target, "extensions/local/custom/extension.json", "{}\n")
            self.write(target, "scripts/context.py", "# legacy managed\n")
            self.write(target, "scripts/custom.sh", "# business script\n")
            self.write(target, "VERSION", "1.3.0\n")
            self.write(target, "base-manifest.json", "{}\n")

            refused = self.adopt(target, "--update")
            self.assertEqual(refused.returncode, 2, refused.stdout)
            self.assertIn("--migrate-layout", refused.stdout)

            dry_run = self.adopt(target, "--migrate-layout", "--dry-run")
            self.assertEqual(dry_run.returncode, 0, dry_run.stdout)
            self.assertIn("docs/architecture.md -> .ai/project/memory/architecture.md", dry_run.stdout)
            self.assertFalse((target / ".ai").exists())

            migrated = self.adopt(target, "--migrate-layout")
            self.assertEqual(migrated.returncode, 0, migrated.stdout)
            self.assertEqual(
                (target / ".ai/project/memory/architecture.md").read_text(),
                "# 订单架构\n",
            )
            self.assertTrue((target / ".ai/project/memory/decisions/0001-order.md").is_file())
            self.assertTrue((target / ".ai/project/extensions/custom/extension.json").is_file())
            self.assertEqual((target / "README.md").read_text(), "# 业务 README\n")
            self.assertTrue((target / "docs/guide.md").is_file())
            self.assertTrue((target / "scripts/custom.sh").is_file())
            self.assertFalse((target / "ai-project.json").exists())
            self.assertFalse((target / "docs/architecture.md").exists())
            self.assertFalse((target / "scripts/context.py").exists())
            self.assertFalse((target / "VERSION").exists())
            self.assertIn(
                "# 自定义旧 AGENTS",
                (target / ".ai/project/migrations/AGENTS.v1.md").read_text(),
            )
            self.assertIn(
                ".ai/base/protocol/ai-protocol.md",
                (target / "AGENTS.md").read_text(),
            )
            config = json.loads(self.config_path(target).read_text(encoding="utf-8"))
            self.assertEqual(config["schema_version"], 2)
            self.assertEqual(config["project"]["name"], "legacy-project")
            self.assertEqual(
                config["verification"]["quick"],
                [
                    "{python} .ai/base/scripts/memory_check.py",
                    "make test",
                    "{python} -m unittest discover -s tests -p 'test_*.py'",
                ],
            )
            check = self.project_tool(target, "memory_check.py")
            self.assertEqual(check.returncode, 0, check.stdout)


if __name__ == "__main__":
    unittest.main()
