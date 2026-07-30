#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import unquote

from _common import (
    find_project_root,
    iter_files,
    load_config,
    read_text,
    relative_path,
    resolve_enabled_extensions,
)


@dataclass
class Finding:
    level: str
    path: str
    line: int | None
    message: str


SECRET_PATTERNS = [
    (re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"), "疑似私钥"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "疑似 AWS Access Key"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"), "疑似 GitHub Token"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"), "疑似 API Key"),
    (re.compile(r"https?://[^\s/:]+:[^\s/@]+@"), "URL 中疑似包含账号密码"),
    (
        re.compile(
            r"(?i)\b(password|passwd|secret|access[_-]?token|api[_-]?key)\b\s*[:=]\s*[\"'][^\"']{12,}[\"']"
        ),
        "疑似硬编码凭据",
    ),
]
SPECULATIVE_WORDS = ("可能是", "猜测", "大概", "待确认", "未经验证", "不确定")
LINK_PATTERN = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
HEADING_PATTERN = re.compile(r"(?m)^(#{2,4})\s+(.+?)\s*$")
DECISION_STATUS_PATTERN = re.compile(r"(?im)^-\s*状态\s*[：:]\s*([A-Za-z_-]+)\s*$")
TASK_STATUS_PATTERN = re.compile(r"(?im)^-\s*(?:状态|status)\s*[：:]\s*(.+?)\s*$")
COMPLETED_STATUSES = {"完成", "已完成", "done", "completed", "complete"}


def line_number(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def normalize_heading(value: str) -> str:
    value = re.sub(r"[`*_~]", "", value).strip().lower()
    value = re.sub(r"^[0-9一二三四五六七八九十]+[.、)）\s-]+", "", value)
    value = re.sub(r"\s+", " ", value)
    return value


def threshold_for(rel: str, thresholds: dict) -> tuple[int | None, str]:
    if rel == "docs/architecture.md" or rel.endswith("/memory/architecture.md") or rel.startswith("docs/architecture/"):
        return int(thresholds.get("architecture_max_lines", 1000)), "架构记忆应拆分模块、删除失效事实，并将历史原因迁移到 Decision"
    if rel == "docs/business.md" or rel.endswith("/memory/business.md") or rel.startswith("docs/business/"):
        return int(thresholds.get("business_max_lines", 1000)), "业务记忆应按领域拆分并只保留当前有效规则"
    if rel == "docs/operations.md" or rel.endswith("/memory/operations.md") or rel.startswith("docs/operations/"):
        return int(thresholds.get("operations_max_lines", 1000)), "运维记忆应按环境或主题拆分并只保留当前有效操作事实"
    if rel == "feedback/lessons.md" or rel.endswith("/feedback/lessons.md") or rel.startswith("feedback/lessons/"):
        return int(thresholds.get("lessons_max_lines", 800)), "经验记忆应合并重复根因、明确适用范围并淘汰失效内容"
    if "/memory/decisions/" in f"/{rel}" or "/tasks/archive/" in f"/{rel}" or rel.startswith("docs/decisions/") or rel.startswith("tasks/archive/"):
        return None, ""
    return int(thresholds.get("generic_max_lines", 1200)), "建议按主题拆分或清理非长期内容"


def duplicate_heading_findings(text: str, rel: str) -> list[Finding]:
    if "/memory/decisions/" in f"/{rel}" or "/tasks/archive/" in f"/{rel}" or rel.startswith("docs/decisions/") or rel.startswith("tasks/archive/"):
        return []
    positions: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for match in HEADING_PATTERN.finditer(text):
        normalized = normalize_heading(match.group(2))
        if normalized:
            positions[normalized].append((line_number(text, match.start()), match.group(2).strip()))
    findings: list[Finding] = []
    for items in positions.values():
        if len(items) < 2:
            continue
        lines = ", ".join(str(item[0]) for item in items)
        findings.append(Finding("warning", rel, items[1][0], f"重复标题“{items[0][1]}”出现在第 {lines} 行，建议 AI 合并或重命名"))
    return findings


def check_decision(text: str, rel: str, statuses: set[str]) -> list[Finding]:
    is_decision = rel.startswith("docs/decisions/") or "/memory/decisions/" in f"/{rel}"
    if not is_decision or rel.endswith(("README.md", "0000-template.md")):
        return []
    match = DECISION_STATUS_PATTERN.search(text)
    if not match:
        return [Finding("warning", rel, None, "Decision 缺少状态；应使用 proposed、accepted、superseded 或 rejected")]
    status = match.group(1).lower()
    if status not in statuses:
        return [Finding("warning", rel, line_number(text, match.start()), f"未知 Decision 状态“{status}”")]
    if status == "superseded" and not re.search(r"(?i)(替代|取代|superseded by|replaced by).*(\d{4}|\.md)", text):
        return [Finding("warning", rel, line_number(text, match.start()), "superseded Decision 应指向替代决策")]
    return []


def check_file(
    path: Path,
    root: Path,
    thresholds: dict,
    project_is_template: bool,
    decision_statuses: set[str],
) -> list[Finding]:
    findings: list[Finding] = []
    text = read_text(path)
    if text is None:
        findings.append(Finding("error", relative_path(path, root), None, "无法按 UTF-8 读取"))
        return findings
    rel = relative_path(path, root)
    lines = text.splitlines()
    max_lines, threshold_message = threshold_for(rel, thresholds)
    if max_lines is not None and len(lines) > max_lines:
        findings.append(Finding("warning", rel, None, f"文件共 {len(lines)} 行，超过阈值 {max_lines}；{threshold_message}"))
    for pattern, description in SECRET_PATTERNS:
        for match in pattern.finditer(text):
            findings.append(Finding("error", rel, line_number(text, match.start()), description))
    durable = rel.startswith(("docs/", "feedback/", ".ai/project/memory/", ".ai/project/feedback/"))
    is_decision = rel.startswith("docs/decisions/") or "/memory/decisions/" in f"/{rel}"
    is_template = rel.endswith("0000-template.md") or rel.endswith("template.md")
    strict_memory = rel in {
        "docs/architecture.md",
        "docs/business.md",
        "docs/operations.md",
        "feedback/lessons.md",
    } or rel.endswith(("/memory/architecture.md", "/memory/business.md", "/memory/operations.md", "/feedback/lessons.md")) or (is_decision and not is_template and not rel.endswith("README.md"))
    if strict_memory:
        for word in SPECULATIVE_WORDS:
            start = 0
            while True:
                index = text.find(word, start)
                if index < 0:
                    break
                findings.append(Finding("warning", rel, line_number(text, index), f"长期记忆含不确定表达“{word}”，请确认后再保留"))
                start = index + len(word)
    project_memory = rel.startswith(("docs/", ".ai/project/memory/"))
    project_task = rel in {"tasks/current.md", ".ai/project/tasks/current.md"}
    if not project_is_template and "待填写" in text and (project_memory or project_task):
        findings.append(Finding("warning", rel, None, "仍包含“待填写”，接入生产项目后应补全"))
    if durable and "Traceback (most recent call last)" in text:
        findings.append(Finding("warning", rel, None, "长期记忆中包含原始 Python Traceback，建议只保留根因和验证结论"))
    findings.extend(duplicate_heading_findings(text, rel))
    findings.extend(check_decision(text, rel, decision_statuses))
    for match in LINK_PATTERN.finditer(text):
        raw_target = match.group(1).strip().split()[0].strip("<>")
        if not raw_target or raw_target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        target = unquote(raw_target.split("#", 1)[0])
        if not target:
            continue
        resolved = (path.parent / target).resolve()
        try:
            resolved.relative_to(root.resolve())
        except ValueError:
            findings.append(Finding("warning", rel, line_number(text, match.start()), f"链接指向项目外部：{target}"))
            continue
        if not resolved.exists():
            findings.append(Finding("error", rel, line_number(text, match.start()), f"本地链接不存在：{target}"))
    return findings


def current_task_warning(root: Path, current_rel: str, enabled: bool) -> Finding | None:
    if not enabled:
        return None
    path = root / current_rel
    text = read_text(path)
    if text is None:
        return None
    match = TASK_STATUS_PATTERN.search(text)
    if not match:
        return None
    status = match.group(1).strip().lower()
    if status in {item.lower() for item in COMPLETED_STATUSES}:
        return Finding("warning", current_rel, line_number(text, match.start()), "当前任务已完成但尚未归档；运行 archive_task.py")
    return None


def git_change_warning(root: Path) -> Finding | None:
    try:
        result = subprocess.run(
            ["git", "diff", "--name-only", "--", "."],
            cwd=root,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    changed = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    code_changed = any(
        path.startswith(("src/", "app/", "server/", "client/"))
        or Path(path).suffix in {".java", ".kt", ".go", ".rs", ".py", ".js", ".ts", ".tsx", ".vue", ".sql"}
        for path in changed
    )
    memory_changed = any(path.startswith(("docs/", "tasks/", "feedback/", ".ai/project/")) or path == "AGENTS.md" for path in changed)
    if code_changed and not memory_changed:
        return Finding("warning", "git diff", None, "代码已修改但没有记忆文件变化；请确认是否确实无需更新任务、文档或经验")
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="检查项目记忆的完整性、安全性和基本质量。")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    args = parser.parse_args(argv)
    try:
        root = find_project_root()
        config = load_config(root)
    except (FileNotFoundError, ValueError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    memory = config.get("memory", {})
    required = [str(item) for item in memory.get("required_files", [])]
    roots = [str(item) for item in memory.get("roots", [])]
    thresholds = memory.get("thresholds", {}) if isinstance(memory.get("thresholds", {}), dict) else {}
    if "max_lines_per_file" in memory and "generic_max_lines" not in thresholds:
        thresholds["generic_max_lines"] = int(memory["max_lines_per_file"])
    decision_statuses = {str(item).lower() for item in memory.get("decision_statuses", ["proposed", "accepted", "superseded", "rejected"])}
    project_name = str(config.get("project", {}).get("name", ""))
    project_is_template = project_name == "ai-project-base"
    findings: list[Finding] = []
    _, extension_errors = resolve_enabled_extensions(root, config)
    config_rel = ".ai/project/config.json" if int(config.get("schema_version", 1)) >= 2 else "ai-project.json"
    findings.extend(Finding("error", config_rel, None, message) for message in extension_errors)
    for rel in required:
        if not (root / rel).is_file():
            findings.append(Finding("error", rel, None, "缺少必需文件"))
    files = iter_files(root, roots, extensions=[".md", ".txt"], excluded_dirs=[".git", ".ai-work"])
    for path in files:
        findings.extend(check_file(path, root, thresholds, project_is_template, decision_statuses))
    current_rel = str(memory.get("task_current", "tasks/current.md"))
    task_warning = current_task_warning(root, current_rel, bool(memory.get("task_archive_on_complete", True)))
    if task_warning:
        findings.append(task_warning)
    git_warning = git_change_warning(root)
    if git_warning:
        findings.append(git_warning)
    findings.sort(key=lambda item: (0 if item.level == "error" else 1, item.path, item.line or 0, item.message))
    errors = sum(item.level == "error" for item in findings)
    warnings = sum(item.level == "warning" for item in findings)
    if args.json:
        print(json.dumps({"errors": errors, "warnings": warnings, "findings": [asdict(item) for item in findings]}, ensure_ascii=False, indent=2))
    else:
        if findings:
            for item in findings:
                location = item.path + (f":{item.line}" if item.line else "")
                print(f"[{item.level.upper()}] {location} - {item.message}")
        else:
            print("未发现问题。")
        print(f"\n汇总：{errors} error(s), {warnings} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
