"""ADR-088 拆分候选扫描：只读报告，不自动修改代码。"""

from __future__ import annotations

import argparse
import ast
import json
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

BASELINE_KEY = "structure:文件超过 N 行 (实际 N 行)"
TS_JS_SUFFIXES = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"}
GENERATED_DIRS = {"generated", "dist", "build", "node_modules"}
GENERATED_MARKERS = ("@generated", "do not edit", "this file is generated")
MODULE_SENTINELS = {"__file__", "__name__"}


@dataclass
class Candidate:
    """单个超限文件的人工审查候选信息。"""

    path: str
    lines: int
    category: str
    reasons: list[str] = field(default_factory=list)
    self_contained_helpers: list[str] = field(default_factory=list)


def _is_generated(path: Path, content: str) -> bool:
    lowered_name = path.name.lower()
    lowered_head = content[:4096].lower()
    if any(part.lower() in GENERATED_DIRS for part in path.parts):
        return True
    if lowered_name.startswith("generated") or ".gen." in lowered_name:
        return True
    return any(marker in lowered_head for marker in GENERATED_MARKERS)


def _is_pure_data(tree: ast.Module) -> bool:
    statements = [
        node for node in tree.body if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant))
    ]
    if not statements:
        return False
    return all(isinstance(node, (ast.Import, ast.ImportFrom, ast.Assign, ast.AnnAssign)) for node in statements)


def _self_contained_helpers(tree: ast.Module) -> list[str]:
    helpers: list[str] = []
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if any(isinstance(child, (ast.Global, ast.Nonlocal)) for child in ast.walk(node)):
            continue
        if any(isinstance(child, ast.Name) and child.id in MODULE_SENTINELS for child in ast.walk(node)):
            continue
        helpers.append(node.name)
    return helpers


def _python_candidate(path: Path, lines: int, content: str, generated: bool) -> Candidate:
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return Candidate(str(path), lines, "core_logic", ["AST 解析失败，需人工处理"], [])

    if generated:
        return Candidate(str(path), lines, "generated", ["生成代码/产物路径；应修改生成器或重新生成，不手拆产物"], [])

    if _is_pure_data(tree):
        return Candidate(
            str(path), lines, "pure_data", ["仅顶层导入/赋值；可考虑拆数据并 re-export，仍需检查导入顺序"], []
        )

    helpers = _self_contained_helpers(tree)
    if helpers:
        return Candidate(
            str(path),
            lines,
            "self_contained_helper",
            ["存在无 global/nonlocal 的顶层函数候选；仍需检查全局依赖、re-export 与 monkeypatch 路径"],
            helpers,
        )

    return Candidate(str(path), lines, "core_logic", ["需人工检查模块状态、作用域、re-export 与 monkeypatch 路径"], [])


def _baseline_files(root: Path) -> list[str]:
    baseline_path = root / ".jcode" / "baseline.json"
    data: object = json.loads(baseline_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{baseline_path} 顶层必须是 JSON object")

    files = data.get("files")
    if not isinstance(files, dict):
        raise ValueError(f"{baseline_path} 缺少 files object")

    selected: list[str] = []
    for raw_path, raw_issues in files.items():
        if not isinstance(raw_path, str) or not isinstance(raw_issues, dict):
            continue
        if BASELINE_KEY in raw_issues:
            selected.append(raw_path)
    return sorted(selected)


def scan(root: Path) -> list[Candidate]:
    """扫描 ADR-088 单文件超限 baseline，返回拆分候选。"""

    candidates: list[Candidate] = []
    for relative in _baseline_files(root):
        path = root / relative
        content = path.read_text(encoding="utf-8")
        lines = len(content.splitlines())
        generated = _is_generated(path, content)

        if path.suffix in TS_JS_SUFFIXES:
            candidates.append(
                Candidate(
                    relative,
                    lines,
                    "generated" if generated else "ts_js",
                    ["生成产物不应手拆" if generated else "TS/JS 模块需用 export/import 小批拆分并跑对应测试"],
                    [],
                )
            )
            continue

        candidate = _python_candidate(Path(relative), lines, content, generated)
        candidates.append(candidate)

    return candidates


def render_text(candidates: list[Candidate]) -> str:
    """渲染可读报告；不输出可直接应用的 patch。"""

    counts = Counter(candidate.category for candidate in candidates)
    lines = [f"ADR-088 split candidates: {len(candidates)}"]
    lines.extend(f"- {name}: {counts[name]}" for name in sorted(counts))
    lines.append("")
    for candidate in candidates:
        helpers = ",".join(candidate.self_contained_helpers) if candidate.self_contained_helpers else "-"
        lines.append(f"{candidate.path}\t{candidate.lines}\t{candidate.category}\t{helpers}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="只读扫描 ADR-088 拆分候选，不自动修改/提交/合并")
    parser.add_argument("root", nargs="?", default=".", help="仓库根目录")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    candidates = scan(root)
    if args.json:
        print(json.dumps([asdict(candidate) for candidate in candidates], ensure_ascii=False, indent=2))
    else:
        print(render_text(candidates))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
