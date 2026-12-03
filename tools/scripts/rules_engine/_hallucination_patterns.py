"""幻觉检测纯数据模式。"""

from __future__ import annotations

_HALLUCINATED_APIS: list[dict[str, str | float]] = [
    # Common hallucinated Python API patterns
    {
        "pattern": r"os\.listdir\(.*recursive.*\)",
        "id": "hallucinated-api-os-listdir-recursive",
        "severity": "high",
        "category": "hallucinated-api",
        "message": "os.listdir() does not support 'recursive' parameter. Use os.walk() or pathlib.Path.rglob()",
        "confidence": 0.95,
    },
    {
        "pattern": r"json\.load\(.*indent.*\)",
        "id": "hallucinated-api-json-load-indent",
        "severity": "medium",
        "category": "hallucinated-api",
        "message": "json.load() does not accept 'indent' parameter (that's json.dump())",
        "confidence": 0.90,
    },
    {
        "pattern": r"requests\.(get|post|put|delete)\(.*timeout\s*=\s*True\)",
        "id": "hallucinated-api-requests-timeout",
        "severity": "medium",
        "category": "api-misuse",
        "message": "requests timeout should be a number (seconds), not True",
        "confidence": 0.85,
    },
    {
        "pattern": r"\.append\(.*\bdict\b\s*\(.*\)\s*,\s*\w+\)",
        "id": "hallucinated-api-list-append-args",
        "severity": "high",
        "category": "hallucinated-api",
        "message": "list.append() takes exactly 1 argument. Did you mean list.extend()?",
        "confidence": 0.95,
    },
    {
        "pattern": r"dict\.update\(\s*\w+\s*,\s*\w+\s*\)",
        "id": "hallucinated-api-dict-update-positional",
        "severity": "medium",
        "category": "api-misuse",
        "message": "dict.update() with positional args may be incorrect. Use keyword args or a dict literal.",
        "confidence": 0.70,
    },
    # Hallucinated methods on common types
    {
        "pattern": r"\bstr\.split\(.*maxsplit.*\)",
        "id": "hallucinated-api-str-split-maxsplit",
        "severity": "low",
        "category": "api-misuse",
        "message": "str.split() uses 'maxsplit' parameter name, verify it's correct",
        "confidence": 0.50,
    },
    {
        "pattern": r"\bthreading\.\w+\.start\(\s*\)",
        "id": "hallucinated-api-threading-start",
        "severity": "low",
        "category": "logic-error",
        "message": "Thread started without join(). Verify thread lifecycle is managed.",
        "confidence": 0.40,
    },
]

_UNSAFE_PATTERNS: list[dict[str, str | float]] = [
    {
        "pattern": r"\beval\s*\(",
        "id": "unsafe-eval",
        "severity": "high",
        "category": "unsafe-pattern",
        "message": "eval call is unsafe with untrusted input. Consider ast.literal_eval() or a safe parser.",
        "confidence": 0.90,
    },
    {
        "pattern": r"\bexec\s*\(",
        "id": "unsafe-exec",
        "severity": "high",
        "category": "unsafe-pattern",
        "message": "exec call is unsafe. Consider a safer alternative.",
        "confidence": 0.90,
    },
    {
        "pattern": r"pickle\.loads?\s*\(",
        "id": "unsafe-pickle",
        "severity": "high",
        "category": "unsafe-pattern",
        "message": "pickle deserialization can execute arbitrary code. Use json or msgpack for untrusted data.",
        "confidence": 0.85,
    },
    {
        "pattern": r"subprocess\.call\s*\(\s*f[\"']",
        "id": "unsafe-shell-interpolation",
        "severity": "high",
        "category": "unsafe-pattern",
        "message": "f-string in subprocess.call() may cause command injection. Use list args or shlex.quote().",
        "confidence": 0.90,
    },
    {
        "pattern": r"subprocess\.call\s*\(\s*[\"'].*\{",
        "id": "unsafe-shell-format",
        "severity": "high",
        "category": "unsafe-pattern",
        "message": "String formatting in subprocess may cause command injection.",
        "confidence": 0.85,
    },
    {
        "pattern": r"os\.system\s*\(",
        "id": "unsafe-os-system",
        "severity": "medium",
        "category": "unsafe-pattern",
        "message": "os.system() is unsafe. Use subprocess.run() with shell=False.",
        "confidence": 0.80,
    },
    {
        "pattern": r"[Yy][Aa][Mm][Ll]\.load\s*\(\s*\w+\s*\)(?!\s*,\s*Loader)",
        "id": "unsafe-yaml-load",
        "severity": "high",
        "category": "unsafe-pattern",
        "message": "yaml.load() without Loader is unsafe. Use yaml.safe_load() or specify Loader=yaml.SafeLoader.",
        "confidence": 0.95,
    },
    {
        "pattern": r"\.format\s*\(.*\brequest\b",
        "id": "potential-sql-injection",
        "severity": "medium",
        "category": "unsafe-pattern",
        "message": "String formatting with request data in SQL-like context may cause injection.",
        "confidence": 0.50,
    },
]

_LOGIC_HALLUCINATIONS: list[dict[str, str | float]] = [
    # Common AI logic errors
    {
        "pattern": r"if\s+\w+\s*:\s*pass\s*$",
        "id": "logic-empty-if",
        "severity": "low",
        "category": "logic-error",
        "message": "Empty if-block with pass. Likely missing implementation.",
        "confidence": 0.60,
    },
    {
        "pattern": r"return\s+None\s*#\s*(?:TODO|FIXME|HACK|XXX)",
        "id": "logic-todo-return-none",
        "severity": "medium",
        "category": "logic-error",
        "message": "Function returns None with TODO comment. Likely incomplete implementation.",
        "confidence": 0.75,
    },
    {
        "pattern": r"except\s+\w+.*:\s*pass\s*$",
        "id": "logic-silenced-error",
        "severity": "medium",
        "category": "logic-error",
        "message": "Exception silently swallowed. At minimum, log the exception.",
        "confidence": 0.80,
    },
    {
        "pattern": r"==\s*True\b",
        "id": "logic-redundant-bool-compare",
        "severity": "low",
        "category": "logic-error",
        "message": "Redundant comparison with True. Use 'if value:' instead of 'if value == True:'.",
        "confidence": 0.85,
    },
    {
        "pattern": r"==\s*False\b",
        "id": "logic-redundant-false-compare",
        "severity": "low",
        "category": "logic-error",
        "message": "Redundant comparison with False. Use 'if not value:' instead.",
        "confidence": 0.85,
    },
    {
        "pattern": r"if\s+len\(\w+\)\s*>\s*0\b",
        "id": "logic-redundant-len-check",
        "severity": "low",
        "category": "logic-error",
        "message": "Redundant length check. Use 'if my_list:' instead of 'if len(my_list) > 0:'.",
        "confidence": 0.85,
    },
    {
        "pattern": r"if\s+len\(\w+\)\s*==\s*0\b",
        "id": "logic-redundant-empty-check",
        "severity": "low",
        "category": "logic-error",
        "message": "Redundant empty check. Use 'if not my_list:' instead of 'if len(my_list) == 0:'.",
        "confidence": 0.85,
    },
]

_IGNORE_FILES = {
    "fix_heuristics.py",
    "auto_fix.py",
    "hallucination_detector.py",
    "_hallucination_patterns.py",
    "anti_pattern_checker.py",
}

_IGNORE_DIRS = {"rules.d", "anti_patterns", ".git", "__pycache__", "node_modules"}

_ALL_PATTERNS = _HALLUCINATED_APIS + _UNSAFE_PATTERNS + _LOGIC_HALLUCINATIONS
