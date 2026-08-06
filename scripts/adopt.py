#!/usr/bin/env python3
from __future__ import annotations

import argparse
import copy
import json
import shutil
import sys
from pathlib import Path


BEGIN_MARKER = "# >>> AI Project Base >>>"
END_MARKER = "# <<< AI Project Base <<<"
AGENTS_BEGIN_MARKER = "<!-- >>> AI Project Base >>> -->"
AGENTS_END_MARKER = "<!-- <<< AI Project Base <<< -->"
LEGACY_BASE_COMMANDS = (
    "context.py",
    "verify.py",
    "memory_check.py",
    "archive_task.py",
    "adopt.py",
)
OLD_ROUTING_PROFILE_DEFAULTS = {
    "standard": {"model": "gpt-5.6-terra", "reasoning_effort": "medium"},
    "complex": {"model": "gpt-5.6-terra", "reasoning_effort": "high"},
    "critical": {"model": "gpt-5.6-sol", "reasoning_effort": "high"},
}
LEGACY_ROUTING_POLICY_KEYS = (
    "default_delegate_implementation",
    "direct_max_implementation_files",
    "mandatory_delegate_implementation_files",
    "mandatory_delegate_modules",
)
VISIBLE_WORKER_POLICY_KEYS = (
    "native_worker_strategy",
    "cli_worker_fallback",
    "require_native_when_user_requests_visibility",
    "worker_progress_reporting",
)
NATIVE_DISPATCH_POLICY_KEYS = (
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
)


def load_manifest(source: Path) -> tuple[dict, str]:
    candidates = ((source / "base-manifest.json", "repository"), (source / "manifest.json", "package"))
    for path, mode in candidates:
        if not path.is_file():
            continue
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"基座清单格式错误：{path}:{exc.lineno}:{exc.colno}") from exc
        if not isinstance(value, dict):
            raise ValueError("基座清单根节点必须是对象")
        if value.get("schema_version") != 2:
            raise ValueError("当前安装器仅支持 schema_version 2 清单")
        return value, mode
    raise FileNotFoundError(f"基座清单不存在：{source}")


def safe_path(base: Path, rel: str, description: str) -> Path:
    if not rel or Path(rel).is_absolute():
        raise ValueError(f"{description} 必须是非空相对路径：{rel}")
    path = (base / rel).resolve()
    try:
        path.relative_to(base.resolve())
    except ValueError as exc:
        raise ValueError(f"{description} 逃逸目录：{rel}") from exc
    return path


def entry_source(source: Path, entry: dict, mode: str, manifest: dict | None = None) -> Path:
    key = "source" if mode == "repository" else "package"
    rel = entry.get(key)
    if mode == "repository" and not isinstance(rel, str) and manifest is not None:
        package = entry.get("package")
        rel = next(
            (
                item.get("source")
                for item in manifest.get("managed", [])
                if isinstance(item, dict) and item.get("package") == package
            ),
            None,
        )
    if not isinstance(rel, str):
        raise ValueError(f"清单条目缺少 {key}：{entry}")
    return safe_path(source, rel, f"{key} 路径")


def entry_target(target: Path, entry: dict) -> Path:
    rel = entry.get("target")
    if not isinstance(rel, str):
        raise ValueError(f"清单条目缺少 target：{entry}")
    return safe_path(target, rel, "target 路径")


def copy_file(src: Path, dst: Path, dry_run: bool) -> None:
    if dry_run:
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def copy_entries(
    source: Path,
    target: Path,
    entries: list,
    mode: str,
    manifest: dict,
    overwrite: bool,
    dry_run: bool,
    keep_action: str,
) -> list[tuple[str, str]]:
    actions: list[tuple[str, str]] = []
    for raw in entries:
        if not isinstance(raw, dict):
            raise ValueError(f"清单文件条目必须是对象：{raw}")
        src = entry_source(source, raw, mode, manifest)
        dst = entry_target(target, raw)
        rel = dst.relative_to(target).as_posix()
        if not src.is_file():
            raise FileNotFoundError(f"清单中的源文件不存在：{src}")
        if dst.exists() and not overwrite:
            actions.append((keep_action, rel))
            continue
        existed = dst.exists()
        copy_file(src, dst, dry_run)
        actions.append(("update" if existed else "create", rel))
    return actions


def ensure_test_scaffold(target: Path, dry_run: bool) -> str:
    path = target / "tests/__init__.py"
    if path.is_file():
        return "keep"
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
    return "create"


def merge_missing(target: dict, defaults: dict) -> bool:
    changed = False
    for key, default_value in defaults.items():
        if key not in target:
            target[key] = copy.deepcopy(default_value)
            changed = True
        elif isinstance(target[key], dict) and isinstance(default_value, dict):
            changed = merge_missing(target[key], default_value) or changed
    return changed


def merge_unique_list(target: dict, key: str, defaults: list) -> bool:
    current = target.get(key)
    if not isinstance(current, list):
        target[key] = copy.deepcopy(defaults)
        return True
    changed = False
    for item in defaults:
        if item not in current:
            current.append(copy.deepcopy(item))
            changed = True
    return changed


def ensure_verification_contract(config: dict, defaults: dict) -> bool:
    changed = False
    for profile in ("quick", "full"):
        commands = config.setdefault("verification", {}).setdefault(profile, [])
        required = defaults["verification"][profile]
        for command in required:
            if command not in commands:
                commands.append(copy.deepcopy(command))
                changed = True
    return changed


def template_config_path(source: Path, manifest: dict, mode: str) -> Path:
    for entry in manifest.get("create_only", []):
        if isinstance(entry, dict) and entry.get("target") == ".ai/project/config.json":
            package_entry = {
                "source": next(
                    (
                        item.get("source")
                        for item in manifest.get("managed", [])
                        if isinstance(item, dict)
                        and item.get("package") == entry.get("package")
                    ),
                    None,
                ),
                "package": entry.get("package"),
            }
            return entry_source(source, package_entry, mode, manifest)
    raise ValueError("清单缺少项目配置模板")


def load_json(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"无法读取 JSON：{path}（{exc}）") from exc
    if not isinstance(value, dict):
        raise ValueError(f"JSON 根节点必须是对象：{path}")
    return value


def migrate_v2_config(defaults: dict, config: dict) -> bool:
    changed = merge_missing(config, defaults)
    changed = ensure_verification_contract(config, defaults) or changed
    for section_name, keys in {
        "extensions": ("search_paths",),
        "context": ("always_include", "roots", "exclude_dirs", "extensions"),
        "memory": ("roots", "required_files", "decision_statuses"),
    }.items():
        section = config.get(section_name)
        default_section = defaults.get(section_name)
        if not isinstance(section, dict) or not isinstance(default_section, dict):
            continue
        for key in keys:
            values = default_section.get(key, [])
            if isinstance(values, list):
                changed = merge_unique_list(section, key, values) or changed
    if config.get("schema_version") != 2:
        config["schema_version"] = 2
        changed = True
    extensions = config.get("extensions")
    default_extensions = defaults.get("extensions")
    settings = extensions.get("settings", {}) if isinstance(extensions, dict) else {}
    default_settings = (
        default_extensions.get("settings", {})
        if isinstance(default_extensions, dict)
        else {}
    )
    routing = settings.get("codex-model-routing") if isinstance(settings, dict) else None
    default_routing = (
        default_settings.get("codex-model-routing")
        if isinstance(default_settings, dict)
        else None
    )
    if isinstance(routing, dict) and isinstance(default_routing, dict):
        policy = routing.get("policy")
        default_policy = default_routing.get("policy")
        if isinstance(policy, dict) and isinstance(default_policy, dict):
            if any(key in policy for key in LEGACY_ROUTING_POLICY_KEYS):
                preserved_policy = {
                    key: policy[key]
                    for key in policy
                    if key not in LEGACY_ROUTING_POLICY_KEYS
                    and (
                        key
                        in (
                            "default_implementation_agents",
                            "max_parallel_implementation_agents",
                        )
                        or key not in default_policy
                    )
                }
                routing["policy"] = copy.deepcopy(default_policy)
                routing["policy"].update(copy.deepcopy(preserved_policy))
                changed = True
            # Later policy additions only fill missing contracts so project
            # worker counts and any other customization remain untouched.
            else:
                for key in (*VISIBLE_WORKER_POLICY_KEYS, *NATIVE_DISPATCH_POLICY_KEYS):
                    if key not in policy and key in default_policy:
                        policy[key] = copy.deepcopy(default_policy[key])
                        changed = True
                if (
                    policy.get("worker_summary_max_chars") == 4000
                    and default_policy.get("worker_summary_max_chars") == 2000
                ):
                    policy["worker_summary_max_chars"] = 2000
                    changed = True
        profiles = routing.get("profiles")
        default_profiles = default_routing.get("profiles")
        if isinstance(profiles, dict) and isinstance(default_profiles, dict):
            for name, old_default in OLD_ROUTING_PROFILE_DEFAULTS.items():
                new_default = default_profiles.get(name)
                if profiles.get(name) == old_default and isinstance(new_default, dict):
                    profiles[name] = copy.deepcopy(new_default)
                    changed = True
    return changed


def replace_legacy_command(command: str) -> str:
    result = command
    for name in LEGACY_BASE_COMMANDS:
        result = result.replace(f"scripts/{name}", f".ai/base/scripts/{name}")
    return result


def convert_legacy_config(legacy: dict, defaults: dict) -> dict:
    config = copy.deepcopy(defaults)
    legacy_project = legacy.get("project", {})
    if isinstance(legacy_project, dict):
        config["project"].update(legacy_project)
    config["project"]["template_repository"] = False

    legacy_extensions = legacy.get("extensions", {})
    if isinstance(legacy_extensions, dict):
        if isinstance(legacy_extensions.get("enabled"), list):
            config["extensions"]["enabled"] = copy.deepcopy(legacy_extensions["enabled"])
        if isinstance(legacy_extensions.get("settings"), dict):
            config["extensions"]["settings"] = copy.deepcopy(legacy_extensions["settings"])

    legacy_verification = legacy.get("verification", {})
    if isinstance(legacy_verification, dict):
        converted = copy.deepcopy(legacy_verification)
        for profile in ("quick", "full"):
            commands = converted.get(profile)
            if isinstance(commands, list):
                converted[profile] = [
                    replace_legacy_command(str(command)) for command in commands
                ]
        config["verification"].update(converted)

    legacy_context = legacy.get("context", {})
    if isinstance(legacy_context, dict):
        for key in ("max_file_bytes", "top_k", "include_archived_tasks_by_default"):
            if key in legacy_context:
                config["context"][key] = copy.deepcopy(legacy_context[key])
        old_roots = {"docs", "tasks", "feedback"}
        for item in legacy_context.get("roots", []):
            if isinstance(item, str) and item not in old_roots and item not in config["context"]["roots"]:
                config["context"]["roots"].append(item)
        old_always = {"docs/ai-protocol.md", "tasks/current.md", "ai-project.json"}
        for item in legacy_context.get("always_include", []):
            if isinstance(item, str) and item not in old_always and item not in config["context"]["always_include"]:
                config["context"]["always_include"].append(item)

    legacy_memory = legacy.get("memory", {})
    if isinstance(legacy_memory, dict):
        for key in (
            "thresholds",
            "task_archive_on_complete",
            "decision_compression",
            "decision_statuses",
        ):
            if key in legacy_memory:
                config["memory"][key] = copy.deepcopy(legacy_memory[key])
    config["schema_version"] = 2
    return config


def update_gitignore(target: Path, lines: list[str], dry_run: bool) -> str:
    path = target / ".gitignore"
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
        path.write_text(updated, encoding="utf-8")
    return action


def integrate_existing_agents(target: Path, dry_run: bool) -> str:
    path = target / "AGENTS.md"
    current = path.read_text(encoding="utf-8")
    block = "\n".join(
        (
            AGENTS_BEGIN_MARKER,
            "接入 AI Project Base 后，根主线程使用最小上下文，只读取：",
            "",
            "1. 本文件中的项目规则；",
            "2. `.ai/project/config.json` 的调度设置；",
            "3. `.ai/project/tasks/current.md`。",
            "",
            "`context.py`、完整协议、README、业务记忆、diff 和日志由 worker 按任务需要读取。",
            "代码任务采用 orchestrator-only：主线程只形成任务信封、派发低成本原生 worker、读取文件统计与不超过配置上限的验收收据、处理高风险升级和最终报告。worker 必须由当前父任务用 `collaboration.spawn_agent` 创建，并显式传入配置 profile 的 `model`、`reasoning_effort` 与有限 `fork_turns`；`create_thread`、独立任务、新会话和 CLI 进程不能冒充 worker。普通任务由 Terra worker 实施并验证，中风险增加独立低成本 reviewer，只有配置中的客观高风险触发项才允许 Sol 定点介入。修复和发布优先复用原 worker；真实 `followup_task` 路由不可用时，可在累计预算内新建同 profile 原生 worker，不得转用 Sol、独立任务或主线程实施。验证收据绑定 tree 与验证配置，未变化时可以复用；用户授权后由 verifier-release worker 完成归档、提交、推送和远端核对。详细规则见已启用的 `codex-model-routing` 扩展。",
            AGENTS_END_MARKER,
        )
    )
    if AGENTS_BEGIN_MARKER in current and AGENTS_END_MARKER in current:
        before, rest = current.split(AGENTS_BEGIN_MARKER, 1)
        _, after = rest.split(AGENTS_END_MARKER, 1)
        prefix = before.rstrip()
        updated = prefix + ("\n\n" if prefix else "") + block + after
        if updated == current:
            return "keep-integrated"
        if not dry_run:
            path.write_text(updated, encoding="utf-8")
        return "update-integration"
    if not dry_run:
        path.write_text(current.rstrip() + "\n\n" + block + "\n", encoding="utf-8")
    return "integrate"


def copy_legacy_item(src: Path, dst: Path, dry_run: bool) -> None:
    if dry_run or not src.exists():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        shutil.copytree(src, dst, dirs_exist_ok=True)
    else:
        shutil.copy2(src, dst)


def remove_path(path: Path) -> None:
    if not path.exists():
        return
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink()


def cleanup_empty_dirs(target: Path) -> None:
    for rel in ("docs/decisions", "docs", "tasks", "feedback/runs", "feedback", "extensions/builtin/codex-model-routing", "extensions/builtin", "extensions", "scripts", "templates/project/docs", "templates/project/feedback", "templates/project", "templates"):
        path = target / rel
        if path.is_dir():
            try:
                path.rmdir()
            except OSError:
                pass


def migrate_legacy_layout(
    source: Path,
    target: Path,
    manifest: dict,
    mode: str,
    dry_run: bool,
) -> list[tuple[str, str]]:
    legacy_config_path = target / "ai-project.json"
    if not legacy_config_path.is_file():
        raise ValueError("未检测到旧版 ai-project.json，无法执行布局迁移")
    legacy = load_json(legacy_config_path)
    defaults = load_json(template_config_path(source, manifest, mode))
    actions: list[tuple[str, str]] = []

    for raw in manifest.get("legacy_move", []):
        if not isinstance(raw, dict) or not isinstance(raw.get("from"), str) or not isinstance(raw.get("to"), str):
            raise ValueError(f"非法 legacy_move 条目：{raw}")
        src = safe_path(target, raw["from"], "legacy from")
        dst = safe_path(target, raw["to"], "legacy to")
        if src.exists():
            copy_legacy_item(src, dst, dry_run)
            actions.append(("migrate", f"{raw['from']} -> {raw['to']}"))

    config = convert_legacy_config(legacy, defaults)
    config_path = target / ".ai/project/config.json"
    if not dry_run:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        backup = target / ".ai/project/migrations/ai-project.v1.json"
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(legacy_config_path, backup)
    actions.append(("migrate", "ai-project.json -> .ai/project/config.json"))

    agents_path = target / "AGENTS.md"
    template_agents = next(
        (
            entry
            for entry in manifest.get("create_only", [])
            if isinstance(entry, dict) and entry.get("target") == "AGENTS.md"
        ),
        None,
    )
    if template_agents is None:
        raise ValueError("清单缺少 AGENTS.md 模板")
    if agents_path.is_file() and not dry_run:
        backup = target / ".ai/project/migrations/AGENTS.v1.md"
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(agents_path, backup)
    copy_file(entry_source(source, template_agents, mode, manifest), agents_path, dry_run)
    actions.append(("migrate", "AGENTS.md（旧文件已备份）"))

    if dry_run:
        for rel in manifest.get("legacy_remove", []):
            if isinstance(rel, str) and (target / rel).exists():
                actions.append(("remove", rel))
        actions.append(("remove", "旧版已迁移的 docs/tasks/feedback 文件"))
        return actions

    required = [
        config_path,
        target / ".ai/project/tasks/current.md",
        target / ".ai/project/memory/architecture.md",
        target / ".ai/project/feedback/lessons.md",
    ]
    missing = [path.relative_to(target).as_posix() for path in required if not path.exists()]
    if missing:
        raise ValueError("迁移校验失败，未清理旧文件；缺少：" + "、".join(missing))

    for raw in manifest.get("legacy_move", []):
        if isinstance(raw, dict) and isinstance(raw.get("from"), str):
            remove_path(safe_path(target, raw["from"], "legacy from"))
    for rel in manifest.get("legacy_remove", []):
        if isinstance(rel, str):
            remove_path(safe_path(target, rel, "legacy remove"))
    remove_path(legacy_config_path)
    cleanup_empty_dirs(target)
    return actions


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="将 AI Project Base 接入项目。")
    parser.add_argument("target", type=Path, help="目标项目目录")
    parser.add_argument("--source", type=Path, help="基座仓库或已安装的 .ai/base 目录")
    parser.add_argument("--update", action="store_true", help="更新 .ai/base，保留 .ai/project")
    parser.add_argument("--migrate-layout", action="store_true", help="将 v1 平铺布局迁移到 v2 .ai 布局")
    parser.add_argument("--with-ci", action="store_true", help="安装可选 GitHub Actions 工作流")
    parser.add_argument("--force", action="store_true", help="覆盖 create-only 项目文件（危险）")
    parser.add_argument("--dry-run", action="store_true", help="只显示操作，不写文件")
    args = parser.parse_args(argv)

    source = (args.source or Path(__file__).resolve().parents[1]).resolve()
    target = args.target.resolve()
    try:
        manifest, mode = load_manifest(source)
    except (FileNotFoundError, ValueError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2
    if source == target or source in target.parents or target in source.parents:
        print("错误：目标目录不能是基座源目录或其父目录。", file=sys.stderr)
        return 2

    legacy = (target / "ai-project.json").is_file() and not (target / ".ai/project/config.json").is_file()
    if legacy and not args.migrate_layout:
        print("错误：检测到 v1 平铺布局；请先使用 --migrate-layout（建议先 --dry-run）。", file=sys.stderr)
        return 2
    if args.migrate_layout and not legacy:
        print("错误：--migrate-layout 仅适用于含 ai-project.json 的 v1 项目。", file=sys.stderr)
        return 2
    if not args.dry_run:
        target.mkdir(parents=True, exist_ok=True)

    actions: list[tuple[str, str]] = []
    try:
        actions.extend(
            copy_entries(
                source,
                target,
                manifest.get("managed", []),
                mode,
                manifest,
                overwrite=args.update or args.migrate_layout or args.force,
                dry_run=args.dry_run,
                keep_action="skip",
            )
        )
        if args.migrate_layout:
            actions.extend(migrate_legacy_layout(source, target, manifest, mode, args.dry_run))
        create_only_actions = copy_entries(
            source,
            target,
            manifest.get("create_only", []),
            mode,
            manifest,
            overwrite=args.force,
            dry_run=args.dry_run,
            keep_action="keep",
        )
        actions.extend(create_only_actions)
        actions.append((ensure_test_scaffold(target, args.dry_run), "tests/__init__.py"))
        if ("keep", "AGENTS.md") in create_only_actions:
            actions.append((integrate_existing_agents(target, args.dry_run), "AGENTS.md"))
        if args.with_ci:
            actions.extend(
                copy_entries(
                    source,
                    target,
                    manifest.get("optional", {}).get("ci", []),
                    mode,
                    manifest,
                    overwrite=args.force,
                    dry_run=args.dry_run,
                    keep_action="keep",
                )
            )
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 2

    config_path = target / ".ai/project/config.json"
    config_created = any(action == "create" and rel == ".ai/project/config.json" for action, rel in actions)
    if config_path.is_file():
        try:
            config = load_json(config_path)
            defaults = load_json(template_config_path(source, manifest, mode))
        except ValueError as exc:
            print(f"错误：{exc}", file=sys.stderr)
            return 2
        if config_created:
            config.setdefault("project", {})["name"] = target.name
            config.setdefault("project", {})["description"] = "请填写项目说明"
            config.setdefault("project", {})["template_repository"] = False
            if not args.dry_run:
                config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            actions.append(("initialize", ".ai/project/config.json"))
        elif migrate_v2_config(defaults, config):
            if not args.dry_run:
                config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            actions.append(("migrate", ".ai/project/config.json defaults"))

    gitignore_lines = [str(item) for item in manifest.get("gitignore_block", [])]
    actions.append((update_gitignore(target, gitignore_lines, args.dry_run), ".gitignore"))

    for action, rel in actions:
        print(f"{action:>12}  {rel}")
    print(f"\n基座版本：{manifest.get('version', 'unknown')}")
    print("布局：v2（根目录入口 + .ai/base + .ai/project + .ai/work）")
    print("下一步：填写 .ai/project/config.json 和 .ai/project/memory/。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
