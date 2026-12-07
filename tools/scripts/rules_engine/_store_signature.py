"""rules_engine.store 的规则签名辅助。"""

from __future__ import annotations

import hashlib
from pathlib import Path

from ._store_schema import SCHEMA_VERSION


def compute_rules_signature() -> str:
    """计算规则集签名（sha256 短摘要），用于增量缓存的失效维度。

    输入: 规则目录全部 YAML 内容 + 引擎 schema 版本。任一规则文件变化、
    增删规则文件或引擎升级，签名都会改变 → 旧缓存键不匹配自然失效。
    成本实测 ~7ms（41 个文件 / 289KB），相对单次检查可忽略。
    失败时返回空串（退化为不含规则维度的旧行为，不阻断检查）。
    """
    try:
        from tools.scripts._common import rules_dir

        root = Path(rules_dir())
        h = hashlib.sha256()
        h.update(str(SCHEMA_VERSION).encode())
        for f in sorted(root.rglob("*.yml")):
            h.update(str(f.relative_to(root)).encode())
            h.update(f.read_bytes())
        return h.hexdigest()[:16]
    except Exception:  # noqa: BLE001 - 签名失败不应阻断检查
        return ""
