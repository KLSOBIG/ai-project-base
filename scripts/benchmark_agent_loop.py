#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from context import build_coordinator_bundle


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="记录任务循环的本地上下文与命令基准。")
    parser.add_argument("--sample-dir", type=Path, required=True, help="项目样本目录")
    parser.add_argument("--brief", type=Path, required=True, help="brief JSON 文件")
    parser.add_argument("--output", type=Path, required=True, help="指标 JSON 输出路径")
    args = parser.parse_args(argv)
    try:
        root = args.sample_dir.resolve()
        brief = json.loads(args.brief.read_text(encoding="utf-8"))
        if not isinstance(brief, dict):
            raise ValueError("brief 必须是 JSON 对象。")
        files, bundle_bytes = build_coordinator_bundle(root, brief)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    if bundle_bytes > brief["context_byte_limit"] and not brief["context_overage_approval"]:
        print("上下文超出预算：未获得中文批准。", file=sys.stderr)
        return 1

    commands = brief.get("local_commands", [])
    if not isinstance(commands, list) or not all(isinstance(item, str) for item in commands):
        print("错误：local_commands 必须是字符串列表。", file=sys.stderr)
        return 2
    started = time.monotonic()
    for command in commands:
        completed = subprocess.run(command, cwd=root, shell=True)
        if completed.returncode != 0:
            print(f"错误：本地命令失败：{command}", file=sys.stderr)
            return completed.returncode
    elapsed = time.monotonic() - started
    metrics = {
        "context_bundle_bytes": bundle_bytes,
        "context_bundle_chars": sum(len(path.read_text(encoding="utf-8")) for path in files),
        "local_command_wall_seconds": round(elapsed, 6),
        "command_count": len(commands),
        "host_evidence_status": "not_observed",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"已写入本地基准：{args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
