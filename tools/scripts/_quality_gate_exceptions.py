"""质量门禁例外管理（ADR-108 拆分自 quality_gate.py）。

ExceptionManager 自原 quality_gate.py 逐字搬移，行为不变。
真源在本模块，门面 quality_gate.py 仅再导出。
"""

from __future__ import annotations

from datetime import datetime, timezone

from tools.scripts.config import ExceptionRule, GovernanceConfig, SeverityLevel, get_config
from tools.scripts.rules_engine.models import CheckResult, Issue


class ExceptionManager:
    """例外管理器"""

    def __init__(self, config: GovernanceConfig | None = None):
        self.config = config or get_config()
        self.exceptions: list[ExceptionRule] = list(self.config.exceptions)

    def add_exception(
        self,
        rule_id: str,
        paths: list[str],
        reason: str,
        expires: str | None = None,
        severity: SeverityLevel = SeverityLevel.WARNING,
        created_by: str = "",
    ) -> ExceptionRule:
        """添加例外规则"""
        import uuid

        exc = ExceptionRule(
            id=str(uuid.uuid4())[:8],
            rule=rule_id,
            paths=paths,
            reason=reason,
            expires=expires,
            severity=severity,
            created_by=created_by,
            created_at=datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
        )
        self.exceptions.append(exc)
        return exc

    def remove_exception(self, exception_id: str) -> bool:
        """移除例外规则"""
        for i, exc in enumerate(self.exceptions):
            if exc.id == exception_id:
                self.exceptions.pop(i)
                return True
        return False

    def get_active_exceptions(self, rule_id: str | None = None) -> list[ExceptionRule]:
        """获取当前有效的例外.

        V2.20 P4-4 拆分: 从 _is_expired 抽取过期判断, 主函数仅负责规则过滤 + 列表构造.
        """
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        active = []
        for exc in self.exceptions:
            if rule_id and exc.rule != rule_id:
                continue
            if self._is_expired(exc, now):
                continue
            active.append(exc)
        return active

    def _is_expired(self, exc: ExceptionRule, now: datetime) -> bool:
        """判断例外是否已过期.

        Args:
            exc: 例外规则
            now: 当前 UTC 时间

        Returns:
            True if exc.expires 存在且早于 now, 或 expires 解析失败 (按原行为放行)
        """
        if not exc.expires:
            return False
        try:
            exp_date = datetime.fromisoformat(exc.expires)
        except ValueError:
            return False
        return exp_date < now

    def is_excepted(self, file_path: str, rule_id: str, line: int | None = None) -> ExceptionRule | None:
        """检查文件/规则是否有例外"""
        for exc in self.get_active_exceptions(rule_id):
            # 简单的 glob 匹配
            import fnmatch

            for pattern in exc.paths:
                if fnmatch.fnmatch(file_path, pattern):
                    return exc
        return None

    def apply_exceptions(self, results: list[CheckResult]) -> list[CheckResult]:
        """应用例外规则到检查结果"""
        filtered_results = []
        for result in results:
            filtered_issues = []
            for issue in result.issues:
                exc = self.is_excepted(result.file, issue.rule_id, issue.line)
                if exc:
                    # 降级严重性
                    if exc.severity == SeverityLevel.INFO:
                        continue  # 完全忽略
                    # 创建降级后的 issue
                    filtered_issues.append(
                        Issue(
                            rule_id=issue.rule_id,
                            severity=exc.severity.value,
                            category=issue.category,
                            file=issue.file,
                            line=issue.line,
                            column=issue.column,
                            message=f"[EXCEPTED] {issue.message}",
                        )
                    )
                else:
                    filtered_issues.append(issue)

            filtered_results.append(
                CheckResult(
                    file=result.file,
                    issues=filtered_issues,
                    language=result.language,
                    skipped=result.skipped,
                )
            )

        return filtered_results
