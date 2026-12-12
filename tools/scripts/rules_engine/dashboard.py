"""Quality Dashboard: FastAPI + SQLite web interface for code quality reports.

Usage:
    python -m tools.scripts.rules_engine.dashboard [--port PORT] [--db DB_PATH] [--ci-data-dir CI_DIR]

Dashboard shows:
- Quality trend charts (errors/warnings over time)
- File-level detail view
- Rule violation breakdown by category
- Historical comparison
- CI quality summary (from .quality-trends/summary.json)

API v2:
    GET  /             Dashboard HTML
    GET  /api/trend    Trend data (JSON)
    GET  /api/latest   Latest report (JSON)
    GET  /api/ci-summary  CI quality summary (JSON)
    POST /api/record   Record a quality run

API v3 (新增):
    GET  /api/v3/health         Service health check
    POST /api/v3/check          Run adg check remotely (--with-docs supported)
    GET  /api/v3/rules          List all available rules
    GET  /api/v3/rules/{rule_id}/docs  Get related docs for a rule
    GET  /api/v3/status         Dashboard aggregate status
"""

from __future__ import annotations

# mypy: disable-error-code="untyped-decorator"
import argparse
import json
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from fastapi import FastAPI

from tools.scripts.rules_engine._dashboard_basic import (
    _add_basic_routes,
    _add_ci_routes,
    _add_record_routes,
)
from tools.scripts.rules_engine._dashboard_data import (
    _get_db_size,
    _get_rule_docs,
    _load_rules_summary,
)
from tools.scripts.rules_engine._dashboard_queries import (
    get_comparison,
    get_language_stats,
    get_latest_report,
    get_trend_data,
)
from tools.scripts.rules_engine._dashboard_template import HTML_TEMPLATE
from tools.scripts.rules_engine._dashboard_v3 import (
    _add_v3_check_route,
    _add_v3_health_route,
    _add_v3_rules_routes,
    _add_v3_status_route,
)
from tools.scripts.rules_engine.logger import logger
from tools.scripts.rules_engine.store import (
    init_db,
    record_run,
)

__all__ = [
    "FastAPI",
    "HTML_TEMPLATE",
    "Path",
    "TYPE_CHECKING",
    "Any",
    "_add_basic_routes",
    "_add_ci_routes",
    "_add_record_routes",
    "_add_v3_check_route",
    "_add_v3_health_route",
    "_add_v3_rules_routes",
    "_add_v3_status_route",
    "_get_db_size",
    "_get_rule_docs",
    "_load_rules_summary",
    "argparse",
    "create_app",
    "get_comparison",
    "get_language_stats",
    "get_latest_report",
    "get_trend_data",
    "init_db",
    "json",
    "logger",
    "main",
    "record_run",
    "sqlite3",
    "subprocess",
    "sys",
]

# 门面（原 dashboard 拆分第二波）：create_app/main 留门面，
# 其全局即门面命名空间，create_app 调用经门面解析；
# main 内 create_app 调用经门面全局解析，patch("...dashboard.create_app") 替身到达。


def create_app(db_path: str = "adg_quality.db", ci_data_dir: str | None = None) -> Any:
    """Create FastAPI app for the quality dashboard.

    Args:
        db_path: SQLite database path.
        ci_data_dir: Optional path to CI-generated quality data (.quality-trends/).
    """
    try:
        from fastapi import FastAPI
    except ImportError:
        logger.info(
            "Error: FastAPI required. Install: pip install fastapi uvicorn",
            file=sys.stderr,
        )
        sys.exit(1)

    app = FastAPI(title="ADG Quality Dashboard")
    conn = init_db(db_path)

    _add_basic_routes(app, conn)
    _add_ci_routes(app, ci_data_dir)
    _add_record_routes(app, conn)
    _add_v3_health_route(app, conn)
    _add_v3_check_route(app)
    _add_v3_rules_routes(app)
    _add_v3_status_route(app, conn, db_path)

    return app


def main() -> None:
    """Run the quality dashboard server."""
    parser = argparse.ArgumentParser(description="ADG Quality Dashboard")
    parser.add_argument("--port", type=int, default=8765, help="Port (default: 8765)")
    parser.add_argument("--db", default="adg_quality.db", help="SQLite database path")
    parser.add_argument(
        "--ci-data-dir",
        default=None,
        help="CI quality data directory (.quality-trends/)",
    )
    args = parser.parse_args()

    app = create_app(args.db, ci_data_dir=args.ci_data_dir)

    try:
        import uvicorn

        uvicorn.run(app, host="0.0.0.0", port=args.port)  # nosec - dev only
    except ImportError:
        logger.info("Error: uvicorn required. Install: pip install uvicorn", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
