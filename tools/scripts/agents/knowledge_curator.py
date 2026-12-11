"""知识策展人 agent 入口实现(ADR-090 自 .jcode/scripts 迁入)。

用法:
    python -m tools.scripts.agents.knowledge_curator scan
    python -m tools.scripts.agents.knowledge_curator audit
    python -m tools.scripts.agents.knowledge_curator validate docs/case-studies/new-case.md
    python -m tools.scripts.agents.knowledge_curator sync
    python -m tools.scripts.agents.knowledge_curator update-moc  # 尚未实现

`.jcode/scripts/knowledge-curator.py` 为转发壳, 调用方式保持不变。
"""

from __future__ import annotations

import sys
from collections.abc import Callable

from tools.scripts._common import print_check, print_section, run_command


def scan() -> int:
    """扫描所有案例格式完整性"""
    print_section("案例格式扫描")
    code, output = run_command([sys.executable, "tools/scripts/validate_case_study.py", "--all", "--strict"])
    print_check("案例扫描", code == 0, output)
    if code != 0:
        print(output)
    return code


def audit() -> int:
    """检查文档断链"""
    print_section("文档断链检查")
    code, output = run_command([sys.executable, "tools/scripts/link_auditor.py", ".", "--check-all"])
    print_check("链接检查", code == 0, output)
    if code != 0:
        print(output)
    return code


def validate(file_path: str) -> int:
    """验证单个案例文件"""
    print_section(f"案例验证: {file_path}")
    code, output = run_command([sys.executable, "tools/scripts/validate_case_study.py", "--path", file_path])
    print_check("案例验证", code == 0, output)
    if code != 0:
        print(output)
    return code


def sync() -> int:
    """同步工具矩阵"""
    print_section("工具矩阵同步")
    code, output = run_command([sys.executable, "tools/scripts/update_ai_tool_matrix.py"])
    print_check("工具矩阵", code == 0, output)
    if code != 0:
        print(output)
    return code


def update_moc() -> int:
    """更新知识图谱（尚未实现）.

    历史实现调用 `link_auditor.py --update-moc`（该参数不存在），必然失败。
    保留显式非零退出，避免调用方误以为能力可用。
    """
    print("❌ update-moc 尚未实现：MOC 更新需要独立脚本")
    return 1


def main(argv: list[str] | None = None) -> int:
    """分派 action 并返回退出码; argv 缺省取 sys.argv[1:]。"""
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("用法: knowledge-curator.py <action> [args]")
        print("Actions: scan, audit, validate <file>, sync, update-moc（尚未实现）")
        return 1

    action = args[0]

    def _validate() -> int:
        if len(args) < 2:
            print("错误: 需要指定文件路径")
            return 1
        return validate(args[1])

    action_map: dict[str, Callable[[], int]] = {
        "scan": scan,
        "audit": audit,
        "validate": _validate,
        "sync": sync,
        "update-moc": update_moc,
    }

    handler = action_map.get(action)
    if handler is None:
        print(f"❌ 未知 action: {action}")
        print(f"可用 actions: {', '.join(action_map.keys())}")
        return 1
    return handler()


if __name__ == "__main__":
    raise SystemExit(main())
