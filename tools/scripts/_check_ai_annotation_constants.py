"""AI 标注检查常量。"""

from __future__ import annotations

import re

AI_GENERATED_PATTERN = re.compile(r"#\s*ai-generated:\s*(\S+)\s+(\S+)\s+(.+)")
AI_ASSISTED_PATTERN = re.compile(r"#\s*ai-assisted:\s*(\S+)\s+(\S+)\s+(.+)")
AI_REVIEWED_PATTERN = re.compile(r"#\s*ai-reviewed:\s*(\S+)\s+(\S+)")
AI_GEN_PATTERN = re.compile(r"#\s*\[AI-GEN\]")

# 需要检查的文件类型
TARGET_EXTENSIONS = {".py", ".js", ".ts", ".jsx", ".tsx", ".rs", ".go", ".java", ".kt"}

# AI 生成注释标识 (detect_ai_generated_functions 使用)
_AI_GENERATED_INDICATORS: tuple[re.Pattern[str], ...] = (
    re.compile(r"# AI-generated", re.IGNORECASE),
    re.compile(r"# Generated with", re.IGNORECASE),
    re.compile(r"# AI assistant", re.IGNORECASE),
    re.compile(r"# This code is AI", re.IGNORECASE),
    re.compile(r"# This function was generated", re.IGNORECASE),
)
_FUNCTION_DEF_RE = re.compile(r"\s*def\s+(\w+)\s*\(")
_FORWARD_WINDOW = 10  # 注释后多少行内查找函数定义

# 严格模式下需要检查的核心目录 + 头部行数 + 非空阈值
_STRICT_SCAN_HEADER_LINES = 30
_STRICT_MIN_CONTENT_LEN = 100
_STRICT_CORE_PREFIX = "tools/scripts"

# 默认扫描根目录
_DEFAULT_SCAN_ROOT = "tools/scripts"

# [AI-GEN]
