"""质量门禁基线管理（ADR-108 拆分自 quality_gate.py）。

BaselineError 与 BaselineManager 自原 quality_gate.py 逐字搬移，行为不变。
logger 名保持 tools.scripts.quality_gate（与门面同一 logger 对象），
避免基线告警日志名随拆分漂移。
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from tools.scripts.config import BaselineConfig
from tools.scripts.hooks.baseline import _issue_key
from tools.scripts.rules_engine.models import CheckResult

logger = logging.getLogger("tools.scripts.quality_gate")


class BaselineError(Exception):
    """基线文件为退役旧格式时抛出（ADR-091）。"""


class BaselineManager:
    """基线管理器（计数模型，ADR-091 收敛至棘轮基线 schema）。

    基线格式与 tools/scripts/hooks/baseline.py 的棘轮基线共用同一模型：
    {"version": "1.0", "files": {路径: {问题键: 计数}}}。问题键采用棘轮侧
    _issue_key（类型 + 归一化消息），容忍行号漂移；比较以计数差为准：
    当前计数超过基线的部分计为新增（含计数上升），基线中多出的计为已修复。
    """

    def __init__(self, config: BaselineConfig | None = None):
        self.config = config or BaselineConfig()
        self.baseline_path = Path(self.config.path)
        self._baseline_cache: dict[str, Any] = {"files": {}}

    def _current_index(self, results: list[CheckResult]) -> dict[str, dict[str, list[dict[str, Any]]]]:
        """展开 CheckResult 的 issues，按文件归集为问题键 -> 明细列表（计数 = 列表长度）。"""
        index: dict[str, dict[str, list[dict[str, Any]]]] = {}
        for r in results:
            for issue in r.issues:
                key = _issue_key({"type": issue.rule_id, "message": issue.message})
                index.setdefault(issue.file, {}).setdefault(key, []).append(
                    {
                        "rule_id": issue.rule_id,
                        "line": issue.line,
                        "col": issue.column,
                        "severity": issue.severity,
                        "message": issue.message,
                    }
                )
        return index

    def _to_counts(self, index: dict[str, dict[str, list[dict[str, Any]]]]) -> dict[str, dict[str, int]]:
        """明细索引转计数模型（基线文件格式）。"""
        return {f: {k: len(v) for k, v in per_file.items()} for f, per_file in index.items()}

    def load_baseline(self, path: str | Path | None = None) -> dict[str, Any]:
        """加载基线（棘轮计数 schema）；缺省读配置路径，旧明细格式显式报错。"""
        p = Path(path) if path is not None else self.baseline_path
        if not p.exists():
            logger.warning("基线文件不存在: %s", p)
            return {"version": "1.0", "files": {}}
        data = json.loads(p.read_text(encoding="utf-8"))
        for f, per_file in data.get("files", {}).items():
            for k, v in per_file.items():
                if not isinstance(v, int):
                    raise BaselineError(
                        f"基线 {p} 中 {f}#{k} 为旧明细格式 (ADR-091 已退役)，"
                        "请运行 baseline recompute 以棘轮计数 schema 重生成"
                    )
        self._baseline_cache = data
        return data

    def save_baseline(self, baseline: dict[str, Any], path: str | Path | None = None) -> None:
        """保存基线为棘轮计数 schema（缺省写配置路径；写入前剔除空文件与零计数）。"""
        files = {
            f: {k: c for k, c in per_file.items() if c > 0}
            for f, per_file in baseline.get("files", {}).items()
            if any(c > 0 for c in per_file.values())
        }
        p = Path(path) if path is not None else self.baseline_path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(
            json.dumps({"version": "1.0", "files": files}, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        self._baseline_cache = {"version": "1.0", "files": files}

    def get_baseline(self) -> dict[str, Any]:
        """取当前缓存基线（未加载时读配置路径）。"""
        if not self._baseline_cache.get("files"):
            return self.load_baseline(self.baseline_path)
        return self._baseline_cache

    def update_baseline(self, issues: list[CheckResult]) -> dict[str, Any]:
        """由检查结果生成计数基线并落盘（实现 _ensure_baseline 的回调契约）。"""
        baseline = {"version": "1.0", "files": self._to_counts(self._current_index(issues))}
        self.save_baseline(baseline, self.baseline_path)
        return baseline

    def compare_with_baseline(
        self, current_issues: list[CheckResult], baseline: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """计数差比较：当前超出基线的明细计为新增，基线多出的计为已修复。"""
        if baseline is None:
            baseline = self.get_baseline()
        base_files: dict[str, Any] = baseline.get("files", {})
        current = self._current_index(current_issues)
        new_issues: list[dict[str, Any]] = []
        fixed_count = 0
        unchanged_count = 0
        for f, per_key in current.items():
            base_per_key: dict[str, int] = base_files.get(f, {})
            for k, details in per_key.items():
                base_count = base_per_key.get(k, 0)
                unchanged_count += min(len(details), base_count)
                new_issues.extend(details[base_count:])
        for f, per_key in base_files.items():
            current_per_key = current.get(f, {})
            for k, base_count in per_key.items():
                fixed_count += max(0, base_count - len(current_per_key.get(k, [])))
        return {
            "new": new_issues,
            "fixed_count": fixed_count,
            "unchanged_count": unchanged_count,
            "summary": {
                "new_count": len(new_issues),
                "fixed_count": fixed_count,
                "unchanged_count": unchanged_count,
            },
        }
