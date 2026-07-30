#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path


BEGIN_MARKER = "# >>> AI Project Base >>>"
END_MARKER = "# <<< AI Project Base <<<"


def load_manifest(source: Path) -> dict:
    path = source / "base-manifest.json"
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"基座清单不存在：{path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"基座清单格式错误：{path}:{exc.lineno}:{exc.colno}") from exc
    if not isinstance(value, dict):
        raise ValueError("基座清单根节点必须是对象")
    return value


def resolve_source(source: Path, rel: str, source_rel: str) -> Path:
    path = (source / source_rel).resolve()
    try:
        path.relative_to(source)
    except ValueError as exc:
        raise ValueError(f"{rel} 的模板源路径逃逸基座目录：{source_rel}") from exc
    return path


def merge_missing(target: dict, defaults: dict) -> bool:
    changed = False
    for key, default_value in defaults.items():
        if key not in target:
            target[key] = default_value
            changed = True
            continue
        current = target[key]
        if isinstance(current, dict) and isinstance(default_value, dict):
            changed = merge_missing(current, default_value) or changed
    return changed


def merge_unique_list(target: dict, key: str, defaults: list) -> bool:
    current = target.get(key)
    if not isinstance(current, list):
        target[key] = list(defaults)
        return True
    changed = False
    for item in defaults:
        if item not in current:
            current.append(item)
            changed = True
    return changed


def migrate_config(source: Path, target_root: Path, dry_run: bool) -> bool:
    source_path = source / "ai-project.json"
    target_path = target_root / "ai-project.json"
    if not source_path.is_file() or not target_path.is_file():
        return False
    try:
        defaults = json.loads(source_path.read_text(encoding="utf-8"))
        config = json.loads(target_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return False
    source_memory = defaults.get("memory", {})
    target_memory = config.setdefault("memory", {})
    if not isinstance(source_memory, dict) or not isinstance(target_memory, dict):
        return False
    changed = merge_missing(target_memory, source_memory)
    for key in ("roots", "required_files", "decision_statuses"):
        default_list = source_memory.get(key, [])
        if isinstance(default_list, list):
            changed = merge_unique_list(target_memory, key, default_list) or changed
    source_extensions = defaults.get("extensions", {})
    target_extensions = config.get("extensions")
    if isinstance(source_extensions, dict):
        if not isinstance(target_extensions, dict):
            target_extensions = {
                "enabled": [],
                "search_paths": list(source_extensions.get("search_paths", [])),
                "settings": {},
            }
            config["extensions"] = target_extensions
            changed = True
        else:
            for key in ("search_paths",):
                default_list = source_extensions.get(key, [])
                if isinstance(default_list, list):
                    changed = merge_unique_list(target_extensions, key, default_list) or changed
            if "enabled" not in target_extensions:
                target_extensions["enabled"] = []
                changed = True
            if "settings" not in target_extensions:
                target_extensions["settings"] = {}
                changed = True
    if changed and not dry_run:
        target_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return changed


def update_gitignore(target_root: Path, lines: list[str], dry_run: bool) -> str:
    path = target_root / ".gitignore"
    current = path.read_text(encoding="utf-8") if path.exists() else ""
    block = BEGIN_MARKER + "\n" + "\n".join(lines) + "\n" + END_MARKER
    if BEGIN_MARKER in current and END_MARKER in current:
        before, rest = current.split(BEGIN_MARKER, 1)
        _, after = rest.split(END_MARKER, 1)
        updated = before.rstrip() + "\n\n" + block + after
        action = "update"
    else:
        updated = current.rstrip() + ("\n\n" if current.strip() else "") + block + "\n"
        action = "create-block"
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(updated, encoding="utf-8")
    return action


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="将 AI Project Base 接入新项目或已有项目。")
    parser.add_argument("target", type=Path, help="目标项目目录")
    parser.add_argument("--source", type=Path, help="基座目录；默认使用本脚本所在仓库")
    parser.add_argument("--update", action="store_true", help="覆盖基座托管文件，保留项目记忆")
    parser.add_argument("--force", action="store_true", help="同时覆盖 create-only 项目文件（危险）")
    parser.add_argument("--dry-run", action="store_true", help="只显示操作，不写文件")
    args = parser.parse_args(argv)

    source = (args.source or Path(__file__).resolve().parents[1]).resolve()
    target = args.target.resolve()
    try:
        manifest = load_manifest(source)
    except (FileNotFoundError, ValueError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2

    if source == target:
        print("错误：目标目录不能与基座源目录相同。", file=sys.stderr)
        return 2
    if not args.dry_run:
        target.mkdir(parents=True, exist_ok=True)

    actions: list[tuple[str, str]] = []
    for rel in manifest.get("managed", []):
        src = source / rel
        dst = target / rel
        if not src.is_file():
            print(f"错误：清单中的基座文件不存在：{src}", file=sys.stderr)
            return 2
        overwrite = args.update or args.force
        if dst.exists() and not overwrite:
            action = "skip"
        else:
            existed = dst.exists()
            if not args.dry_run:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
            action = "update" if existed else "create"
        actions.append((action, rel))

    create_sources = manifest.get("create_sources", {})
    if not isinstance(create_sources, dict):
        print("错误：create_sources 必须是对象。", file=sys.stderr)
        return 2
    for rel in manifest.get("create_only", []):
        source_rel = create_sources.get(rel, rel)
        if not isinstance(source_rel, str):
            print(f"错误：{rel} 的模板源路径必须是字符串。", file=sys.stderr)
            return 2
        try:
            src = resolve_source(source, rel, source_rel)
        except ValueError as exc:
            print(f"错误：{exc}", file=sys.stderr)
            return 2
        dst = target / rel
        if not src.exists():
            print(f"错误：清单中的模板文件不存在：{src}", file=sys.stderr)
            return 2
        overwrite = args.force
        if dst.exists() and not overwrite:
            action = "keep"
        else:
            existed = dst.exists()
            if not args.dry_run:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
            action = "overwrite" if existed else "create"
        actions.append((action, rel))

    config_path = target / "ai-project.json"
    config_was_created = any(action == "create" and rel == "ai-project.json" for action, rel in actions)
    if config_was_created and not args.dry_run:
        config = json.loads(config_path.read_text(encoding="utf-8"))
        config.setdefault("project", {})["name"] = target.name
        config.setdefault("project", {})["description"] = "请填写项目说明"
        config.setdefault("project", {})["template_repository"] = False
        config["verification"] = {
            "quick": ["{python} scripts/memory_check.py"],
            "full": ["{python} scripts/memory_check.py"],
            "timeout_seconds": 900,
            "stop_on_failure": True,
        }
        config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        actions.append(("initialize", "ai-project.json"))

    if migrate_config(source, target, args.dry_run):
        actions.append(("migrate", "ai-project.json memory defaults"))

    gitignore_lines = [str(item) for item in manifest.get("gitignore_block", [])]
    actions.append((update_gitignore(target, gitignore_lines, args.dry_run), ".gitignore"))

    version = str(manifest.get("version", "unknown"))
    if not args.dry_run:
        (target / ".ai-base-version").write_text(version + "\n", encoding="utf-8")
    actions.append(("write", ".ai-base-version"))

    for action, rel in actions:
        print(f"{action:>12}  {rel}")
    print(f"\n基座版本：{version}")
    print("下一步：修改 ai-project.json，并填写 docs/、tasks/current.md。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
