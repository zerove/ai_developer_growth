"""supply_runner 格式域真源（ADR-103）：SARIF/SPDX/CycloneDX 序列化与 SBOM 处理器。"""

from __future__ import annotations

import argparse
from typing import Any

from tools.scripts._supply_resolver import _resolve_attr
from tools.scripts.supply_chain import SBOM, ScanResult, Severity


def _to_sarif_supply_chain(result: ScanResult) -> dict[str, Any]:
    """Convert supply chain result to SARIF format"""
    rules = {}
    results = []

    for vuln in result.vulnerabilities:
        rule_id = vuln.id
        if rule_id not in rules:
            rules[rule_id] = {
                "id": rule_id,
                "name": vuln.id,
                "shortDescription": {"text": vuln.summary[:100]},
                "fullDescription": {"text": vuln.summary},
                "defaultConfiguration": {"level": _severity_to_sarif_level(vuln.severity)},
                "properties": {"tags": ["security", "supply-chain", vuln.source]},
            }
        results.append(
            {
                "ruleId": rule_id,
                "level": _severity_to_sarif_level(vuln.severity),
                "message": {"text": f"{vuln.affected_package}@{vuln.affected_version}: {vuln.summary}"},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": result.project_path},
                            "region": {"startLine": 1},
                        }
                    }
                ],
            }
        )

    return {
        "$schema": "https://schemastore.org/schemas/json/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "JCode Supply Chain Scanner",
                        "version": "1.0.0",
                        "rules": list(rules.values()),
                    }
                },
                "results": results,
            }
        ],
    }


def _severity_to_sarif_level(severity: Severity) -> str:
    mapping = {
        Severity.CRITICAL: "error",
        Severity.HIGH: "error",
        Severity.MEDIUM: "warning",
        Severity.LOW: "note",
        Severity.NONE: "note",
    }
    return mapping.get(severity, "note")


def _to_spdx_tagvalue(sbom: SBOM) -> str:
    """Convert SBOM to SPDX tag-value format"""
    lines = [
        "SPDXVersion: SPDX-2.3",
        "DataLicense: CC0-1.0",
        "SPDXID: SPDXRef-DOCUMENT",
        f"DocumentName: {sbom.name}",
        f"DocumentNamespace: https://jcode.dev/sbom/{sbom.name}-{sbom.version}",
        f"Created: {sbom.created_at}",
        "Creator: Tool: JCode Supply Chain Scanner",
        "",
    ]

    for i, pkg in enumerate(sbom.packages):
        lines.extend(
            [
                f"PackageName: {pkg.name}",
                f"SPDXID: SPDXRef-Package-{i}",
                f"PackageVersion: {pkg.version}",
                "PackageSupplier: NOASSERTION",
                "PackageDownloadLocation: NOASSERTION",
                "FilesAnalyzed: false",
                f"LicenseConcluded: {pkg.license or 'NOASSERTION'}",
                f"LicenseDeclared: {pkg.license or 'NOASSERTION'}",
                "CopyrightText: NOASSERTION",
                "",
            ]
        )

    return "\n".join(lines)


def _to_cyclonedx(sbom: SBOM) -> dict[str, Any]:
    """Convert SBOM to CycloneDX format (simplified)"""
    components = []
    for pkg in sbom.packages:
        components.append(
            {
                "type": "library",
                "name": pkg.name,
                "version": pkg.version,
                "purl": f"pkg:{pkg.ecosystem}/{pkg.name}@{pkg.version}",
                "licenses": [{"license": {"name": pkg.license or "NOASSERTION"}}] if pkg.license else [],
            }
        )

    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{sbom.name}-{sbom.version}",
        "metadata": {
            "timestamp": sbom.created_at,
            "tools": [{"name": "JCode Supply Chain Scanner", "version": "1.0"}],
            "component": {"name": sbom.name, "version": sbom.version},
        },
        "components": components,
    }


def _handle_supply_chain_sbom(args: argparse.Namespace) -> int:
    """Handle supply-chain sbom subcommand."""
    project_root = args.path
    if not project_root.exists():
        print(f"Path not found: {project_root}")
        return 1

    scanner = _resolve_attr("SupplyChainScanner")()
    sbom = scanner.generate_sbom(project_root, args.output)

    if args.format == "json":
        if args.output:
            print(f"SBOM written to {args.output}")
        else:
            print(sbom.to_json())
    elif args.format == "spdx":
        spdx = _to_spdx_tagvalue(sbom)
        if args.output:
            args.output.write_text(spdx)
            print(f"SBOM written to {args.output}")
        else:
            print(spdx)
    elif args.format == "cyclonedx":
        # CycloneDX format (simplified JSON)
        import json

        cyclonedx = _to_cyclonedx(sbom)
        if args.output:
            args.output.write_text(json.dumps(cyclonedx, indent=2))
            print(f"SBOM written to {args.output}")
        else:
            print(json.dumps(cyclonedx, indent=2))

    return 0


def _handle_sbom(args: argparse.Namespace) -> int:
    """Handle sbom command."""

    project_root = args.path
    if not project_root.exists():
        print(f"Path not found: {project_root}")
        return 1

    scanner = _resolve_attr("SupplyChainScanner")()
    sbom = scanner.generate_sbom(project_root, args.output)

    if args.format == "json":
        if args.output:
            print(f"SBOM written to {args.output}")
        else:
            print(sbom.to_json())
    elif args.format == "spdx":
        # SPDX tag-value format (简化版)
        spdx = _to_spdx_tagvalue(sbom)
        if args.output:
            args.output.write_text(spdx)
            print(f"SBOM written to {args.output}")
        else:
            print(spdx)

    return 0
