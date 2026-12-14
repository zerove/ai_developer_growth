"""AI-SDLC 审计阶段子函数组（自 sdlc_audit 拆分，各阶段返回检查项/分数/建议）。"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any


def _has_file(pattern: str, root: Path) -> bool:
    """检查目录中是否存在匹配 pattern 的文件"""
    return len([p for p in root.rglob(pattern) if p.is_file()]) > 0


def _has_content_pattern(pattern: str, root: Path, glob_pat: str = "*.md") -> bool:
    """检查目录中的文件是否包含匹配 pattern 的内容"""
    for p in root.rglob(glob_pat):
        if p.is_file():
            try:
                content = p.read_text("utf-8")
                if re.search(pattern, content, re.IGNORECASE):
                    return True
            except (OSError, UnicodeDecodeError):
                continue
    return False


def _count_type_annotations(root: Path) -> tuple[int, int]:
    """统计类型注解覆盖率"""
    typed = 0
    total = 0
    for p in root.rglob("*.py"):
        if p.is_file() and not any(part.startswith(".") for part in p.parts):
            try:
                content = p.read_text("utf-8")
                # 简单统计：带 -> 返回类型的函数
                typed += len(re.findall(r"def \w+\([^)]*\)\s*->", content))
                total += len(re.findall(r"def \w+\(", content))
            except (OSError, UnicodeDecodeError):
                continue
    return typed, total


def _count_test_files(root: Path) -> int:
    """统计测试文件数量"""
    count = 0
    for p in root.rglob("*"):
        if p.is_file():
            name = p.name
            if name.startswith("test_") or name.endswith("_test.py") or name.endswith(".spec.ts"):
                count += 1
    return count


def _add_found(checks: list[dict[str, Any]], name: str, passed: bool, weight: float) -> float:
    """追加 found/not found 类型检查项，返回其分数贡献。"""
    checks.append({"check": name, "passed": passed, "detail": "found" if passed else "not found"})
    return weight if passed else 0.0


def _check_requirements(root: Path) -> tuple[list[dict[str, Any]], float, list[str]]:
    """需求阶段检查，返回 (checks, score, suggestions)。"""
    req_checks: list[dict[str, Any]] = []
    req_score = 0.0
    has_prd = _has_file("*PRD*", root) or _has_file("*prd*", root)
    req_score += _add_found(req_checks, "PRD 文档", has_prd, 0.4)
    has_requirements = _has_content_pattern("requirement|user story|功能需求", root, "*.md")
    req_checks.append(
        {
            "check": "需求描述",
            "passed": has_requirements,
            "detail": "found" if has_requirements else "not found",
        }
    )
    if has_requirements:
        req_score += 0.3
    has_readme = (root / "README.md").exists()
    req_score += _add_found(req_checks, "README", has_readme, 0.3)
    req_suggestions = []
    if not has_prd:
        req_suggestions.append("创建 PRD 文档（docs/prd.md）描述项目目标和功能需求")
    if not has_requirements:
        req_suggestions.append("在文档中明确记录用户故事或功能需求")
    return req_checks, req_score, req_suggestions


def _check_design(root: Path) -> tuple[list[dict[str, Any]], float, list[str]]:
    """设计阶段检查，返回 (checks, score, suggestions)。"""
    des_checks: list[dict[str, Any]] = []
    des_score = 0.0
    has_adr = _has_file("ADR*", root) or _has_file("adr*", root) or (root / "docs/adr").is_dir()
    des_score += _add_found(des_checks, "架构决策记录 (ADR)", has_adr, 0.35)
    has_arch_doc = _has_content_pattern("architecture|架构|design|设计", root, "*.md")
    des_checks.append(
        {
            "check": "架构/设计文档",
            "passed": has_arch_doc,
            "detail": "found" if has_arch_doc else "not found",
        }
    )
    if has_arch_doc:
        des_score += 0.35
    has_datamodel = _has_content_pattern("data model|数据模型|entity|实体|schema", root, "*.md")
    des_checks.append(
        {
            "check": "数据模型文档",
            "passed": has_datamodel,
            "detail": "found" if has_datamodel else "not found",
        }
    )
    if has_datamodel:
        des_score += 0.3
    des_suggestions = []
    if not has_adr:
        des_suggestions.append("创建 docs/adr/ 目录，记录架构决策")
    if not has_arch_doc:
        des_suggestions.append("编写架构概览文档（docs/architecture.md）")
    return des_checks, des_score, des_suggestions


def _check_implementation(root: Path) -> tuple[list[dict[str, Any]], float, list[str]]:
    """实现阶段检查，返回 (checks, score, suggestions)。"""
    imp_checks: list[dict[str, Any]] = []
    imp_score = 0.0
    typed, total = _count_type_annotations(root)
    type_ratio = typed / total if total > 0 else 0
    imp_checks.append(
        {
            "check": "类型注解覆盖率",
            "passed": type_ratio >= 0.6,
            "detail": f"{type_ratio:.0%} ({typed}/{total})",
        }
    )
    imp_score += min(0.35 * type_ratio * 1.67, 0.35)
    test_count = _count_test_files(root)
    has_tests = test_count > 0
    imp_checks.append(
        {
            "check": "测试文件",
            "passed": has_tests,
            "detail": f"{test_count} files found" if has_tests else "none found",
        }
    )
    if has_tests:
        imp_score += 0.35
    has_lint_config = (
        (root / "pyproject.toml").exists() or (root / ".ruff.toml").exists() or (root / ".eslintrc").exists()
    )
    imp_score += _add_found(imp_checks, "Linter 配置", has_lint_config, 0.15)
    has_gitignore = (root / ".gitignore").exists()
    imp_score += _add_found(imp_checks, ".gitignore", has_gitignore, 0.15)
    imp_suggestions = []
    if type_ratio < 0.6:
        imp_suggestions.append(f"增加类型注解: 当前覆盖率 {type_ratio:.0%}，建议达到 60%+")
    if not has_tests:
        imp_suggestions.append("添加测试文件（tests/ 目录）")
    if not has_lint_config:
        imp_suggestions.append("添加 linter 配置文件（pyproject.toml / .ruff.toml）")
    return imp_checks, imp_score, imp_suggestions


def _check_review(root: Path) -> tuple[list[dict[str, Any]], float, list[str]]:
    """审查阶段检查，返回 (checks, score, suggestions)。"""
    rev_checks: list[dict[str, Any]] = []
    rev_score = 0.0
    has_pr_template = _has_file("PULL_REQUEST_TEMPLATE*", root / ".github") or _has_file(
        "pull_request_template*", root / ".github"
    )
    rev_score += _add_found(rev_checks, "PR 模板", has_pr_template, 0.35)
    has_codeowners = (root / ".github" / "CODEOWNERS").exists()
    rev_score += _add_found(rev_checks, "CODEOWNERS", has_codeowners, 0.25)
    has_review_guide = _has_content_pattern("review|code review|代码审查|PR review", root, "*.md")
    rev_score += _add_found(rev_checks, "代码审查指南", has_review_guide, 0.2)
    has_contributing = (root / "CONTRIBUTING.md").exists()
    rev_score += _add_found(rev_checks, "CONTRIBUTING.md", has_contributing, 0.2)
    rev_suggestions = []
    if not has_pr_template:
        rev_suggestions.append("创建 .github/PULL_REQUEST_TEMPLATE.md")
    if not has_codeowners:
        rev_suggestions.append("创建 .github/CODEOWNERS 指定代码审查者")
    if not has_contributing:
        rev_suggestions.append("创建 CONTRIBUTING.md 指导贡献流程")
    return rev_checks, rev_score, rev_suggestions


def _check_deploy(root: Path) -> tuple[list[dict[str, Any]], float, list[str]]:
    """部署阶段检查，返回 (checks, score, suggestions)。"""
    dep_checks: list[dict[str, Any]] = []
    dep_score = 0.0
    has_ci = _has_file(".github/workflows/*.yml", root)
    dep_score += _add_found(dep_checks, "CI 配置", has_ci, 0.4)
    has_dockerfile = (root / "Dockerfile").exists() or _has_file("Dockerfile*", root)
    dep_checks.append(
        {
            "check": "容器化",
            "passed": has_dockerfile,
            "detail": "found" if has_dockerfile else "not found",
        }
    )
    if has_dockerfile:
        dep_score += 0.3
    has_deploy_doc = _has_content_pattern("deploy|deployment|部署|release|发布", root, "*.md")
    dep_checks.append(
        {
            "check": "部署文档",
            "passed": has_deploy_doc,
            "detail": "found" if has_deploy_doc else "not found",
        }
    )
    if has_deploy_doc:
        dep_score += 0.3
    dep_suggestions = []
    if not has_ci:
        dep_suggestions.append("配置 CI（GitHub Actions）")
    if not has_dockerfile:
        dep_suggestions.append("添加 Dockerfile 支持容器化部署")
    if not has_deploy_doc:
        dep_suggestions.append("编写部署文档（docs/deploy.md）")
    return dep_checks, dep_score, dep_suggestions


for _fn in (
    _has_file,
    _has_content_pattern,
    _count_type_annotations,
    _count_test_files,
    _check_requirements,
    _check_design,
    _check_implementation,
    _check_review,
    _check_deploy,
    _add_found,
):
    _fn.__module__ = "ai_dev_framework.sdlc_audit"
del _fn
