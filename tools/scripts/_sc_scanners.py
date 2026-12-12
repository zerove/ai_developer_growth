"""供应链扫描器 (从 supply_chain.py 拆分).

OSVScanner / GHSASource / LicenseChecker / SignatureVerifier / SupplyChainScanner.
由 supply_chain.py facade 统一 re-export.
"""

from __future__ import annotations

import json
import logging
import urllib.request
from pathlib import Path
from typing import Any

from ._license_checker import LicenseChecker as LicenseChecker
from ._osv_scanner import OSVScanner as OSVScanner
from ._sc_models import SBOM, Dependency, LicensePolicy, ScanResult, Severity, Vulnerability
from ._sc_sbom import SBOMGenerator
from ._signature_verifier import SignatureVerifier as SignatureVerifier

logger = logging.getLogger(__name__)


def _parse_ghsa_severity(raw: object | None) -> Severity:
    """将 GHSA severity 字符串映射为 Severity 枚举 (模块级 helper).

    Args:
        raw: GHSA API 返回的 severity 字段 (如 "high", "moderate", "low", "critical")

    Returns:
        Severity 枚举
    """
    normalized = str(raw).lower() if raw is not None else ""
    mapping = {
        "critical": Severity.CRITICAL,
        "high": Severity.HIGH,
        "moderate": Severity.MEDIUM,
        "medium": Severity.MEDIUM,
        "low": Severity.LOW,
    }
    return mapping.get(normalized, Severity.NONE)


class GHSASource:
    """GHSA (GitHub Security Advisories) 数据源"""

    def __init__(self, github_token: str | None = None):
        self.github_token = github_token

    def fetch_advisories(self, ecosystem: str, package: str) -> list[Vulnerability]:
        """获取 GHSA 公告 (GitHub Security Advisories API).

        Args:
            ecosystem: 包生态 (如 pypi, npm)
            package: 包名

        Returns:
            Vulnerability 列表, API 失败时返回空列表
        """
        url = f"https://api.github.com/advisories?ecosystem={ecosystem}&affects={package}"
        req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
        if self.github_token:
            req.add_header("Authorization", f"Bearer {self.github_token}")
        try:
            # nosec B310 - scheme/host 是字面量 https://api.github.com，插值只落在 query
            with urllib.request.urlopen(req, timeout=30) as resp:  # nosec B310
                advisories: list[dict[str, Any]] = json.loads(resp.read().decode())
        except Exception as e:  # noqa: BLE001 -- GHSA API 网络外部边界，失败记警告返空
            logger.warning(f"GHSA fetch failed for {package}: {e}")
            return []

        vulns: list[Vulnerability] = []
        for adv in advisories:
            for affected in adv.get("vulnerabilities", []):
                pkg_info = affected.get("package") or {}
                vulns.append(
                    Vulnerability(
                        id=adv.get("ghsa_id", f"GHSA-{package}"),
                        source="GHSA",
                        summary=adv.get("summary", ""),
                        severity=_parse_ghsa_severity(adv.get("severity")),
                        affected_package=pkg_info.get("name", package),
                        affected_version=affected.get("vulnerable_version_range", "*"),
                        fixed_version=affected.get("patched_versions"),
                        references=[r.get("url", "") for r in adv.get("references", []) if r.get("url")],
                        published_at=adv.get("published_at"),
                        modified_at=adv.get("updated_at"),
                        cvss_score=adv.get("cvss", {}).get("score"),
                        cvss_vector=adv.get("cvss", {}).get("vector_string"),
                    )
                )
        return vulns


class SupplyChainScanner:
    """供应链安全扫描器主入口"""

    def __init__(
        self,
        osv_timeout: int = 30,
        license_policy: dict[str, LicensePolicy] | None = None,
    ):
        self.osv_scanner = OSVScanner(timeout=osv_timeout)
        self.license_checker = LicenseChecker(policy=license_policy)
        self.sbom_generator = SBOMGenerator()
        self.signature_verifier = SignatureVerifier()

    def scan_project(self, project_root: Path) -> ScanResult:
        """扫描整个项目.

        V2.20 P4-37 拆分: 抽 _link_vulns_to_deps 收口漏洞关联,
        _build_scan_summary 收口 summary 字段计算.
        主函数仅 4 段线性: SBOM → vulns → license → summary.
        """
        sbom = self.sbom_generator.generate_from_project(project_root)
        all_deps = self._flatten_deps(sbom.packages)
        vulns = self.osv_scanner.scan_dependencies(all_deps)
        self._link_vulns_to_deps(vulns, all_deps)
        license_issues, license_review = self.license_checker.evaluate_dependencies(all_deps)

        return ScanResult(
            project_path=str(project_root),
            dependencies=all_deps,
            vulnerabilities=vulns,
            license_issues=license_issues,
            license_review=license_review,
            summary=self._build_scan_summary(all_deps, vulns, license_issues, license_review),
        )

    def _link_vulns_to_deps(self, vulns: list[Vulnerability], all_deps: list[Dependency]) -> None:
        """将漏洞关联到对应依赖对象 (in-place 修改).

        Args:
            vulns: 漏洞列表
            all_deps: 依赖列表 (in-place 写 vulnerabilities)
        """
        vuln_by_package: dict[str, list[Vulnerability]] = {}
        for v in vulns:
            vuln_by_package.setdefault(v.affected_package, []).append(v)

        for dep in all_deps:
            if dep.name in vuln_by_package:
                dep.vulnerabilities = vuln_by_package[dep.name]

    def _build_scan_summary(
        self,
        all_deps: list[Dependency],
        vulns: list[Vulnerability],
        license_issues: list[str],
        license_review: list[str] | None = None,
    ) -> dict[str, object]:
        """构建扫描汇总字段.

        V2.20 P4-45 拆分: 抽 _count_vulns_by_severity 收口 4 行 vuln 计数,
        _count_direct_deps 收口 is_direct 计数, 主函数仅 dict 字面量构造.
        """
        return {
            "total_dependencies": len(all_deps),
            "direct_dependencies": self._count_direct_deps(all_deps),
            "vulnerabilities": len(vulns),
            "critical": self._count_vulns_by_severity(vulns, Severity.CRITICAL),
            "high": self._count_vulns_by_severity(vulns, Severity.HIGH),
            "medium": self._count_vulns_by_severity(vulns, Severity.MEDIUM),
            "low": self._count_vulns_by_severity(vulns, Severity.LOW),
            "license_issues": len(license_issues),
            "license_review": len(license_review or []),
        }

    @staticmethod
    def _count_vulns_by_severity(vulns: list[Vulnerability], severity: Severity) -> int:
        """按 severity 计数 vulns (模块级 helper).

        Args:
            vulns: 漏洞列表
            severity: 严重等级

        Returns:
            该等级漏洞数
        """
        return sum(1 for v in vulns if v.severity == severity)

    @staticmethod
    def _count_direct_deps(deps: list[Dependency]) -> int:
        """计数直接依赖 (模块级 helper).

        Args:
            deps: 依赖列表

        Returns:
            is_direct=True 数量
        """
        return sum(1 for d in deps if d.is_direct)

    def _flatten_deps(self, deps: list[Dependency]) -> list[Dependency]:
        """扁平化依赖树"""
        result = []
        for dep in deps:
            result.append(dep)
            result.extend(self._flatten_deps(dep.dependencies))
        return result

    def generate_sbom(self, project_root: Path, output: Path | None = None) -> SBOM:
        """生成 SBOM (多语言支持)"""
        sbom = self.sbom_generator.generate_from_project(project_root)

        # 扫描漏洞并关联
        all_deps = self._flatten_deps(sbom.packages)
        vulns = self.osv_scanner.scan_dependencies(all_deps)

        vuln_by_package: dict[str, list[Vulnerability]] = {}
        for v in vulns:
            vuln_by_package.setdefault(v.affected_package, []).append(v)

        for dep in all_deps:
            if dep.name in vuln_by_package:
                dep.vulnerabilities = vuln_by_package[dep.name]

        # 更新 sbom
        sbom.packages = all_deps

        if output:
            output.write_text(sbom.to_json())

        return sbom
