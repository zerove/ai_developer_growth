"""rules_engine.auto_fix 的语言识别辅助。"""

from __future__ import annotations

from pathlib import Path


def detect_language(filepath: Path) -> str | None:
    """Detect language from file extension.

    Args:
        filepath: Path to check.

    Returns:
        Language string or None if unknown.
    """
    ext = filepath.suffix.lower()
    mapping = {
        ".py": "python",
        ".js": "javascript",
        ".jsx": "javascript",
        ".mjs": "javascript",
        ".ts": "typescript",
        ".tsx": "typescript",
        ".rs": "rust",
        ".java": "java",
        ".cs": "csharp",
        ".cpp": "cpp",
        ".cc": "cpp",
        ".cxx": "cpp",
        ".c": "c",
        ".go": "go",
    }
    return mapping.get(ext)
