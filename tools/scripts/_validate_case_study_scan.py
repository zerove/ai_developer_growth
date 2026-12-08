"""validate_case_study 的 ADG 扫描辅助。"""

from __future__ import annotations

import json
from pathlib import Path


def _adg_scan(changed_files_str: str) -> int:
    """Scan code snippets in changed files using ADG."""
    import json
    import os
    import pathlib
    import re
    import subprocess
    import tempfile

    changed_files = [f for f in changed_files_str.split() if f and os.path.exists(f)]
    for file in changed_files:
        print(f"ADG scanning code snippets in: {file}")
        with open(file) as f:
            content = f.read()
        # Find all fenced code blocks with language hints
        blocks = re.findall(r"```(\w+)\n(.*?)\n```", content, re.DOTALL)
        for lang, code in blocks:
            # lang_map = {  # 用于未来扩展
            #     "py": "python",
            #     "python": "python",
            #     "js": "javascript",
            #     "javascript": "javascript",
            #     "ts": "typescript",
            #     "typescript": "typescript",
            #     "go": "go",
            #     "rust": "rust",
            #     "rs": "rust",
            # }
            with tempfile.NamedTemporaryFile(suffix=f".{lang}", mode="w", delete=False) as f:  # type: ignore[assignment]
                f.write(code)
                tmp = f.name
            r = subprocess.run(
                ["adg", "check", tmp, "--severity", "error", "--json"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if r.returncode == 1:
                result = json.loads(r.stdout)
                issues = result.get("issues", [])
                errors = [i for i in issues if i["severity"] == "error"]
                if errors:
                    print(
                        f"::warning file={file}::Found {len(errors)} error(s) in code block ({lang}): {errors[0]['message']}"
                    )
            pathlib.Path(tmp).unlink()
    return 0


def _auth_check(changed_files_str: str) -> int:
    """Check authenticity markers in changed files."""
    import os
    import re

    changed_files = [f for f in changed_files_str.split() if f and os.path.exists(f)]
    for filepath in changed_files:
        print(f"=== Checking authenticity: {filepath} ===")
        content = Path(filepath).read_text(encoding="utf-8")
        checks = [
            ("GitHub repo link", r"github\.com/[\w-]+/[\w-]+"),
            ("PR link", r"github\.com/[\w-]+/[\w-]+/pull/\d+"),
            ("Commit hash", r"[0-9a-f]{7,40}"),
            ("Efficiency data", r"效率提升|提升.*x|\d+x"),
        ]
        for name, pattern in checks:
            found = bool(re.search(pattern, content))
            status = "OK" if found else "MISSING"
            print(f"  {status} {name}")
    return 0


def _validate_single_case(case_path: Path, strict: bool, json_output: bool) -> int:
    """Validate a single case study. Returns exit code."""
    from tools.scripts._case_study_results import Severity
    from tools.scripts.validate_case_study import CaseStudyValidator, print_results

    if not case_path.exists():
        print(f"Error: Path not found: {case_path}")
        return 1

    validator = CaseStudyValidator(strict=strict)
    results = validator.validate(case_path)
    print_results(results, case_path.name)

    if json_output:
        print(
            json.dumps(
                [
                    {
                        "severity": r.severity.value,
                        "message": r.message,
                        "file": r.file,
                        "line": r.line,
                    }
                    for r in results
                ],
                ensure_ascii=False,
                indent=2,
            )
        )

    return 0 if not any(r.severity == Severity.ERROR for r in results) else 1


def _validate_all_cases(case_items: list[Path], strict: bool) -> bool:
    """Validate all case studies. Returns True if all passed.

    legacy_mode=True: "新提交要求"类问题（效率对比表、交付物清单、提交前检查）
    不因 --strict 升级为 error。存量案例早于该要求出台，批量扫描不应因缺少
    新格式而失败；提交前校验请用 --path <案例> --strict。
    """
    from tools.scripts._case_study_results import Severity
    from tools.scripts.validate_case_study import CaseStudyValidator, print_results

    all_passed = True
    for case_item in case_items:
        validator = CaseStudyValidator(strict=strict, legacy_mode=True)
        results = validator.validate(case_item)
        print_results(results, case_item.name)

        if any(r.severity == Severity.ERROR for r in results):
            all_passed = False

    return all_passed
