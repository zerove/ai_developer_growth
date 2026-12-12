"""supply_runner 验证域真源（ADR-103）：新鲜度检查与 PyPI 签名验证。

_verify_packages 为 patch 面，经门面解析（见 ADR-103 决策 2）。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from tools.scripts._supply_resolver import _resolve_attr
from tools.scripts.supply_chain import Dependency, PyPIMetadataClient, SignatureVerifier


def _check_dependency_freshness(project_root: Path, max_age: int) -> dict[str, Any]:
    """检查依赖新鲜度 (当前实现将全部依赖归为 unknown)。"""
    import datetime

    scanner = _resolve_attr("SupplyChainScanner")()
    sbom = scanner.sbom_generator.generate_from_project(project_root)
    all_deps = scanner._flatten_deps(sbom.packages)

    result: dict[str, Any] = {
        "project": str(project_root),
        "checked_at": datetime.datetime.now(tz=datetime.timezone.utc).isoformat(),
        "max_age_days": max_age,
        "total_dependencies": len(all_deps),
        "fresh": [],
        "stale": [],
        "unknown": [],
    }

    for dep in all_deps:
        # 真实实现应查询注册表获取最近更新日期; 当前归为 unknown
        result["unknown"].append({"name": dep.name, "version": dep.version, "ecosystem": dep.ecosystem})

    return result


def _print_freshness_text(project_root: Path, report: dict[str, Any]) -> None:
    """文本格式输出新鲜度报告。"""
    print(f"\n📅 Dependency Freshness: {project_root}")
    print(f"  Max age: {report['max_age_days']} days")
    print(f"  Total dependencies: {report['total_dependencies']}")
    print(f"  Fresh: {len(report['fresh'])}")
    print(f"  Stale: {len(report['stale'])}")
    print(f"  Unknown: {len(report['unknown'])}")

    if report["stale"]:
        print("\n📦 Stale dependencies:")
        for d in report["stale"]:
            print(
                f"  {d['name']}@{d['version']} ({d['ecosystem']}) - last updated {d.get('days_since_update', 'N/A')} days ago"
            )


def _handle_supply_chain_freshness(args: argparse.Namespace) -> int:
    """Handle supply-chain freshness subcommand."""
    project_root = args.path
    if not project_root.exists():
        print(f"Path not found: {project_root}")
        return 1

    report = _check_dependency_freshness(project_root, args.max_age_days)

    if args.format == "text":
        _print_freshness_text(project_root, report)
    elif args.format == "json":
        print(json.dumps(report, indent=2, ensure_ascii=False))

    if args.output:
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False))
        print(f"Freshness report written to {args.output}")

    return 0


def _verify_packages(project_root: Path, client: PyPIMetadataClient | None = None) -> dict[str, Any]:
    """逐依赖执行签名验证并汇总结果。"""
    import datetime

    scanner = _resolve_attr("SupplyChainScanner")()
    sbom = scanner.sbom_generator.generate_from_project(project_root)
    all_deps = scanner._flatten_deps(sbom.packages)
    client = client or PyPIMetadataClient()

    result: dict[str, Any] = {
        "project": str(project_root),
        "verified_at": datetime.datetime.now(tz=datetime.timezone.utc).isoformat(),
        "total_packages": len(all_deps),
        "verified": [],
        "unverified": [],
        # 元数据不可达 (网络/超时) 的依赖: 无法判定, 与"包不存在"分开统计
        "unverifiable": [],
        "failed": [],
    }

    for dep in all_deps:
        if dep.ecosystem != "pypi":
            result["unverified"].append(
                {"name": dep.name, "version": dep.version, "reason": f"No verifier for {dep.ecosystem}"}
            )
            continue
        _verify_one_dependency(dep, scanner.signature_verifier, client, result)

    return result


def _verify_one_dependency(
    dep: Dependency,
    verifier: SignatureVerifier,
    client: PyPIMetadataClient,
    result: dict[str, Any],
) -> None:
    """校验单个 PyPI 依赖是否存在满足其声明约束的发布版本 (就地写入 result)。

    先按精确版本校验; 清单里的 ">=0.23" 只是下界 (PyPI 上真实版本是 0.23.0),
    精确版本查不到时再按约束符解析实际发布版本。

    Args:
        dep: 依赖项 (含 name / version / specifier)
        verifier: 签名验证器 (精确版本存在性)
        client: PyPI 元数据客户端
        result: 汇总结果 (原地更新)
    """
    exact = verifier.verify_pypi_package(dep.name, dep.version)
    if exact.get("verified"):
        result["verified"].append({"name": dep.name, "version": dep.version, "details": exact})
        return

    resolved = client.resolve_version(dep.name, dep.version, dep.specifier)
    if resolved is not None:
        result["verified"].append(
            {
                "name": dep.name,
                "version": dep.version,
                "details": {
                    "verified": True,
                    "message": f"PyPI 包 {dep.name} 存在, 声明约束匹配发布版本 {resolved}",
                    "name": dep.name,
                    "declared_version": dep.version,
                    "resolved_version": resolved,
                    "release_files": len(client.release_versions(dep.name)),
                },
            }
        )
        return

    if client.metadata(dep.name) is None and not client.package_missing(dep.name):
        result["unverifiable"].append({"name": dep.name, "version": dep.version, "reason": "PyPI metadata unreachable"})
        return

    reason = exact.get("error") or "No verification data"
    if client.package_missing(dep.name):
        reason = "Package not found on PyPI"
    result["unverified"].append({"name": dep.name, "version": dep.version, "reason": reason})


def _print_verify_text(project_root: Path, report: dict[str, Any]) -> None:
    """文本格式输出验证报告。"""
    print(f"\n🔐 Supply Chain Verification: {project_root}")
    print(f"  Total packages: {report['total_packages']}")
    print(f"  Verified: {len(report['verified'])}")
    print(f"  Unverified: {len(report['unverified'])}")
    print(f"  Failed: {len(report['failed'])}")

    if report["unverified"]:
        print("\n⚠️ Unverified packages:")
        for u in report["unverified"][:10]:
            print(f"  {u['name']}@{u['version']}: {u['reason']}")
        if len(report["unverified"]) > 10:
            print(f"  ... and {len(report['unverified']) - 10} more")

    if report.get("unverifiable"):
        print("\n🌐 Unverifiable packages (PyPI 元数据不可达):")
        for u in report["unverifiable"][:10]:
            print(f"  {u['name']}@{u['version']}: {u['reason']}")
        if len(report["unverifiable"]) > 10:
            print(f"  ... and {len(report['unverifiable']) - 10} more")


def _handle_supply_chain_verify(args: argparse.Namespace) -> int:
    """Handle supply-chain verify subcommand."""
    project_root = args.path
    if not project_root.exists():
        print(f"Path not found: {project_root}")
        return 1

    report = _resolve_attr("_verify_packages")(project_root)

    if args.format == "text":
        _print_verify_text(project_root, report)
    elif args.format == "json":
        print(json.dumps(report, indent=2, ensure_ascii=False))

    if args.output:
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False))
        print(f"Verification report written to {args.output}")

    # 存在未验证包时返回非零 (严格模式)。
    # 元数据不可达 (网络抖动) 不直接阻断, 但若一个包都没能校验成功, 说明
    # 校验本身失效 (而不是依赖有问题), 同样阻断 —— 避免"查不到即放行"。
    if report["unverified"]:
        return 1
    if report["unverifiable"] and not report["verified"]:
        return 1
    return 0
