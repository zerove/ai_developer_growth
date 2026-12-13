"""adg_bootstrap 目标文件写入逻辑（ADR-133 拆分：逐字迁移）。"""

from __future__ import annotations

import shutil
from pathlib import Path

from tools.scripts._adg_bootstrap_constants import PROJECT_ROOT as PROJECT_ROOT


def write_precommit(target: Path) -> bool:
    """生成精简版 pre-commit 配置（ruff/mypy 仅在 python 项目启用）。"""
    import yaml  # noqa: PLC0415

    repos: list[dict[str, object]] = [
        {
            "repo": "https://github.com/pre-commit/pre-commit-hooks",
            "rev": "v4.6.0",
            "hooks": [
                {"id": "trailing-whitespace"},
                {"id": "end-of-file-fixer"},
                {"id": "check-merge-conflict"},
                {"id": "check-yaml"},
                {"id": "check-toml"},
            ],
        },
    ]
    if (target / "pyproject.toml").exists() or (target / "requirements.txt").exists():
        repos.append(
            {
                "repo": "https://github.com/astral-sh/ruff-pre-commit",
                "rev": "v0.6.9",
                "hooks": [
                    {"id": "ruff", "args": ["--fix"]},
                    {"id": "ruff-format"},
                ],
            }
        )
    cfg = {"repos": repos}
    dst = target / ".pre-commit-config.yaml"
    dst.write_text(yaml.dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return True


def inject_agents_md(target: Path, langs: list[str]) -> None:
    """向目标项目 AGENTS.md 注入 ADG 使用说明（不覆盖已有内容）。"""
    dst = target / "AGENTS.md"
    section = (
        "\n\n## ADG 治理（自动注入）\n\n"
        "- 质量检查: `python -m tools.scripts.adg_cli check`\n"
        f"- 主语言: {', '.join(langs)}\n"
        "- Hook 流程: `python .jcode/scripts/hooks_runner.py <command>`\n"
        "- 提交信息格式: `type(scope): 中文描述`\n"
    )
    if dst.exists():
        content = dst.read_text(encoding="utf-8")
        if "ADG 治理" not in content:
            dst.write_text(content + section, encoding="utf-8")
    else:
        dst.write_text(f"# {target.name}\n" + section, encoding="utf-8")


def write_adg_exclude(target: Path) -> None:
    """确保目标项目 pyproject.toml 含 [tool.adg].exclude，排除治理设施自身。"""
    excludes = [".adg", ".jcode", "tools"]
    pyproject = target / "pyproject.toml"
    try:
        if pyproject.exists():
            content = pyproject.read_text(encoding="utf-8")
            if "[tool.adg]" in content:
                return  # 已有配置，不覆盖用户设置
            section = '\n[tool.adg]\nexclude = [".adg", ".jcode", "tools"]\n'
            pyproject.write_text(content + section, encoding="utf-8")
        else:
            lines = ["[tool.adg]", "exclude = [" + ", ".join(f'"{e}"' for e in excludes) + "]\n"]
            pyproject.write_text("\n".join(lines), encoding="utf-8")
        print("  ✅ pyproject.toml: [tool.adg].exclude 已写入")
    except OSError as e:
        print(f"  ⚠️ 无法写 pyproject.toml: {e}")


def copy_adg_cli(target: Path) -> None:
    if (PROJECT_ROOT / "tools" / "scripts" / "adg_cli").is_dir():
        shutil.copytree(
            PROJECT_ROOT / "tools" / "scripts" / "adg_cli",
            target / "tools" / "scripts" / "adg_cli",
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        print("  ✅ tools/scripts/adg_cli: 已移植（python -m tools.scripts.adg_cli check）")


def write_requirements(target: Path, minimal: bool) -> None:
    """目标项目的 Python 依赖清单（adg_cli/rules_engine 运行所需）。"""
    req = target / ".adg" / "requirements.txt"
    req.parent.mkdir(exist_ok=True)
    deps = ["pyyaml", "loguru"]
    if not minimal:
        deps += [
            "tree-sitter>=0.23",
            "tree-sitter-python>=0.23",
            "tree-sitter-typescript>=0.23",
            "tree-sitter-javascript>=0.23",
            "tree-sitter-go>=0.23",
            "tree-sitter-rust>=0.23",
            "tree-sitter-java>=0.23",
            "tree-sitter-ruby>=0.23",
            "tree-sitter-cpp>=0.23",
        ]
    req.write_text("\n".join(deps) + "\n", encoding="utf-8")
    print(f"  ✅ .adg/requirements.txt: {len(deps)} 个依赖")


def print_next_steps(langs: list[str]) -> None:
    print("\n📋 目标项目后续步骤:")
    print("   pip install -r .adg/requirements.txt")
    print("   pip install pre-commit && pre-commit install")
    print("   python -m tools.scripts.adg_cli check . --lang " + langs[0])


__all__ = [
    "copy_adg_cli",
    "inject_agents_md",
    "print_next_steps",
    "write_adg_exclude",
    "write_precommit",
    "write_requirements",
]
