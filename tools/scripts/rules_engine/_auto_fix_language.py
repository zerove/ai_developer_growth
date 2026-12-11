"""rules_engine.auto_fix 的语言识别辅助。"""

from __future__ import annotations

from tools.scripts._common import detect_language as detect_language


# ADR-092: 文件级语言探测唯一实现为 _common.detect_language（52 类映射），
# 此处保留同名转发供 auto_fix 既有导入面零改动。原 14 条子集已退役，
# .c 现统一记为 cpp（与 _common 及语言注册表一致）。
