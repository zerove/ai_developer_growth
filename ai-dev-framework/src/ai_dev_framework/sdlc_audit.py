"""
AI-SDLC 合规审计 — 检查项目是否遵循 AI-SDLC 流程

检测维度:
- 需求阶段: 是否有 PRD/需求文档
- 设计阶段: 是否有架构文档/ADR
- 实现阶段: 是否有测试、类型注解
- 审查阶段: 是否有 PR 模板、代码审查证据
- 部署阶段: 是否有 CI/CD 配置
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from ai_dev_framework._sdlc_stages import (  # noqa: F401
    _check_deploy,
    _check_design,
    _check_implementation,
    _check_requirements,
    _check_review,
    _count_test_files,
    _count_type_annotations,
    _has_content_pattern,
    _has_file,
)


@dataclass
class SDLCStage:
    """SDLC 阶段检查结果"""

    name: str
    passed: bool
    checks: list[dict[str, Any]] = field(default_factory=list)
    score: float = 0.0
    suggestions: list[str] = field(default_factory=list)


@dataclass
class SDLCAuditResult:
    """完整审计结果"""

    project: str
    timestamp: str = ""
    stages: list[SDLCStage] = field(default_factory=list)
    overall_score: float = 0.0
    passed: bool = False

    def __post_init__(self) -> None:
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()
        if self.stages:
            self.overall_score = sum(s.score for s in self.stages) / len(self.stages)
            self.passed = all(s.passed for s in self.stages)


def _stage_from(name: str, result: tuple[list[dict[str, Any]], float, list[str]]) -> SDLCStage:
    checks, score, suggestions = result
    return SDLCStage(name=name, passed=score >= 0.7, checks=checks, score=score, suggestions=suggestions)


def audit_sdlc(project_path: str | Path) -> SDLCAuditResult:
    """对项目执行 AI-SDLC 合规审计"""
    root = Path(project_path)
    stages = [
        _stage_from("需求 (Requirements)", _check_requirements(root)),
        _stage_from("设计 (Design)", _check_design(root)),
        _stage_from("实现 (Implementation)", _check_implementation(root)),
        _stage_from("审查 (Review)", _check_review(root)),
        _stage_from("部署 (Deploy)", _check_deploy(root)),
    ]
    return SDLCAuditResult(project=root.name, stages=stages)


def print_audit(result: SDLCAuditResult, verbose: bool = False) -> int:
    """打印审计结果。返回 exit code (0=通过)。"""
    print(f"\n{'=' * 60}")
    print(f"  AI-SDLC 合规审计: {result.project}")
    print(f"  {result.timestamp}")
    print(f"{'=' * 60}\n")

    for stage in result.stages:
        icon = "✅" if stage.passed else "❌"
        print(f"  {icon} {stage.name} ({stage.score:.0%})")
        if verbose:
            for check in stage.checks:
                c_icon = "✅" if check["passed"] else "❌"
                print(f"      {c_icon} {check['check']}: {check['detail']}")
            if stage.suggestions:
                for s in stage.suggestions:
                    print(f"      💡 {s}")
        print()

    print(f"  总体评分: {result.overall_score:.0%}")
    print(f"  状态: {'✅ 全部通过' if result.passed else '❌ 需改进'}")
    print()

    if not result.passed:
        print("  改进建议:")
        for stage in result.stages:
            if not stage.passed:
                for s in stage.suggestions:
                    print(f"    • [{stage.name}] {s}")
        print()

    return 0 if result.passed else 1
