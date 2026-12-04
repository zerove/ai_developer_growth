"""Discovery helpers for jcode_cli."""

from __future__ import annotations

import argparse
from pathlib import Path

from tools.scripts._common import get_project_root as _real_get_project_root


def get_project_root() -> Path:
    """兼容 tests monkeypatch tools.scripts.jcode_cli.get_project_root。"""
    from tools.scripts import jcode_cli as _jcode_cli

    fn = getattr(_jcode_cli, "get_project_root", _real_get_project_root)
    if fn is not get_project_root:
        return fn()
    return _real_get_project_root()


def _list_cli_subcommands() -> list[tuple[str, str]]:
    """Return static (name, description) tuples for jcode CLI subcommands."""
    return [
        ("ai-native-workflow", "Run full 4-step AI-Native pipeline"),
        ("ai-quality-gate", "AI code quality checks"),
        ("ai-pr-review", "Review current git changes"),
        ("case-quality", "Analyze case study quality"),
        ("validate-case", "Validate case study structure"),
        ("create-case", "Create new case study from template"),
        ("init", "Initialize a new JCode project (.jcode/project.yaml generation)"),
        ("dor-check", "Check Definition of Readiness"),
        ("semantic-graph", "Build/query semantic code graph"),
        ("arch-visualizer", "Generate architecture visualization"),
        ("metrics-telemetry", "Collect metrics telemetry"),
        ("audit-attestation", "Generate audit attestation report"),
        ("list-tools", "Show this listing (this command)"),
        ("explain <name>", "Show detailed help for a command"),
    ]


def _list_standalone_scripts(root: Path) -> list[tuple[str, str]]:
    """Scan tools/scripts/ and extract first-line docstring per script."""
    out: list[tuple[str, str]] = []
    for f in sorted((root / "tools" / "scripts").glob("*.py")):
        if f.name.startswith("_") or f.name == "__init__.py":
            continue
        doc = _extract_first_docstring(f)
        out.append((f"python -m tools.scripts.{f.stem}", doc or "(no docstring)"))
    return out


def _extract_first_docstring(filepath: Path) -> str:
    """Extract first docstring from a Python file (up to 5 lines)."""
    try:
        with filepath.open(encoding="utf-8") as fh:
            for i, line in enumerate(fh, 1):
                s = line.strip()
                if s.startswith('"""') or s.startswith("'''"):
                    return s.strip("\"'").strip()
                if i > 5:
                    break
    except OSError:
        pass
    return ""


def _list_skills(root: Path) -> list[tuple[str, str]]:
    """Read .jcode/skills/*.md and return (command-name, title)."""
    out: list[tuple[str, str]] = []
    skills_dir = root / ".jcode" / "skills"
    if not skills_dir.exists():
        return out
    for f in sorted(skills_dir.glob("*.md")):
        title = f.stem
        try:
            first = f.read_text(encoding="utf-8").splitlines()[0]
            if first.startswith("#"):
                title = first.lstrip("#").strip()
        except OSError:
            pass
        out.append((f"/{f.stem}", title[:60]))
    return out


def cmd_list_tools(args: argparse.Namespace) -> int:
    """Enumerate all CLI subcommands, scripts, and skills for discoverability."""
    root = get_project_root()
    cat = getattr(args, "category", "all")

    print("═" * 60)
    print(" JCode Discover — Available Tools & Commands")
    print("═" * 60)

    if cat in ("cli", "all"):
        print("\n📦 jcode CLI Subcommands (via `jcode <name>`):")
        for name, desc in _list_cli_subcommands():
            print(f"  jcode {name:<22} — {desc}")

    if cat in ("scripts", "all"):
        print("\n🛠  Standalone tools (in tools/scripts/):")
        for cmd, desc in _list_standalone_scripts(root):
            print(f"  {cmd:<42} — {desc}")

    if cat in ("skills", "all"):
        skills = _list_skills(root)
        if skills:
            print("\n🧠 Skills (via .jcode/skills/*.md, agent-invoked):")
            for name, desc in skills:
                print(f"  {name:<28} — {desc}")

    print("\n💡 Tips:")
    print("  • `make help`            — list all `make` targets")
    print("  • `make quick`           — fast feedback loop (lint + changed tests only)")
    print("  • `jcode explain <name>` — detailed help for any command")
    return 0


def cmd_explain(args: argparse.Namespace) -> int:
    """Show detailed explanation and example for a command."""
    name = args.command

    cli_map = {
        "ai-native-workflow": "Run the master JCode AI-Native pipeline (DoR + Semantic + Adversarial + Telemetry).",
        "ai-quality-gate": "AI-style code quality check (hallucination, anti-pattern, security).",
        "ai-pr-review": "AI review of staged/working-tree changes before commit.",
        "case-quality": "Analyze case studies for completeness, efficiency data, and insights.",
        "validate-case": "Validate case study structure against the schema.",
        "create-case": "Create a new case study from the standard template.",
        "init": "Initialize a new JCode project (generate .jcode/project.yaml).",
        "dor-check": "Run the 7-point Definition-of-Ready rubric on an intent.",
        "semantic-graph": "Build the semantic code graph (modules/classes/functions/imports).",
        "arch-visualizer": "Generate a visual architecture diagram from the semantic graph.",
        "metrics-telemetry": "Collect dev workflow metrics (commits, tests, coverage trends).",
        "audit-attestation": "Generate cryptographic audit attestation from the on-disk ledger.",
        "list-tools": "This command — show all discoverable tools.",
    }

    if name in cli_map:
        print(f"📖 jcode {name}\n")
        print(f"  {cli_map[name]}")
        print(f"\n  Usage:  jcode {name} [options]")
        print(f"  Help:   jcode {name} --help")
        return 0

    # 不在 cli_map, 检查 make target
    makefile = get_project_root() / "Makefile"
    if makefile.exists():
        for line in makefile.read_text(encoding="utf-8").splitlines():
            if line.startswith(f"{name}:") and "##" in line:
                _, desc = line.split("##", 1)
                print(f"📖 make {name}\n\n  {desc.strip()}")
                return 0

    print(f"❓ Unknown command: {name}\n  Run `jcode list-tools` to see all available commands.")
    return 1
