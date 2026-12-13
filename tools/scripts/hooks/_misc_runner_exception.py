"""misc_runner exception 命令域真源（ADR-103 模式）。

从 ``misc_runner.py`` 按 AST 段落逐字搬移 exception 簇 9 函数；函数体零改动，
仅 ``_handle_exception`` 的分发调用点经门面解析器（ADR-103 模式）到达，
使测试对门面属性的 patch.object 替换在真实调用路径生效。
注释中文语义保全。
"""

from __future__ import annotations

import argparse
import datetime
from pathlib import Path
from typing import Any

from tools.scripts.exception_manager import (
    EnhancedExceptionManager,
    ExceptionStatus,
    create_enhanced_manager,
)
from tools.scripts.hooks._misc_runner_resolver import _resolve_attr


def _make_exception_manager() -> EnhancedExceptionManager:
    """创建例外管理器实例。"""
    return create_enhanced_manager(
        config_path=Path(".jcode/governance.yaml"),
        repo_path=Path("."),
    )


def _exception_request(manager: EnhancedExceptionManager, args: argparse.Namespace) -> int:
    """处理 exception request 子命令。"""
    paths = [p.strip() for p in args.paths.split(",")]
    reviewers = [r.strip() for r in args.reviewers.split(",")] if args.reviewers else None

    req = manager.request_exception(
        rule_id=args.rule_id,
        paths=paths,
        reason=args.reason,
        severity=args.severity,
        requested_severity=args.requested_severity,
        expires=args.expires,
        created_by=args.created_by,
        reviewers=reviewers,
    )

    print(f"✅ Exception request created: {req.id}")
    print(f"   Rule: {req.rule_id}")
    print(f"   Paths: {', '.join(req.paths)}")
    print(f"   Reason: {req.reason}")
    print(f"   Severity: {req.severity} -> {req.requested_severity}")
    print(f"   Expires: {req.expires or 'Never'}")
    print(f"   Status: {req.status.value}")
    return 0


def _exception_review(manager: EnhancedExceptionManager, args: argparse.Namespace, action: str) -> int:
    """处理 approve/reject/revoke 三个审批动作。"""
    if action == "approve":
        ok, fail_msg = (
            manager.approve_exception(args.request_id, args.reviewer, args.comment),
            "not approved (may not be pending)",
        )
        ok_msg = "approved"
    elif action == "reject":
        ok, fail_msg = (
            manager.reject_exception(args.request_id, args.reviewer, args.comment),
            "not rejected (may not be pending)",
        )
        ok_msg = "rejected"
    else:
        ok, fail_msg = manager.revoke_exception(args.request_id), "not found"
        ok_msg = "revoked"

    if ok:
        print(f"✅ Exception {args.request_id} {ok_msg}")
        return 0
    print(f"❌ Exception {args.request_id} {fail_msg}")
    return 1


def _exception_list(manager: EnhancedExceptionManager, args: argparse.Namespace) -> int:
    """处理 exception list 子命令。"""
    status_filter = ExceptionStatus(args.status) if args.status else None
    requests = manager.approval.list_requests(status_filter)

    if getattr(args, "format", "text") == "json":
        _write_exception_list_json(requests, getattr(args, "output", None))
        return 0

    if not requests:
        print("No exception requests found")
        return 0

    for req in requests:
        status_icon = {
            ExceptionStatus.PENDING: "⏳",
            ExceptionStatus.APPROVED: "✅",
            ExceptionStatus.REJECTED: "❌",
            ExceptionStatus.EXPIRED: "⏰",
            ExceptionStatus.REVOKED: "🚫",
        }.get(req.status, "?")
        print(f"{status_icon} {req.id} [{req.status.value}] {req.rule_id} - {req.created_by} ({req.created_at[:10]})")
        if req.expires:
            print(f"    Expires: {req.expires}")
    return 0


def _to_rfc3339(value: str | None) -> str:
    """把到期时间归一化为 RFC3339 (UTC)。

    例外清单里的到期时间常写成 "2026-08-24" 或 "2026-08-24T09:00:00"（无时区），
    而 OPA 的 `time.parse_rfc3339_ns` 只接受带时区偏移的 RFC3339 —— 解析失败
    时规则体未定义，例外到期规则会**永远不触发**（静默失效）。这里统一补成 UTC。

    Args:
        value: 原始到期时间文本

    Returns:
        RFC3339 时间串; 空值返回空串, 无法解析时原样返回
    """
    if not value:
        return ""
    text = value.strip()
    try:
        parsed = datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return text
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.timezone.utc)
    return parsed.astimezone(datetime.timezone.utc).isoformat().replace("+00:00", "Z")


def _write_exception_list_json(requests: list[Any], output_path: Path | None) -> None:
    """把例外申请写成 JSON (Policy as Code 的输入)。

    字段名同时给出 rego 策略期望的别名 (expires_at / cve_id), 避免策略侧
    因为字段名对不上而永远匹配不到例外; 到期时间统一归一化为 RFC3339。
    """
    import json

    payload: list[dict[str, Any]] = []
    for req in requests:
        item = dict(req.to_dict())
        item["status"] = req.status.value
        item["expires_at"] = _to_rfc3339(req.expires)
        item["cve_id"] = req.rule_id
        payload.append(item)
    text = json.dumps(payload, indent=2, ensure_ascii=False, default=str)
    if output_path:
        output_path.write_text(text, encoding="utf-8")
        print(f"Exception list written to {output_path}")
    else:
        print(text)


def _exception_check_expirations(manager: EnhancedExceptionManager) -> int:
    """处理 check-expirations 子命令。"""
    alerts = manager.check_expirations()
    if not alerts:
        print("✅ No exceptions expiring soon")
        return 0

    print(f"⚠️  Found {len(alerts)} expiring exception(s):")
    for alert in alerts:
        print(f"  [{alert.days_until_expiry}d] {alert.request_id} - {alert.rule_id} (expires {alert.expires_at})")
    return 0


def _exception_sync_gitops(manager: EnhancedExceptionManager) -> int:
    """处理 sync-gitops 子命令。"""
    if not manager.gitops:
        print("❌ GitOps not configured (repo_path required)")
        return 1

    manager.gitops.pull_latest()
    success = manager.gitops.sync_to_git(manager.get_all_requests())
    if success:
        print("✅ Exceptions synced to GitOps repo")
        return 0
    print("❌ Failed to sync exceptions")
    return 1


def _handle_exception(args: argparse.Namespace) -> int:
    """Handle exception command."""
    manager = _resolve_attr("_make_exception_manager")()
    action = args.exception_action

    if action == "request":
        return _resolve_attr("_exception_request")(manager, args)
    if action in ("approve", "reject", "revoke"):
        return _resolve_attr("_exception_review")(manager, args, action)
    if action == "list":
        return _resolve_attr("_exception_list")(manager, args)
    if action == "check-expirations":
        return _resolve_attr("_exception_check_expirations")(manager)
    if action == "audit":
        import json

        report = manager.generate_audit_report()
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    if action == "sync-gitops":
        return _resolve_attr("_exception_sync_gitops")(manager)

    print(f"Unknown exception action: {action}")
    return 1
