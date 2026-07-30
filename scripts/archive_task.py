#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

from _common import find_project_root, load_config, read_text


ID_PATTERN = re.compile(r"(?im)^-\s*ID\s*[：:]\s*([^\s]+)\s*$")
STATUS_PATTERN = re.compile(r"(?im)^-\s*(?:状态|status)\s*[：:]\s*(.+?)\s*$")
DATE_PATTERN = re.compile(r"(?im)^-\s*(?:日期|date)\s*[：:]\s*(\d{4}-\d{2}-\d{2})\s*$")
GOAL_PATTERN = re.compile(r"(?ms)^##\s+目标\s*$\n(.*?)(?=^##\s+|\Z)")
COMPLETED_STATUSES = {"完成", "已完成", "done", "completed", "complete"}
PLACEHOLDER_LINES = {"待填写一个可验收的目标。", "待完成后填写。", "暂无。"}


def extract(pattern: re.Pattern[str], text: str) -> str | None:
    match = pattern.search(text)
    return match.group(1).strip() if match else None


def clean_title(text: str, task_id: str) -> str:
    goal_match = GOAL_PATTERN.search(text)
    if not goal_match:
        return task_id
    for raw in goal_match.group(1).splitlines():
        value = raw.strip().lstrip("- ").strip()
        if value and value not in PLACEHOLDER_LINES and not value.startswith(">"):
            return f"{task_id}：{value[:80]}"
    return task_id


def add_archive_date(text: str, archived_on: str) -> str:
    if re.search(r"(?im)^-\s*归档日期\s*[：:]", text):
        return text
    marker = re.search(r"(?im)^-\s*(?:负责人|owner)\s*[：:].*$", text)
    line = f"- 归档日期：{archived_on}"
    if marker:
        return text[: marker.end()] + "\n" + line + text[marker.end() :]
    heading = re.search(r"(?m)^##\s+标识\s*$", text)
    if heading:
        insert_at = text.find("\n", heading.end())
        if insert_at >= 0:
            return text[: insert_at + 1] + "\n" + line + text[insert_at + 1 :]
    return text.rstrip() + "\n\n" + line + "\n"


def reset_current(template: str, today: str) -> str:
    return template.replace("YYYY-MM-DD", today, 1)


def update_index(index_text: str | None, month_label: str, filename: str, title: str, archived_on: str) -> str:
    heading = f"# {month_label} 任务归档"
    entry = f"- [{title}]({filename}) — 归档于 {archived_on}"
    if index_text is None:
        return heading + "\n\n" + entry + "\n"
    lines = index_text.rstrip().splitlines()
    if any(f"]({filename})" in line for line in lines):
        return index_text if index_text.endswith("\n") else index_text + "\n"
    if not lines or lines[0].strip() != heading:
        lines = [heading, ""] + lines
    lines.append(entry)
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="将已完成的 tasks/current.md 按年月归档并重置当前任务。")
    parser.add_argument("--date", help="归档日期，格式 YYYY-MM-DD；默认今天")
    parser.add_argument("--allow-incomplete", action="store_true", help="允许归档非完成状态任务")
    parser.add_argument("--dry-run", action="store_true", help="只显示将执行的操作")
    args = parser.parse_args(argv)

    try:
        root = find_project_root()
        config = load_config(root)
    except (FileNotFoundError, ValueError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2

    memory = config.get("memory", {})
    current_path = root / str(memory.get("task_current", "tasks/current.md"))
    template_path = root / str(memory.get("task_template", "tasks/template.md"))
    archive_root = root / str(memory.get("task_archive_root", "tasks/archive"))
    text = read_text(current_path)
    template = read_text(template_path)
    if text is None:
        print(f"错误：无法读取 {current_path}", file=sys.stderr)
        return 2
    if template is None:
        print(f"错误：无法读取 {template_path}", file=sys.stderr)
        return 2

    task_id = extract(ID_PATTERN, text)
    status = extract(STATUS_PATTERN, text)
    if not task_id or task_id.upper() in {"TASK-XXX", "TASK-000"}:
        print("错误：当前任务缺少有效 ID。", file=sys.stderr)
        return 2
    if not status:
        print("错误：当前任务缺少状态。", file=sys.stderr)
        return 2
    if status.strip().lower() not in {item.lower() for item in COMPLETED_STATUSES} and not args.allow_incomplete:
        print(f"错误：任务状态为“{status}”，仅完成状态可以归档。", file=sys.stderr)
        return 2

    try:
        archived_date = date.fromisoformat(args.date) if args.date else date.today()
    except ValueError:
        print("错误：--date 必须为 YYYY-MM-DD。", file=sys.stderr)
        return 2
    archived_on = archived_date.isoformat()
    task_date = extract(DATE_PATTERN, text)
    if task_date:
        try:
            date.fromisoformat(task_date)
        except ValueError:
            task_date = None

    year = f"{archived_date.year:04d}"
    month = f"{archived_date.month:02d}"
    archive_dir = archive_root / year / month
    safe_id = re.sub(r"[^A-Za-z0-9._-]+", "-", task_id).strip("-") or "task"
    archive_path = archive_dir / f"{safe_id}.md"
    index_path = archive_dir / "README.md"
    if archive_path.exists():
        print(f"错误：归档文件已存在：{archive_path.relative_to(root)}", file=sys.stderr)
        return 2

    archived_text = add_archive_date(text, archived_on)
    title = clean_title(text, task_id)
    index_text = read_text(index_path) if index_path.exists() else None
    updated_index = update_index(index_text, f"{year}-{month}", archive_path.name, title, archived_on)
    reset_text = reset_current(template, archived_on)

    template_repository = bool(config.get("project", {}).get("template_repository", False))
    if template_repository:
        print(f"reset-only {current_path.relative_to(root)}")
        print("template repository: completed task history is not retained")
        if args.dry_run:
            return 0
        current_path.write_text(template, encoding="utf-8")
        print("任务收口完成。")
        return 0

    print(f"archive  {archive_path.relative_to(root)}")
    print(f"index    {index_path.relative_to(root)}")
    print(f"reset    {current_path.relative_to(root)}")
    if task_date:
        print(f"task date {task_date}")
    if args.dry_run:
        return 0

    archive_dir.mkdir(parents=True, exist_ok=True)
    archive_path.write_text(archived_text.rstrip() + "\n", encoding="utf-8")
    index_path.write_text(updated_index, encoding="utf-8")
    current_path.write_text(reset_text, encoding="utf-8")
    print("任务归档完成。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
