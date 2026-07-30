#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from _common import expand_command, find_project_root, load_config, safe_slug


@dataclass
class CommandResult:
    command: str
    exit_code: int
    duration_seconds: float
    status: str
    log_file: str
    error: str | None = None


def run_command(command: str, root: Path, log_path: Path, timeout: int) -> CommandResult:
    expanded = expand_command(command)
    started = time.monotonic()
    error: str | None = None
    try:
        completed = subprocess.run(
            expanded,
            cwd=root,
            shell=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        output = completed.stdout or ""
        exit_code = completed.returncode
    except subprocess.TimeoutExpired as exc:
        output = (exc.stdout or "") if isinstance(exc.stdout, str) else ""
        output += f"\n命令超过 {timeout} 秒，已终止。\n"
        exit_code = 124
        error = "timeout"
    except OSError as exc:
        output = f"无法执行命令：{exc}\n"
        exit_code = 127
        error = str(exc)
    duration = time.monotonic() - started
    log_path.write_text(output, encoding="utf-8")
    if output:
        print(output, end="" if output.endswith("\n") else "\n")
    status = "passed" if exit_code == 0 else "failed"
    return CommandResult(
        command=expanded,
        exit_code=exit_code,
        duration_seconds=round(duration, 3),
        status=status,
        log_file=log_path.as_posix(),
        error=error,
    )


def write_markdown_summary(
    path: Path,
    profile: str,
    results: list[CommandResult],
    started_at: str,
    work_root: str,
) -> None:
    passed = all(item.exit_code == 0 for item in results)
    lines = [
        f"# 验证记录：{started_at}",
        "",
        f"- Profile：`{profile}`",
        f"- 结果：{'通过' if passed else '失败'}",
        f"- 说明：这里只记录摘要；原始输出保存在 `{work_root}/verify/`，避免把日志和潜在敏感信息提交到 Git。",
        "",
        "| 命令 | 结果 | 退出码 | 耗时 |",
        "|---|---:|---:|---:|",
    ]
    for item in results:
        command = item.command.replace("|", "\\|")
        lines.append(f"| `{command}` | {item.status} | {item.exit_code} | {item.duration_seconds:.3f}s |")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="执行项目统一验证命令。")
    parser.add_argument("--profile", default="quick", help="验证配置名，默认 quick")
    parser.add_argument("--record", action="store_true", help="在 feedback/runs 中保存可提交摘要")
    parser.add_argument("--no-stop", action="store_true", help="命令失败后继续执行后续命令")
    parser.add_argument("--list", action="store_true", help="只列出命令，不执行")
    args = parser.parse_args(argv)
    try:
        root = find_project_root()
        config = load_config(root)
    except (FileNotFoundError, ValueError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    verification = config.get("verification", {})
    commands = verification.get(args.profile)
    if not isinstance(commands, list) or not all(isinstance(item, str) for item in commands):
        available = [key for key, value in verification.items() if isinstance(value, list)]
        print(f"错误：验证 profile 不存在：{args.profile}；可用：{', '.join(available)}", file=sys.stderr)
        return 2
    print(f"项目：{root}")
    print(f"Profile：{args.profile}")
    if args.list:
        for index, command in enumerate(commands, 1):
            print(f"{index}. {expand_command(command)}")
        return 0
    timeout = int(verification.get("timeout_seconds", 900))
    stop_on_failure = bool(verification.get("stop_on_failure", True)) and not args.no_stop
    now = datetime.now()
    stamp = now.strftime("%Y%m%d-%H%M%S")
    v2_layout = int(config.get("schema_version", 1)) >= 2
    work_root = ".ai/work" if v2_layout else ".ai-work"
    run_dir = root / work_root / "verify" / stamp
    run_dir.mkdir(parents=True, exist_ok=True)
    results: list[CommandResult] = []
    for index, command in enumerate(commands, 1):
        print(f"\n[{index}/{len(commands)}] $ {expand_command(command)}")
        result = run_command(command, root, run_dir / f"{index:02d}.log", timeout)
        result.log_file = result.log_file.replace(root.as_posix() + "/", "")
        results.append(result)
        print(f"=> {result.status}, exit={result.exit_code}, {result.duration_seconds:.3f}s")
        if result.exit_code != 0 and stop_on_failure:
            break
    summary = {
        "profile": args.profile,
        "started_at": now.isoformat(timespec="seconds"),
        "passed": all(item.exit_code == 0 for item in results) and len(results) == len(commands),
        "results": [asdict(item) for item in results],
    }
    (run_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if args.record:
        project_name = str(config.get("project", {}).get("name", "project"))
        record_root = root / (".ai/project/feedback/runs" if v2_layout else "feedback/runs")
        record = record_root / f"{stamp}-{safe_slug(project_name)}-{safe_slug(args.profile)}.md"
        write_markdown_summary(
            record,
            args.profile,
            results,
            now.isoformat(timespec="seconds"),
            work_root,
        )
        print(f"\n验证摘要：{record.relative_to(root).as_posix()}")
    passed = bool(summary["passed"])
    print(f"\n最终结果：{'通过' if passed else '失败'}")
    print(f"原始日志：{run_dir.relative_to(root).as_posix()}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
