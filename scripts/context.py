#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from _common import (
    find_project_root,
    iter_files,
    load_config,
    read_text,
    relative_path,
    resolve_enabled_extensions,
)


@dataclass
class Match:
    path: Path
    rel: str
    score: float
    reasons: list[str]
    text: str


def tokenize(value: str) -> set[str]:
    value = value.lower()
    tokens = set(re.findall(r"[a-z0-9_.$/-]{2,}", value))
    han_groups = re.findall(r"[\u4e00-\u9fff]+", value)
    for group in han_groups:
        tokens.update(group)
        tokens.update(group[i : i + 2] for i in range(max(0, len(group) - 1)))
    return {token for token in tokens if token.strip()}


def headings(text: str) -> str:
    return "\n".join(line for line in text.splitlines() if line.lstrip().startswith("#"))


def rank_file(path: Path, rel: str, text: str, query: str, query_tokens: set[str]) -> Match:
    path_tokens = tokenize(rel)
    heading_tokens = tokenize(headings(text))
    content_tokens = tokenize(text)
    path_hits = query_tokens & path_tokens
    heading_hits = query_tokens & heading_tokens
    content_hits = query_tokens & content_tokens
    score = 6.0 * len(path_hits) + 3.0 * len(heading_hits) + len(content_hits)
    reasons: list[str] = []
    if query.lower() in text.lower() or query.lower() in rel.lower():
        score += 12.0
        reasons.append("包含完整查询")
    if path_hits:
        reasons.append("路径命中:" + ",".join(sorted(path_hits)[:5]))
    if heading_hits:
        reasons.append("标题命中:" + ",".join(sorted(heading_hits)[:5]))
    if content_hits:
        reasons.append("内容命中:" + ",".join(sorted(content_hits)[:5]))
    return Match(path=path, rel=rel, score=score, reasons=reasons, text=text)


def relevant_excerpt(text: str, query_tokens: set[str], max_lines: int = 80) -> str:
    lines = text.splitlines()
    matched: set[int] = set()
    for index, line in enumerate(lines):
        if query_tokens & tokenize(line):
            matched.update(range(max(0, index - 2), min(len(lines), index + 3)))
    if not matched:
        return "\n".join(lines[:max_lines])
    selected = sorted(matched)
    output: list[str] = []
    previous = -2
    for index in selected:
        if len(output) >= max_lines:
            break
        if index > previous + 1:
            output.append("…")
        output.append(lines[index])
        previous = index
    return "\n".join(output)


def build_matches(root: Path, query: str) -> list[Match]:
    config = load_config(root)
    section = config.get("context", {})
    always = [str(item) for item in section.get("always_include", [])]
    enabled_extensions, extension_errors = resolve_enabled_extensions(root, config)
    if extension_errors:
        raise ValueError("；".join(extension_errors))
    extension_instructions = {
        relative_path(item["instructions_path"], root) for item in enabled_extensions
    }
    always.extend(sorted(extension_instructions))
    roots = [str(item) for item in section.get("roots", [])]
    excluded = [str(item) for item in section.get("exclude_dirs", [])]
    extensions = [str(item) for item in section.get("extensions", [])]
    max_bytes = int(section.get("max_file_bytes", 262144))
    include_archived = bool(section.get("include_archived_tasks_by_default", False))
    query_requests_archive = bool(re.search(r"(?i)\bTASK-[A-Za-z0-9._-]+\b|归档|历史任务|任务历史|archive", query))
    query_tokens = tokenize(query)
    files = list(iter_files(root, [*always, *roots], extensions, excluded))
    always_set = {Path(item).as_posix() for item in always}
    matches: list[Match] = []
    for path in files:
        text = read_text(path, max_bytes=max_bytes)
        if text is None:
            continue
        rel = relative_path(path, root)
        if rel.startswith("tasks/archive/") and not include_archived and not query_requests_archive:
            continue
        match = rank_file(path, rel, text, query, query_tokens)
        if rel in always_set:
            match.score += 100.0
            match.reasons.insert(0, "已启用扩展" if rel in extension_instructions else "必读文件")
        if match.score > 0:
            matches.append(match)
    matches.sort(key=lambda item: (-item.score, item.rel))
    return matches


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="根据任务查找最相关的项目上下文。")
    parser.add_argument("query", help="当前任务或问题描述")
    parser.add_argument("--top", type=int, help="返回文件数量")
    parser.add_argument("--bundle", type=Path, help="将相关片段写入 Markdown 上下文包")
    args = parser.parse_args(argv)
    try:
        root = find_project_root()
        config = load_config(root)
    except (FileNotFoundError, ValueError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    top_k = args.top or int(config.get("context", {}).get("top_k", 12))
    try:
        matches = build_matches(root, args.query)[:top_k]
    except ValueError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    if not matches:
        print("没有找到相关文件。请检查 ai-project.json 的 context 配置。")
        return 1
    print(f"项目：{root}")
    print(f"任务：{args.query}")
    print("\n建议按顺序读取：")
    for index, match in enumerate(matches, 1):
        reason = "；".join(match.reasons) if match.reasons else "关键词相关"
        print(f"{index:>2}. {match.rel}  [score={match.score:.1f}]  {reason}")
    if args.bundle:
        output = args.bundle if args.bundle.is_absolute() else root / args.bundle
        output.parent.mkdir(parents=True, exist_ok=True)
        query_tokens = tokenize(args.query)
        body = [
            "# 临时上下文包",
            "",
            f"- 任务：{args.query}",
            "- 说明：该文件由脚本生成，只是检索辅助，不是长期事实来源。",
            "",
        ]
        for match in matches:
            body.extend([f"## `{match.rel}`", "", relevant_excerpt(match.text, query_tokens), ""])
        output.write_text("\n".join(body), encoding="utf-8")
        print(f"\n已写入上下文包：{relative_path(output, root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
