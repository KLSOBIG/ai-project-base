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
V2_CONFIG_NAME = ".ai/project/config.json"
EXTENSION_ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
DEFAULT_EXTENSION_SEARCH_PATHS = ["extensions/local", "extensions/builtin"]


def find_project_root(start: Path | None = None) -> Path:
    current = (start or Path.cwd()).resolve()
    if current.is_file():
        current = current.parent
    for candidate in (current, *current.parents):
        if (candidate / V2_CONFIG_NAME).is_file() or (candidate / CONFIG_NAME).is_file():
            return candidate
    raise FileNotFoundError(
        f"未找到 {V2_CONFIG_NAME} 或 {CONFIG_NAME}。请在项目目录内执行，或先运行 adopt.py。"
    )


def config_path(root: Path) -> Path:
    v2_path = root / V2_CONFIG_NAME
    return v2_path if v2_path.is_file() else root / CONFIG_NAME


def load_config(root: Path) -> dict[str, Any]:
    path = config_path(root)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"配置文件不存在：{path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"配置文件不是有效 JSON：{path}:{exc.lineno}:{exc.colno}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"配置文件根节点必须是对象：{path}")
    return data


def resolve_enabled_extensions(
    root: Path, config: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[str]]:
    section = config.get("extensions", {})
    if not isinstance(section, dict):
        return [], ["extensions 配置必须是对象"]
    enabled = section.get("enabled", [])
    search_paths = section.get("search_paths", DEFAULT_EXTENSION_SEARCH_PATHS)
    errors: list[str] = []
    if not isinstance(enabled, list) or not all(isinstance(item, str) for item in enabled):
        return [], ["extensions.enabled 必须是字符串数组"]
    if not isinstance(search_paths, list) or not all(isinstance(item, str) for item in search_paths):
        return [], ["extensions.search_paths 必须是字符串数组"]
    if len(enabled) != len(set(enabled)):
        errors.append("extensions.enabled 包含重复项")

    root_resolved = root.resolve()
    valid_roots: list[Path] = []
    for item in search_paths:
        candidate = (root / item).resolve()
        try:
            candidate.relative_to(root_resolved)
        except ValueError:
            errors.append(f"扩展搜索路径逃逸项目目录：{item}")
            continue
        valid_roots.append(candidate)

    resolved: list[dict[str, Any]] = []
    for extension_id in dict.fromkeys(enabled):
        if not EXTENSION_ID_PATTERN.fullmatch(extension_id):
            errors.append(f"非法扩展 ID：{extension_id}")
            continue
        package_dir = next(
            (base / extension_id for base in valid_roots if (base / extension_id / "extension.json").is_file()),
            None,
        )
        if package_dir is None:
            errors.append(f"已启用扩展不存在：{extension_id}")
            continue
        package_dir = package_dir.resolve()
        try:
            package_dir.relative_to(root_resolved)
        except ValueError:
            errors.append(f"扩展目录逃逸项目目录：{extension_id}")
            continue
        manifest_path = package_dir / "extension.json"
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"扩展清单无法读取：{relative_path(manifest_path, root)}（{exc}）")
            continue
        if not isinstance(manifest, dict):
            errors.append(f"扩展清单根节点必须是对象：{relative_path(manifest_path, root)}")
            continue
        if manifest.get("schema_version") != 1:
            errors.append(f"扩展 {extension_id} 使用不支持的 schema_version")
            continue
        if manifest.get("id") != extension_id:
            errors.append(f"扩展目录与清单 ID 不一致：{extension_id}")
            continue
        instructions = manifest.get("instructions")
        if not isinstance(instructions, str) or not instructions:
            errors.append(f"扩展 {extension_id} 缺少 instructions")
            continue
        instructions_path = (package_dir / instructions).resolve()
        try:
            instructions_path.relative_to(package_dir.resolve())
            instructions_path.relative_to(root_resolved)
        except ValueError:
            errors.append(f"扩展 {extension_id} 的 instructions 逃逸扩展目录")
            continue
        if not instructions_path.is_file():
            errors.append(f"扩展 {extension_id} 的 instructions 不存在：{instructions}")
            continue
        resolved.append(
            {
                "id": extension_id,
                "manifest": manifest,
                "manifest_path": manifest_path,
                "instructions_path": instructions_path,
            }
        )
    return resolved, errors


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
