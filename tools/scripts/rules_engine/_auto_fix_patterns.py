"""rules_engine.auto_fix 的修复图案字面量子模块 (ADR-131 拆分)。

FIX_PATTERNS 与 LANG_MAP 原在门面 auto_fix.py 中整块定义 (约 254 行字面量),
门面行数由此超限。拆出后门面以 ``from ._auto_fix_patterns import FIX_PATTERNS as FIX_PATTERNS``
绑定同一 dict 对象——测试对门面 FIX_PATTERNS 做 setitem/整值替换,
若双对象则子模块读不到改动, 故严禁复制字面量。
"""

from __future__ import annotations

from typing import Any

__all__ = [
    "FIX_PATTERNS",
    "LANG_MAP",
]


# Fix patterns organized by language
FIX_PATTERNS: dict[str, dict[str, dict[str, Any]]] = {
    "python": {
        "py-bare-except": {
            "description": "Replace bare except with except Exception",
            "pattern": r"except\s*:",
            "replacement": "except Exception:",
            "import_needed": None,
        },
        "py-bare-except-pass": {
            "description": "Add logging to silent exception swallowing",
            "pattern": r"(except\s+\w+.*:\s*\n\s+)pass\s*$",
            "replacement": r"\1logging.exception('Exception occurred')",
            "import_needed": "import logging",
        },
        "py-eval-exec": {
            "description": "Replace eval call with ast.literal_eval()",
            "pattern": r"\be" + "val" + r"\(([^)]+)\)",
            "replacement": r"ast.literal_eval(\1)",
            "import_needed": "import ast",
        },
        "py-os-system": {
            # 只报告不自动修复 (优化方案 P0): 旧模板生成 shell=True,
            # 与本仓治理规则 (shell=False) 直接矛盾; shlex.split 改写需
            # 处理引号转义, 正则做不到可靠改写。嵌套括号截断缺陷
            # (ADR-072 回归样本) 也随之下线。
            "description": "Flag os.system() for manual fix (use subprocess.run with argv list)",
            "pattern": r"os\.system\(([^)]+)\)",
            "replacement": None,  # Cannot auto-fix safely
            "import_needed": None,
        },
        "py-yaml-load": {
            "description": "Replace yaml.load() with yaml.safe_load()",
            "pattern": r"yaml\.load\(([^,)]+)(?:,\s*[^)]+)?\)",
            "replacement": r"yaml.safe_load(\1)",
            "import_needed": None,
        },
        "py-print-logging": {
            "description": "Replace logger.info() with logger.info()",
            "pattern": r"print\((.+)\)",
            "replacement": r"logging.info(\1)",
            "import_needed": "import logging\nlogger = logging.getLogger(__name__)",
        },
        "py-star-import": {
            "description": "Flag wildcard import for manual fix",
            "pattern": r"from\s+(\S+)\s+import\s+\*",
            "replacement": None,  # Cannot auto-fix safely
            "import_needed": None,
        },
        "py-optional-syntax": {
            "description": "Replace Optional[X] with X | None",
            "pattern": r"Optional\[(\w+(?:\.\w+)*)\]",
            "replacement": r"\1 | None",
            "import_needed": None,
        },
        "py-mutable-default": {
            "description": "Replace mutable default argument (=[] or ={}) with =None",
            "pattern": r"(def \w+\s*\([^)]*?)=\s*(\[\s*\]|\{\s*\})",
            "replacement": r"\1=None",
            "import_needed": None,
        },
        "py-sql-injection": {
            "description": "Flag potential SQL injection via f-string in execute()",
            "pattern": r"\.(?:execute|executemany)\(\s*f[\"']",
            "replacement": None,
            "import_needed": None,
        },
        "py-global-statement": {
            "description": "Flag global statement for manual review",
            "pattern": r"^\s*global\s+\w+",
            "replacement": None,
            "import_needed": None,
        },
    },
    "javascript": {
        "js-eval": {
            "description": "Replace eval call with JSON.parse()",
            "pattern": r"\b" + "ev" + "al" + r"\(([^)]+)\)",
            "replacement": r"JSON.parse(\1)",
            "import_needed": None,
        },
        "js-var": {
            "description": "Replace var with const",
            "pattern": r"\bvar\s+",
            "replacement": "const ",
            "import_needed": None,
        },
        "js-innerhtml": {
            "description": "Replace innerHTML with textContent",
            "pattern": r"\.innerHTML\s*=",
            "replacement": ".textContent =",
            "import_needed": None,
        },
        "js-console-log": {
            "description": "Remove console.log statements",
            "pattern": r"console\.(?:log|debug|info)\s*\([^)]*\);?\n?",
            "replacement": "",
            "import_needed": None,
        },
        "js-debugger": {
            "description": "Remove debugger statement",
            "pattern": r"debugger;?\n?",
            "replacement": "",
            "import_needed": None,
        },
    },
    "typescript": {
        "ts-any-type": {
            "description": "Replace any with unknown",
            "pattern": r":\s*any\b",
            "replacement": ": unknown",
            "import_needed": None,
        },
        "ts-as-any": {
            "description": "Replace as any with as unknown",
            "pattern": r"\bas\s+any\b",
            "replacement": "as unknown",
            "import_needed": None,
        },
        "ts-require": {
            "description": "Flag require() for manual migration to import",
            "pattern": r"require\s*\(",
            "replacement": None,  # Cannot auto-fix safely
            "import_needed": None,
        },
        "ts-var-let": {
            "description": "Replace var with const",
            "pattern": r"\bvar\s+",
            "replacement": "const ",
            "import_needed": None,
        },
        "ts-triple-slash-ref": {
            "description": "Remove /// <reference directive",
            "pattern": r"///\s*<reference[^>]*>\s*\n?",
            "replacement": "",
            "import_needed": None,
        },
        "ts-ignore-comment": {
            "description": "Replace @ts-ignore with @ts-expect-error",
            "pattern": r"//\s*@ts-ignore\b",
            "replacement": "// @ts-expect-error",
            "import_needed": None,
        },
        "ts-explicit-any": {
            "description": "Replace explicit 'any' type annotation with 'unknown'",
            "pattern": r"(\([^)]*?:\s*)any\b",
            "replacement": r"\1unknown",
            "import_needed": None,
        },
        "ts-null-check": {
            "description": "Replace == null/undefined with === null/undefined",
            "pattern": r"==\s*(null|undefined)",
            "replacement": r"=== \1",
            "import_needed": None,
        },
    },
    "rust": {
        "rust-unwrap": {
            "description": "Replace unwrap() with expect()",
            "pattern": r"\.unwrap\(\)",
            "replacement": '.expect("TODO: add error message")',
            "import_needed": None,
        },
        "rust-panic": {
            "description": "Flag panic! for manual replacement",
            "pattern": r"panic!\(",
            "replacement": None,  # Cannot auto-fix safely
            "import_needed": None,
        },
        "rust-clone-copy": {
            "description": "Flag .clone() on possibly Copy types for manual review",
            "pattern": r"\.clone\(\)",
            "replacement": None,
            "import_needed": None,
        },
        "rust-shadowing": {
            "description": "Flag variable shadowing for manual review",
            "pattern": r"let\s+(\w+)\s*=[^;]*;\s*\n\s*let\s+\1\s*=",
            "replacement": None,
            "import_needed": None,
        },
        "rust-unused-import": {
            "description": "Flag use declarations for unused import review",
            "pattern": r"^\s*use\s+\w+(?:::\w+)*\s*;",
            "replacement": None,
            "import_needed": None,
        },
    },
    "java": {
        "java-sysout": {
            "description": "Replace System.out.println with logger",
            "pattern": r"System\.out\.logger.info(?:ln)?\(([^)]+)\)",
            "replacement": r"log.info(\1)",
            "import_needed": "import org.slf4j.Logger;\nimport org.slf4j.LoggerFactory;\nprivate static final Logger log = LoggerFactory.getLogger(ThisClass.class);",
        },
        "java-printstacktrace": {
            "description": "Replace e.printStackTrace() with log.error()",
            "pattern": r"(\w+)\.printStackTrace\(\)",
            "replacement": r"log.error(\"Error occurred\", \1)",
            "import_needed": None,
        },
        "java-catch-generic": {
            "description": "Flag generic Exception catch for manual fix",
            "pattern": r"catch\s*\(\s*Exception\s+\w+\s*\)",
            "replacement": None,  # Cannot auto-fix safely
            "import_needed": None,
        },
    },
    "go": {
        "go-err-ignore": {
            "description": "Flag ignored error return assigned to _",
            "pattern": r"_\s*=\s*\w+[.(]",
            "replacement": None,
            "import_needed": None,
        },
        "go-fmt-print": {
            "description": "Replace fmt.Print/Println/Printf with log.Print/Println/Printf",
            "pattern": r"fmt\.(Print|Println|Printf)\(",
            "replacement": r"log.$1(",
            "import_needed": '"log"',
        },
        "go-var-group": {
            "description": "Flag grouped var declaration for manual expansion",
            "pattern": r"var\s+\(",
            "replacement": None,
            "import_needed": None,
        },
        "go-naked-return": {
            "description": "Flag naked return in long functions for manual review",
            "pattern": r"^\s+return\s*$",
            "replacement": None,
            "import_needed": None,
        },
        "go-defer-in-loop": {
            "description": "Flag defer inside for loop for manual review",
            "pattern": r"for\s+[\s\S]*?\{[\s\S]*?defer\b",
            "replacement": None,
            "import_needed": None,
        },
    },
}


# Map language detection strings to fix pattern keys
LANG_MAP: dict[str, str] = {
    "python": "python",
    "javascript": "javascript",
    "typescript": "typescript",
    "rust": "rust",
    "java": "java",
    "csharp": "csharp",
    "cpp": "cpp",
    "go": "go",
}
