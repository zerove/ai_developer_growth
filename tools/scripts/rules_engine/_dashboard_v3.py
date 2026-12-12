"""仪表盘 v3 路由：健康/检查/规则/状态（自 dashboard 门面拆分；AST 逐字搬移）。

跨模块数据函数（_load_rules_summary/_get_rule_docs/_get_db_size）调用点经
_resolve 按名解析门面当前属性（ADR-103 解析器模式），保住门面 patch 面。
"""

from __future__ import annotations

# mypy: disable-error-code="untyped-decorator"
import json
import sqlite3
import subprocess
import sys
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from fastapi import FastAPI

from tools.scripts.rules_engine._dashboard_queries import (
    get_comparison,
    get_latest_report,
    get_trend_data,
)

__all__ = [
    "_add_v3_check_route",
    "_add_v3_health_route",
    "_add_v3_rules_routes",
    "_add_v3_status_route",
]


def _resolve(name: str) -> Any:
    """经门面解析跨模块符号当前属性（ADR-103 解析器模式）。

    门面已加载时读门面属性（测试 patch 面）；未加载时回退数据子模块。
    """
    facade = sys.modules.get(f"{__package__}.dashboard")
    if facade is not None:
        return getattr(facade, name)
    from tools.scripts.rules_engine import _dashboard_data as _data

    return getattr(_data, name)


def _add_v3_health_route(app: FastAPI, conn: sqlite3.Connection) -> None:
    """Add v3 health route."""

    @app.get("/api/v3/health")
    def api_v3_health() -> dict[str, Any]:
        """Health check endpoint."""
        import logging
        from datetime import datetime

        db_ok = False
        try:
            conn.execute("SELECT 1")
            db_ok = True
        except sqlite3.Error as e:  # noqa: BLE001 -- 数据库健康检查：sqlite3 驱动错误即失败信号
            logging.getLogger(__name__).debug(f"Database health check failed: {e}")
        return {
            "status": "ok",
            "version": "3.0.0",
            "uptime": datetime.now().isoformat(),
            "database": "connected" if db_ok else "error",
        }


def _add_v3_check_route(app: FastAPI) -> None:
    """Add v3 check route."""

    @app.post("/api/v3/check")
    def api_v3_check(
        path: str = ".",
        lang: str | None = None,
        with_docs: bool = False,
        severity: str | None = None,
    ) -> dict[str, Any]:
        """Run adg check remotely.

        Args:
            path: File or directory to check.
            lang: Force language (skip auto-detection).
            with_docs: Include related documentation links.
            severity: Filter by severity (error/warning/info).
        """
        cmd = ["adg", "check", path, "--json"]
        if lang:
            cmd.extend(["--lang", lang])
        if with_docs:
            cmd.append("--with-docs")
        if severity:
            cmd.extend(["--severity", severity])

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            if result.returncode != 0:
                return {"status": "error", "message": result.stderr or "Check failed"}
            data = json.loads(result.stdout)
            return {"status": "ok", "data": data}
        except FileNotFoundError:
            return {"status": "error", "message": "adg command not found"}
        except subprocess.TimeoutExpired:
            return {"status": "error", "message": "Check timed out"}
        except json.JSONDecodeError as e:
            return {"status": "error", "message": f"Invalid JSON output: {e}"}


def _add_v3_rules_routes(app: FastAPI) -> None:
    """Add v3 rules routes."""

    @app.get("/api/v3/rules")
    def api_v3_rules(lang: str | None = None) -> dict[str, Any]:
        """List all available rules, optionally filtered by language."""
        try:
            from tools.scripts.adg_cli.rules import load_rules_for_language
        except ImportError:
            return {"status": "error", "message": "ADG rules module not available"}

        if lang:
            rules = load_rules_for_language(lang)
            return {"status": "ok", "language": lang, "rules": rules}
        return {"status": "ok", "languages": _resolve("_load_rules_summary")()}

    @app.get("/api/v3/rules/{rule_id}/docs")
    def api_v3_rule_docs(rule_id: str) -> dict[str, Any]:
        """Get related documentation for a specific rule."""
        return _resolve("_get_rule_docs")(rule_id)


def _add_v3_status_route(app: FastAPI, conn: sqlite3.Connection, db_path: str) -> None:
    """Add v3 status route."""

    @app.get("/api/v3/status")
    def api_v3_status() -> dict[str, Any]:
        """Dashboard aggregate status across all dimensions."""
        trend = get_trend_data(conn, 14)
        latest = get_latest_report(conn)
        comp = get_comparison(conn)
        return {
            "status": "ok",
            "summary": {
                "trend_points": len(trend),
                "latest_report": latest.get("summary") if latest else None,
                "comparison": comp,
                "database_size": _resolve("_get_db_size")(db_path),
            },
        }
