"""supply_runner 许可证域真源（ADR-103）：允许清单、策略加载与许可证归因。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from tools.scripts.supply_chain import LicensePolicy, PyPIMetadataClient, ScanResult, SupplyChainScanner


def _load_review_allowlist(path: Path | None) -> list[dict[str, object]]:
    """加载 license review 豁免清单 (已知可接受项)。"""
    if not path or not path.exists():
        return []
    raw = path.read_text(encoding="utf-8")
    data: object
    if path.suffix.lower() in {".yaml", ".yml"}:
        import yaml

        data = yaml.safe_load(raw)
    else:
        data = json.loads(raw)
    if isinstance(data, dict):
        if isinstance(data.get("accepted"), list):
            items = data["accepted"]
        elif isinstance(data.get("items"), list):
            items = data["items"]
        else:
            items = []
    elif isinstance(data, list):
        items = data
    else:
        items = []
    return [it for it in items if isinstance(it, dict)]


def _review_item_matches_allow(entry: dict[str, object], item: dict[str, object]) -> bool:
    """豁免项匹配: 仅比较 allowlist 中显式声明的键。"""
    for key in ("ecosystem", "name", "version", "cause", "license"):
        if key in entry and entry.get(key) is not None and str(entry.get(key)) != str(item.get(key)):
            return False
    return bool(entry)


def _synthesize_review_items(result: ScanResult) -> list[dict[str, object]]:
    """无富归因时从依赖状态合成基础 license review 台账项。"""
    synthesized: list[dict[str, object]] = []
    for dep in result.dependencies:
        if dep.license_policy != LicensePolicy.REVIEW:
            continue
        cause = "policy_review" if dep.license else "unknown_license"
        synthesized.append(
            {
                "name": dep.name,
                "version": dep.version,
                "ecosystem": dep.ecosystem,
                "license": dep.license,
                "policy": dep.license_policy.value,
                "cause": cause,
                "message": f"REVIEW needed: {dep.name}@{dep.version} ({dep.license})",
            }
        )
    return synthesized


def _partition_review_items(
    items: list[dict[str, object]], entries: list[dict[str, object]]
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    """按豁免清单拆分待复核项为 (保留, 已接受)。"""
    kept: list[dict[str, object]] = []
    accepted: list[dict[str, object]] = []
    for raw in items:
        if not isinstance(raw, dict):
            continue
        if any(_review_item_matches_allow(e, raw) for e in entries):
            acc = dict(raw)
            acc["accepted"] = True
            accepted.append(acc)
        else:
            kept.append(raw)
    return kept, accepted


def _filter_review_messages(messages: list[str], accepted: list[dict[str, object]]) -> list[str]:
    """同步过滤 license_review 字符串列表。"""
    if not accepted:
        return list(messages)
    filtered: list[str] = []
    for msg in messages:
        drop = False
        for acc in accepted:
            if str(acc.get("message", "")) == msg:
                drop = True
                break
            token = f"{acc.get('name', '')}@{acc.get('version', '')}"
            if token and token in msg:
                drop = True
                break
        if not drop:
            filtered.append(msg)
    return filtered


def _apply_review_allowlist(args: argparse.Namespace, result: ScanResult) -> None:
    """应用 license review 豁免清单, 从待复核集合中移除已知可接受项。"""
    entries = _load_review_allowlist(getattr(args, "review_allowlist", None))
    if not entries:
        return
    items = result.summary.get("license_review_items", [])
    items = items if isinstance(items, list) else []
    if not items and result.license_review:
        items = _synthesize_review_items(result)
    kept, accepted = _partition_review_items([it for it in items if isinstance(it, dict)], entries)
    result.license_review = _filter_review_messages(result.license_review, accepted)
    unreachable = sum(1 for it in kept if str(it.get("cause")) == "unreachable")
    unknown = sum(1 for it in kept if str(it.get("cause")) == "unknown_license")
    result.summary["license_review_items"] = kept
    result.summary["license_review"] = len(result.license_review)
    result.summary["license_review_unreachable"] = unreachable
    result.summary["license_review_unknown"] = unknown
    result.summary["license_review_accepted"] = len(accepted)
    if accepted:
        result.summary["license_review_accepted_items"] = accepted


def _load_license_policy(policy_file: Path | None) -> dict[str, LicensePolicy] | None:
    """从 YAML 策略文件加载许可证白/黑名单。"""
    if not (policy_file and policy_file.exists()):
        return None

    import yaml

    with open(policy_file) as f:
        policy = yaml.safe_load(f)
    license_policy: dict[str, LicensePolicy] = {}
    for lic in policy.get("allowed_licenses", []):
        license_policy[lic] = LicensePolicy.ALLOW
    for lic in policy.get("disallowed_licenses", []):
        license_policy[lic] = LicensePolicy.DENY
    return license_policy


def _resolve_licenses(scanner: SupplyChainScanner, result: ScanResult, client: PyPIMetadataClient) -> None:
    """补齐依赖许可证并重算许可证策略。

    清单文件 (pyproject/requirements) 不声明依赖自身的许可证, 扫描结果里的
    license 恒为 None → 全部落进"待复核"分支, 合规检查失去判别力。这里从
    PyPI 元数据补齐许可证, 再按策略重算 (禁用许可证 → 阻断项)。
    """
    for dep in result.dependencies:
        if dep.license or dep.ecosystem != "pypi":
            continue
        dep.license = client.license_of(dep.name)
    result.license_issues, result.license_review = scanner.license_checker.evaluate_dependencies(result.dependencies)
    _attribute_license_review(result, client)


def _attribute_license_review(result: ScanResult, client: PyPIMetadataClient) -> None:
    """按成因归因许可证待复核项, 写入摘要显式统计与复核台账 (盘点可观测性)。

    license_review 混合三种成因: copyleft (已知许可证需人工评估)、PyPI 元数据
    不可达 (网络抖动, 重试可能消失)、许可证确实未声明/未知 (PyPI 可达但拿不到,
    或包不存在)。摘要只显式区分后两者 (许可证仍为 None 的部分), 归因依据与
    _verify_one_dependency 相同的判别式: metadata 为 None 且非 404 → 不可达。

    同时生成 `license_review_items` 台账条目 (机器可读): 每条包含依赖标识、
    许可证原值、策略与成因, 便于周期盘点与复核跟进 (JSON/--output 随 summary
    透出, 不改变既有 license_review 字符串列表的兼容语义)。

    Args:
        result: 扫描结果 (原地更新 summary)
        client: PyPI 元数据客户端 (进程内缓存, 元数据查询已预热)
    """
    unreachable = unknown = 0
    items: list[dict[str, object]] = []
    for dep in result.dependencies:
        if dep.license_policy != LicensePolicy.REVIEW:
            continue
        if not dep.license and dep.ecosystem == "pypi":
            if client.metadata(dep.name) is None and not client.package_missing(dep.name):
                cause = "unreachable"
                unreachable += 1
            else:
                cause = "unknown_license"
                unknown += 1
        elif not dep.license:
            cause = "unknown_license"
        else:
            cause = "policy_review"
        items.append(
            {
                "name": dep.name,
                "version": dep.version,
                "ecosystem": dep.ecosystem,
                "license": dep.license,
                "policy": dep.license_policy.value,
                "cause": cause,
                "message": f"REVIEW needed: {dep.name}@{dep.version} ({dep.license})",
            }
        )
    result.summary["license_review_unreachable"] = unreachable
    result.summary["license_review_unknown"] = unknown
    result.summary["license_review_items"] = items
