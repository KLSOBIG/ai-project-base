from __future__ import annotations

import argparse
import json
from pathlib import Path


COMMON_FIELDS = (
    "task_id",
    "created_by",
    "created_at_utc",
    "input_summary_version",
    "status",
)
KIND_FIELDS = {
    "brief": (
        "goal",
        "scope",
        "tests",
        "budget",
        "context_files",
        "context_byte_limit",
        "context_overage_approval",
    ),
    "review_package": ("brief_trace", "stat", "risk_hunks", "verification"),
    "receipt": (
        "status",
        "tree_or_commit",
        "completed",
        "files_changed",
        "behavior_changes",
        "risk_hunks",
        "verification",
        "risks",
        "next_action",
        "log_path",
        "verification_config_digest",
        "dispatch",
        "message_zh",
    ),
}
DISPATCH_FIELDS = (
    "dispatch_api",
    "parent_task",
    "worker_id",
    "requested_profile",
    "requested_model",
    "requested_reasoning_effort",
    "actual_model",
    "model_mismatch_status",
    "state",
    "attempts",
)
UNOBSERVABLE_VALUES = {"不可观测", "unknown"}
FIXED_TOKENS = {"BLOCKED", "gpt-5.6-terra", "tree_or_commit"}


def missing_fields(value: dict, fields: tuple[str, ...], prefix: str = "") -> list[str]:
    return [f"缺少字段：{prefix}{field}" for field in fields if field not in value]


def validate_artifact(kind: str, value: dict) -> list[str]:
    """Return Chinese validation errors for one task-loop artifact."""
    if kind not in KIND_FIELDS:
        return [f"不支持的工件类型：{kind}"]
    if not isinstance(value, dict):
        return ["工件必须是 JSON 对象。"]

    errors = missing_fields(value, COMMON_FIELDS)
    errors.extend(missing_fields(value, KIND_FIELDS[kind]))
    if kind == "brief":
        files = value.get("context_files")
        if files is not None and not isinstance(files, list):
            errors.append("字段 context_files 必须是列表。")
        limit = value.get("context_byte_limit")
        if limit is not None and (not isinstance(limit, int) or limit < 0):
            errors.append("字段 context_byte_limit 必须是非负整数。")
        approval = value.get("context_overage_approval")
        if approval is not None and (
            not isinstance(approval, str)
            or (approval and not any("\u4e00" <= char <= "\u9fff" for char in approval))
        ):
            errors.append("字段 context_overage_approval 必须为空或包含中文内容。")
    if kind != "receipt":
        return errors

    dispatch = value.get("dispatch")
    if isinstance(dispatch, dict):
        errors.extend(missing_fields(dispatch, DISPATCH_FIELDS, "dispatch."))
        actual_model = dispatch.get("actual_model")
        if actual_model is not None and actual_model not in UNOBSERVABLE_VALUES:
            errors.append("字段 dispatch.actual_model 必须为不可观测或 unknown。")
        mismatch_status = dispatch.get("model_mismatch_status")
        if mismatch_status is not None and mismatch_status not in UNOBSERVABLE_VALUES:
            errors.append("字段 dispatch.model_mismatch_status 必须为不可观测或 unknown。")
    elif "dispatch" in value:
        errors.append("字段 dispatch 必须是对象。")

    message = value.get("message_zh")
    if "message_zh" in value and (
        not isinstance(message, str) or not any("\u4e00" <= char <= "\u9fff" for char in message)
    ):
        errors.append("字段 message_zh 必须包含中文内容。")
    return errors


def receipt_reusable(
    receipt: dict, tree_or_commit: str, verification_config_digest: str
) -> bool:
    return (
        receipt.get("tree_or_commit") == tree_or_commit
        and receipt.get("verification_config_digest") == verification_config_digest
    )


def validate_review_cycle(review: dict, receipt: dict) -> list[str]:
    """Return Chinese errors for reviewer, repairer, and final-verifier evidence."""
    if not isinstance(review, dict) or not isinstance(receipt, dict):
        return ["review 和 receipt 必须是 JSON 对象。"]
    errors: list[str] = []
    for field in ("brief_conforms", "quality_passed", "decision", "implementer_worker_id"):
        if field not in review:
            errors.append(f"review 缺少字段：{field}")
    if errors:
        return errors
    if not isinstance(review["brief_conforms"], bool):
        errors.append("review.brief_conforms 必须是布尔值。")
    if not isinstance(review["quality_passed"], bool):
        errors.append("review.quality_passed 必须是布尔值。")

    reviewer_ids = review.get("reviewer_worker_ids", [])
    if review.get("risk_level") == "medium" and (
        not isinstance(reviewer_ids, list) or len(reviewer_ids) != 1
    ):
        errors.append("中风险只允许单 reviewer。")
    decision = review["decision"]
    if decision not in {"approve", "return"}:
        errors.append("review.decision 必须为 approve 或 return。")
    if decision == "approve" and (
        review["brief_conforms"] is not True or review["quality_passed"] is not True
    ):
        errors.append("通过必须同时满足 brief_conforms 和 quality_passed。")
    if decision == "return":
        expected = review["implementer_worker_id"]
        next_action = receipt.get("next_action")
        dispatch = receipt.get("dispatch")
        if not isinstance(next_action, dict) or next_action.get("worker_id") != expected:
            errors.append("退回必须交给原 implementer。")
        if not isinstance(dispatch, dict) or dispatch.get("worker_id") != expected:
            errors.append("receipt.dispatch.worker_id 必须为原 implementer。")

    if receipt.get("is_final_verifier") or receipt.get("verifier_role") == "final":
        verification = receipt.get("verification")
        if not isinstance(verification, dict):
            return [*errors, "最终 verifier receipt 缺少 verification 记录。"]
        mode = verification.get("mode")
        if mode == "reused":
            if (
                verification.get("tree_or_commit") != receipt.get("tree_or_commit")
                or verification.get("verification_config_digest")
                != receipt.get("verification_config_digest")
            ):
                errors.append("reused verification 必须匹配 tree_or_commit 和 verification_config_digest。")
        elif mode == "executed":
            runs = verification.get("runs")
            passed_profiles = {
                item.get("profile")
                for item in runs
                if isinstance(item, dict) and item.get("exit_code") == 0
            } if isinstance(runs, list) else set()
            if not {"quick", "full"}.issubset(passed_profiles):
                errors.append("executed verification 必须含 quick、full 和退出码 0。")
        else:
            errors.append("最终 verifier 的 verification.mode 只能为 reused 或 executed。")
    return errors


def render_receipt(value: dict, limit: int = 2000) -> str:
    try:
        rendered = json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)
    except (TypeError, ValueError) as exc:
        return f"错误：无法渲染收据（{exc}）。"
    if len(rendered) > limit:
        return f"错误：收据渲染结果超过 {limit} 字符限制。"
    return rendered


def has_han(value: str) -> bool:
    return any("\u4e00" <= char <= "\u9fff" for char in value)


def lint_human_text(path: Path, fixed_tokens: set[str]) -> list[str]:
    """Return Chinese lint errors for Markdown prose and JSON *_zh values."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"{path}：无法读取文件（{exc}）。"]
    if path.suffix == ".md":
        body = "\n".join(
            line.strip()
            for line in text.splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        )
        if body and body not in fixed_tokens and not has_han(body):
            return [f"{path}：Markdown 正文必须包含中文。"]
        return []
    if path.suffix != ".json":
        return []
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        return [f"{path}：JSON 格式错误（{exc.msg}）。"]

    errors: list[str] = []

    def visit(item: object, key: str = "") -> None:
        if isinstance(item, dict):
            for child_key, child_value in item.items():
                visit(child_value, str(child_key))
        elif isinstance(item, list):
            for child_value in item:
                visit(child_value, key)
        elif key.endswith("_zh") and (not isinstance(item, str) or not has_han(item)):
            errors.append(f"{path}：字段 {key} 必须包含中文。")

    visit(value)
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="检查任务循环工件。")
    subparsers = parser.add_subparsers(dest="command", required=True)
    lint = subparsers.add_parser("lint", help="检查人读文本是否含中文")
    lint.add_argument("--root", type=Path, required=True, help="工件模板目录")
    args = parser.parse_args(argv)
    if args.command != "lint":
        return 2
    if not args.root.is_dir():
        print(f"错误：工件目录不存在：{args.root}")
        return 2
    errors: list[str] = []
    for path in sorted(args.root.rglob("*")):
        if path.is_file() and path.suffix in {".md", ".json"}:
            errors.extend(lint_human_text(path, FIXED_TOKENS))
    if errors:
        print("\n".join(errors))
        print(f"中文文本检查失败：{len(errors)} 个问题。")
        return 1
    print("中文文本检查通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
