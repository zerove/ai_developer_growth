#!/usr/bin/env python3
"""转发壳: 实现已迁入 tools/scripts/agents/governance_docs_validator.py (ADR-090)。

本文件保留带连字符的入口名, 使 .jcode/hooks.json 与既有命令
`python .jcode/scripts/governance-docs-validator.py <action>` 零改动可用。
禁止在此文件添加业务逻辑; 垫片型导入见同目录 _common.py。
"""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from tools.scripts.agents.governance_docs_validator import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
