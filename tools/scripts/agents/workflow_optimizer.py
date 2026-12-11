"""工作流优化师 agent 入口实现(ADR-090 自 .jcode/scripts 迁入)。

用法:
    python -m tools.scripts.agents.workflow_optimizer analyze
    python -m tools.scripts.agents.workflow_optimizer recommend
    python -m tools.scripts.agents.workflow_optimizer report

`.jcode/scripts/workflow-optimizer.py` 为转发壳, 调用方式保持不变。
"""

from __future__ import annotations

import sys
from collections.abc import Callable

from tools.scripts._common import get_project_root, print_section


def analyze() -> int:
    """分析效率数据"""
    print_section("效率数据分析")
    case_dir = get_project_root() / "docs" / "case-studies"
    if not case_dir.exists():
        print("❌ 未找到案例目录")
        return 1

    cases = list(case_dir.glob("*.md"))
    print(f"案例总数: {len(cases)}")

    efficiencies: list[dict[str, str]] = []
    for case in cases:
        content = case.read_text(encoding="utf-8")
        if "效率提升" in content:
            for line in content.split("\n"):
                if "效率提升" in line and "x" in line.lower():
                    efficiencies.append({"file": case.name, "line": line.strip()})

    print(f"有效率数据的案例: {len(efficiencies)}")
    for e in efficiencies[:5]:
        print(f"  - {e['file']}: {e['line'][:60]}...")
    if len(efficiencies) > 5:
        print(f"  ... 还有 {len(efficiencies) - 5} 个")
    return 0


def recommend() -> int:
    """推荐工具组合"""
    print_section("工具组合推荐")
    tool_matrix = get_project_root() / "docs" / "tools" / "ai-tool-matrix.md"
    if not tool_matrix.exists():
        print("❌ 未找到工具矩阵文档")
        return 1

    content = tool_matrix.read_text(encoding="utf-8")
    print("当前工具矩阵:")
    for line in content.split("\n"):
        if line.startswith("|") and "模型" not in line and "---" not in line:
            print(f"  {line[:70]}...")
    return 0


def report() -> int:
    """生成效率报告"""
    print_section("效率报告")
    root = get_project_root()

    stats = {
        "cases": (
            len(list((root / "docs" / "case-studies").glob("*.md"))) if (root / "docs" / "case-studies").exists() else 0
        ),
        "docs": (len(list((root / "docs").rglob("*.md"))) if (root / "docs").exists() else 0),
        "examples": (
            len([d for d in (root / "examples").iterdir() if d.is_dir()]) if (root / "examples").exists() else 0
        ),
    }

    print("=" * 50)
    print("AI Developer Growth - 效率报告")
    print("=" * 50)
    print(f"案例数量: {stats['cases']}")
    print(f"文档数量: {stats['docs']}")
    print(f"代码示例: {stats['examples']}")
    print("=" * 50)
    return 0


def main(argv: list[str] | None = None) -> int:
    """分派 action 并返回退出码; argv 缺省取 sys.argv[1:]。"""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("用法: workflow-optimizer.py <action>")
        print("Actions: analyze, recommend, report")
        return 1

    action = args[0]

    action_map: dict[str, Callable[[], int]] = {
        "analyze": analyze,
        "recommend": recommend,
        "report": report,
    }

    handler = action_map.get(action)
    if handler is None:
        print(f"❌ 未知 action: {action}")
        print(f"可用 actions: {', '.join(action_map.keys())}")
        return 1
    return handler()


if __name__ == "__main__":
    raise SystemExit(main())
