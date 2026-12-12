"""
Baseline/Exception Manager - 增强版

核心增强功能:
- 例外审批流 (申请 → 审核 → 批准/拒绝)
- 到期告警 (提前 N 天通知)
- GitOps 同步 (双向同步例外规则到 Git 仓库)
- 审计日志
"""

from __future__ import annotations

import logging
import subprocess  # noqa: F401 -- 门面 patch 面（tests patch tools.scripts.exception_manager.subprocess.run），保留模块引用
import threading  # noqa: F401 -- 门面 patch 面（tests patch tools.scripts.exception_manager.threading.Thread），保留模块引用
from pathlib import Path

# 数据模型层已拆到 _exception_models.py, 这里显式 re-export 保持公开 API 与导入路径不变
from ._exception_approval import ApprovalWorkflow as ApprovalWorkflow
from ._exception_enhanced import EnhancedExceptionManager as EnhancedExceptionManager
from ._exception_expiration import ExpirationManager as ExpirationManager
from ._exception_gitops import GitOpsSync as GitOpsSync
from ._exception_models import (
    ApprovalAction as ApprovalAction,
)
from ._exception_models import (
    ApprovalRecord as ApprovalRecord,
)
from ._exception_models import (
    ExceptionRequest as ExceptionRequest,
)
from ._exception_models import (
    ExceptionStatus as ExceptionStatus,
)
from ._exception_models import (
    ExpirationAlert as ExpirationAlert,
)

__all__ = [
    "ExceptionStatus",
    "ApprovalAction",
    "ExceptionRequest",
    "ApprovalRecord",
    "ExpirationAlert",
    "ApprovalWorkflow",
    "ExpirationManager",
    "GitOpsSync",
    "EnhancedExceptionManager",
    "create_enhanced_manager",
]

logger = logging.getLogger(__name__)


def create_enhanced_manager(
    config_path: Path | None = None,
    repo_path: Path | None = None,
    required_approvals: int = 1,
    auto_approve_owners: list[str] | None = None,
    notification_webhook: str | None = None,
    alert_days: list[int] | None = None,
) -> EnhancedExceptionManager:
    """工厂函数：创建增强版例外管理器"""
    gitops = None
    if repo_path:
        gitops = GitOpsSync(repo_path=repo_path)

    approval = ApprovalWorkflow(
        required_approvals=required_approvals,
        auto_approve_owners=auto_approve_owners,
        notification_webhook=notification_webhook,
    )

    expiration = ExpirationManager(
        alert_days=alert_days,
        notification_webhook=notification_webhook,
    )

    return EnhancedExceptionManager(
        config_path=config_path,
        gitops=gitops,
        approval_workflow=approval,
        expiration_manager=expiration,
    )
