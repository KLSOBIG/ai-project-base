from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable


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

    def adopt(self, target: Path) -> subprocess.CompletedProcess[str]:
        return self.run_tool("scripts/adopt.py", str(target))

    def test_memory_check_base_passes(self) -> None:
        result = self.run_tool("scripts/memory_check.py")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("汇总：0 error(s), 0 warning(s)", result.stdout)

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

    def test_context_excludes_archived_tasks_unless_requested(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            archive = target / "tasks/archive/2026/07/TASK-108.md"
            archive.parent.mkdir(parents=True, exist_ok=True)
            archive.write_text("# 历史退款任务\n\n特殊词：退款火星标记\n", encoding="utf-8")

            normal = self.run_tool("scripts/context.py", "退款火星标记", cwd=target)
            self.assertEqual(normal.returncode, 0, normal.stdout)
            self.assertNotIn("tasks/archive/2026/07/TASK-108.md", normal.stdout)

            history = self.run_tool("scripts/context.py", "TASK-108 的历史任务", cwd=target)
            self.assertEqual(history.returncode, 0, history.stdout)
            self.assertIn("tasks/archive/2026/07/TASK-108.md", history.stdout)

    def test_verify_lists_profiles(self) -> None:
        result = self.run_tool("scripts/verify.py", "--profile", "quick", "--list")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("memory_check.py", result.stdout)

    def test_archive_completed_task_and_create_month_index(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            current = target / "tasks/current.md"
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
            before = self.run_tool("scripts/memory_check.py", cwd=target)
            self.assertEqual(before.returncode, 0, before.stdout)
            self.assertIn("当前任务已完成但尚未归档", before.stdout)

            result = self.run_tool("scripts/archive_task.py", "--date", "2026-07-24", cwd=target)
            self.assertEqual(result.returncode, 0, result.stdout)
            archived = target / "tasks/archive/2026/07/TASK-108.md"
            index = target / "tasks/archive/2026/07/README.md"
            self.assertTrue(archived.is_file())
            self.assertIn("归档日期：2026-07-24", archived.read_text(encoding="utf-8"))
            self.assertIn("TASK-108：实现订单退款幂等。", index.read_text(encoding="utf-8"))
            reset = current.read_text(encoding="utf-8")
            self.assertIn("ID：TASK-XXX", reset)
            self.assertIn("日期：2026-07-24", reset)

            after = self.run_tool("scripts/memory_check.py", cwd=target)
            self.assertEqual(after.returncode, 0, after.stdout)
            self.assertNotIn("当前任务已完成但尚未归档", after.stdout)

    def test_memory_check_reports_duplicate_heading_and_bad_decision_status(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            adopted = self.adopt(target)
            self.assertEqual(adopted.returncode, 0, adopted.stdout)
            (target / "feedback/lessons.md").write_text(
                "# 已验证经验\n\n## Maven 内存\n\nA\n\n## Maven 内存\n\nB\n",
                encoding="utf-8",
            )
            decision = target / "docs/decisions/0001-test.md"
            decision.write_text("# Decision 0001\n\n- 状态：unknown\n", encoding="utf-8")
            result = self.run_tool("scripts/memory_check.py", cwd=target)
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("重复标题", result.stdout)
            self.assertIn("未知 Decision 状态", result.stdout)

    def test_adopt_and_safe_update_with_memory_config_migration(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "project"
            first = self.adopt(target)
            self.assertEqual(first.returncode, 0, first.stdout)
            self.assertTrue((target / "AGENTS.md").is_file())
            self.assertTrue((target / "scripts/archive_task.py").is_file())
            self.assertEqual((target / ".ai-base-version").read_text(encoding="utf-8").strip(), "1.1.0")

            architecture = target / "docs/architecture.md"
            architecture.write_text("# 自定义架构\n", encoding="utf-8")
            protocol = target / "docs/ai-protocol.md"
            protocol.write_text("old managed file\n", encoding="utf-8")
            config_path = target / "ai-project.json"
            config = json.loads(config_path.read_text(encoding="utf-8"))
            config["memory"].pop("thresholds", None)
            config["memory"]["required_files"] = [
                item for item in config["memory"]["required_files"] if item != "docs/memory-maintenance.md"
            ]
            config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

            update = self.run_tool("scripts/adopt.py", str(target), "--update")
            self.assertEqual(update.returncode, 0, update.stdout)
            self.assertEqual(architecture.read_text(encoding="utf-8"), "# 自定义架构\n")
            self.assertIn("AI 开发与记忆协议", protocol.read_text(encoding="utf-8"))
            self.assertTrue((target / "docs/memory-maintenance.md").is_file())

            updated_config = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertEqual(updated_config["project"]["name"], "project")
            self.assertEqual(updated_config["verification"]["quick"], ["{python} scripts/memory_check.py"])
            self.assertIn("thresholds", updated_config["memory"])
            self.assertIn("docs/memory-maintenance.md", updated_config["memory"]["required_files"])

            check = self.run_tool("scripts/memory_check.py", cwd=target)
            self.assertEqual(check.returncode, 0, check.stdout)
            verify = self.run_tool("scripts/verify.py", "--profile", "quick", cwd=target)
            self.assertEqual(verify.returncode, 0, verify.stdout)


if __name__ == "__main__":
    unittest.main()
