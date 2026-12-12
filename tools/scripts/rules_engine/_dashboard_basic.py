"""仪表盘基础路由：主页/趋势/CI 摘要/记录（自 dashboard 门面拆分；AST 逐字搬移）。"""

from __future__ import annotations

# mypy: disable-error-code="untyped-decorator"
import json
import sqlite3
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from fastapi import FastAPI

from tools.scripts.rules_engine._dashboard_queries import (
    get_comparison,
    get_language_stats,
    get_latest_report,
    get_trend_data,
)
from tools.scripts.rules_engine._dashboard_template import HTML_TEMPLATE
from tools.scripts.rules_engine.logger import logger
from tools.scripts.rules_engine.store import record_run

__all__ = ["_add_basic_routes", "_add_ci_routes", "_add_record_routes"]


def _add_basic_routes(app: FastAPI, conn: sqlite3.Connection) -> None:
    """Add basic dashboard routes."""

    from fastapi.responses import HTMLResponse

    @app.get("/", response_class=HTMLResponse)
    def dashboard() -> str:
        trend = get_trend_data(conn, 14)
        latest = get_latest_report(conn)
        lang_stats = get_language_stats(conn)
        comp = get_comparison(conn)
        html = (
            HTML_TEMPLATE.replace(
                "{{trend_data | safe}}",
                json.dumps(trend, ensure_ascii=False),
            )
            .replace(
                "{{latest_report | safe}}",
                json.dumps(latest, ensure_ascii=False) if latest else "null",
            )
            .replace(
                "{{language_data | safe}}",
                json.dumps(lang_stats, ensure_ascii=False),
            )
            .replace(
                "{{comparison_data | safe}}",
                json.dumps(comp, ensure_ascii=False) if comp else "null",
            )
        )
        return html

    @app.get("/api/trend")
    def api_trend(limit: int = 30) -> list[dict[str, Any]]:
        return get_trend_data(conn, limit)

    @app.get("/api/latest")
    def api_latest() -> dict[str, Any] | None:
        return get_latest_report(conn)

    @app.get("/api/languages")
    def api_languages() -> list[dict[str, Any]]:
        return get_language_stats(conn)

    @app.get("/api/comparison")
    def api_comparison() -> dict[str, Any] | None:
        return get_comparison(conn)


def _add_ci_routes(app: FastAPI, ci_data_dir: str | None) -> None:
    """Add CI data routes."""
    from pathlib import Path

    @app.get("/api/ci-summary")
    def api_ci_summary() -> dict[str, Any] | None:
        """Read CI-generated quality summary if available."""
        ci_dir = ci_data_dir
        if not ci_dir:
            ci_dir = str(Path.cwd() / ".quality-trends")
        summary_file = Path(ci_dir) / "summary.json"
        if summary_file.exists():
            try:
                data = json.loads(summary_file.read_text())
                return data if isinstance(data, dict) else None
            except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:  # noqa: BLE001 -- 读取 CI summary.json 解析边界
                logger.debug(f"CI summary 解析失败: {exc}")
        return None


def _add_record_routes(app: FastAPI, conn: sqlite3.Connection) -> None:
    """Add record routes."""

    @app.post("/api/record")
    def api_record(report: dict[str, Any]) -> dict[str, Any]:
        run_id = record_run(conn, report)
        return {"run_id": run_id, "status": "recorded"}
