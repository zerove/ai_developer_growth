"""validate_case_study 的 ADG 扫描辅助。"""

from __future__ import annotations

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
