"""OSV 供应链漏洞扫描器。"""

from __future__ import annotations

import json
import logging
import urllib.request
from typing import Any

from ._sc_models import Dependency, Severity, Vulnerability

logger = logging.getLogger(__name__)


class OSVScanner:
    """OSV (Open Source Vulnerabilities) 扫描器"""

    OSV_API = "https://api.osv.dev/v1/querybatch"
    ECOSYSTEM_MAP = {
        "pypi": "PyPI",
        "npm": "npm",
        "cargo": "crates.io",
        "go": "Go",
        "maven": "Maven",
        "nuget": "NuGet",
        "rubygems": "RubyGems",
        "packagist": "Packagist",
    }

    def __init__(self, timeout: int = 30):
        self.timeout = timeout

    def scan_dependencies(self, dependencies: list[Dependency]) -> list[Vulnerability]:
        """批量扫描依赖漏洞.

        V2.20 P4-47 拆分: 抽 _build_osv_queries 收口依赖→OSV query 列表构造,
        _query_osv_batch 收口 HTTP 请求 + JSON 解析 + 漏洞遍历,
        主函数仅组装.
        """
        queries = self._build_osv_queries(dependencies)
        if not queries:
            return []
        try:
            return self._query_osv_batch(queries, dependencies)
        except Exception as e:  # noqa: BLE001 -- OSV API 批量查询为网络外部边界，失败记警告返空
            logger.warning(f"OSV scan failed: {e}")
            return []

    def _build_osv_queries(self, dependencies: list[Dependency]) -> list[dict[str, Any]]:
        """构造 OSV API 批量查询 payload.

        Args:
            dependencies: 依赖列表

        Returns:
            OSV query 列表
        """
        queries: list[dict[str, Any]] = []
        for dep in dependencies:
            ecosystem = self.ECOSYSTEM_MAP.get(dep.ecosystem.lower(), dep.ecosystem)
            queries.append(
                {
                    "package": {"name": dep.name, "ecosystem": ecosystem},
                    "version": dep.version,
                }
            )
        return queries

    def _query_osv_batch(self, queries: list[dict[str, Any]], dependencies: list[Dependency]) -> list[Vulnerability]:
        """执行 OSV API 批量查询 + 解析响应.

        Args:
            queries: OSV query 列表
            dependencies: 依赖列表 (与 queries 索引对齐)

        Returns:
            Vulnerability 列表
        """
        payload = json.dumps({"queries": queries}).encode()
        req = urllib.request.Request(
            self.OSV_API,
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as response:  # nosec B310
            data = json.loads(response.read().decode())

        vulns: list[Vulnerability] = []
        for i, result in enumerate(data.get("results", [])):
            dep = dependencies[i]
            for vuln_data in result.get("vulns", []):
                vulns.append(self._parse_osv_vuln(vuln_data, dep))
        return vulns

    def _parse_osv_vuln(self, data: dict[str, Any], dep: Dependency) -> Vulnerability:
        """解析单个 OSV 漏洞.

        V2.20 P4-38 拆分: 抽 _extract_cvss_severity 收口 CVSS 解析 + 等级判定,
        _extract_fixed_version 收口 3 层嵌套 fixed 提取.
        主函数仅构造 Vulnerability 对象.
        """
        severity, cvss_score, cvss_vector = self._extract_cvss_severity(data.get("severity", []))
        fixed_version = self._extract_fixed_version(data.get("affected", []))

        return Vulnerability(
            id=data.get("id", ""),
            source="OSV",
            summary=data.get("summary", ""),
            severity=severity,
            affected_package=dep.name,
            affected_version=dep.version,
            fixed_version=fixed_version,
            references=[r.get("url", "") for r in data.get("references", [])],
            published_at=data.get("published"),
            modified_at=data.get("modified"),
            cvss_score=cvss_score,
            cvss_vector=cvss_vector,
        )

    def _extract_cvss_severity(self, severities: list[dict[str, Any]]) -> tuple[Severity, float | None, str | None]:
        """从 OSV severity 列表提取 CVSS_V3 分数并映射到 Severity 等级.

        V2.20 P4-46 拆分: 抽 _score_to_severity 收口 CVSS 分数到 Severity 等级映射,
        主函数仅 for + 守卫 + break.
        """
        severity = Severity.NONE
        cvss_score: float | None = None
        cvss_vector: str | None = None

        for sev in severities:
            if sev.get("type") != "CVSS_V3":
                continue
            cvss_score = sev.get("score")
            cvss_vector = sev.get("vector")
            if cvss_score is not None:
                severity = self._score_to_severity(cvss_score)
            break

        return severity, cvss_score, cvss_vector

    @staticmethod
    def _score_to_severity(score: float) -> Severity:
        """CVSS_V3 分数映射到 Severity 等级 (模块级 helper).

        Args:
            score: CVSS 分数 (0.0-10.0)

        Returns:
            Severity 等级
        """
        if score >= 9.0:
            return Severity.CRITICAL
        if score >= 7.0:
            return Severity.HIGH
        if score >= 4.0:
            return Severity.MEDIUM
        return Severity.LOW

    def _extract_fixed_version(self, affected: list[dict[str, Any]]) -> str | None:
        """从 OSV affected 列表提取首个 fixed version.

        Args:
            affected: OSV affected 列表

        Returns:
            fixed version 字符串 (None if 未找到)
        """
        for entry in affected:
            for r in entry.get("ranges", []):
                for event in r.get("events", []):
                    if "fixed" in event:
                        return event["fixed"]
        return None
