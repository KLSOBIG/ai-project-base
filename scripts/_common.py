from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterable

CONFIG_NAME = "ai-project.json"


def find_project_root(start: Path | None = None) -> Path:
    current = (start or Path.cwd()).resolve()
    if current.is_file():
        current = current.parent
    for candidate in (current, *current.parents):
        if (candidate / CONFIG_NAME).is_file():
            return candidate
    raise FileNotFoundError(
        f"未找到 {CONFIG_NAME}。请在项目目录内执行，或先运行 scripts/adopt.py。"
    )


def load_config(root: Path) -> dict[str, Any]:
    path = root / CONFIG_NAME
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"配置文件不存在：{path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"配置文件不是有效 JSON：{path}:{exc.lineno}:{exc.colno}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"配置文件根节点必须是对象：{path}")
    return data


def relative_path(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def read_text(path: Path, max_bytes: int | None = None) -> str | None:
    try:
        if max_bytes is not None and path.stat().st_size > max_bytes:
            return None
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def is_excluded(path: Path, root: Path, excluded_dirs: Iterable[str]) -> bool:
    excluded = set(excluded_dirs)
    try:
        parts = path.resolve().relative_to(root.resolve()).parts
    except ValueError:
        return True
    return any(part in excluded for part in parts)


def iter_files(
    root: Path,
    roots: Iterable[str],
    extensions: Iterable[str] | None = None,
    excluded_dirs: Iterable[str] = (),
) -> Iterable[Path]:
    allowed = {ext.lower() for ext in extensions or []}
    seen: set[Path] = set()
    for item in roots:
        base = root / item
        if not base.exists():
            continue
        candidates = [base] if base.is_file() else base.rglob("*")
        for path in candidates:
            if not path.is_file() or is_excluded(path, root, excluded_dirs):
                continue
            if allowed and path.suffix.lower() not in allowed:
                continue
            resolved = path.resolve()
            if resolved not in seen:
                seen.add(resolved)
                yield path


def shell_quote_python() -> str:
    if os.name == "nt":
        return subprocess.list2cmdline([sys.executable])
    return shlex.quote(sys.executable)


def expand_command(command: str) -> str:
    return command.replace("{python}", shell_quote_python())


def safe_slug(value: str, default: str = "item") -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", value)
    value = value.strip("-")
    return value[:80] or default
