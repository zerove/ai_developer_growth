#!/usr/bin/env python3
"""转发壳: 实现已迁入 tools/scripts/agents/self_correction_loop.py (ADR-090)。

本文件保留带连字符的入口名, 使 .jcode/hooks.json 与既有命令
`python .jcode/scripts/self-correction-loop.py <子命令>` 零改动可用。
禁止在此文件添加业务逻辑; 垫片型导入见同目录 _common.py。
"""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from tools.scripts.agents.self_correction_loop import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
