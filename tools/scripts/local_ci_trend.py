#!/usr/bin/env python3
"""汇总 local_ci_mirror 趋势 JSONL（最近 N 次耗时）。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    from tools.scripts import _bootstrap  # noqa: F401
except ModuleNotFoundError:
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401


def main() -> int:
    parser = argparse.ArgumentParser(description="汇总 local_ci_mirror 趋势")
    parser.add_argument("--file", default=".quality-trends/local_ci_mirror.jsonl")
    parser.add_argument("--last", type=int, default=10)
    args = parser.parse_args()

    path = Path(args.file)
    if not path.exists():
        print(f"❌ 趋势文件不存在: {path}")
        return 1
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    rows = rows[-args.last :]
    if not rows:
        print("❌ 无可用趋势记录")
        return 1

    print(f"最近 {len(rows)} 次 local_ci_mirror 记录（{path}）")
    for gate in ("test", "governance-audit", "secret-scan", "quality-gate"):
        vals = [float(r.get("durations", {}).get(gate, 0)) for r in rows if gate in r.get("durations", {})]
        if vals:
            print(f"- {gate}: avg={sum(vals) / len(vals):.1f}s max={max(vals):.1f}s last={vals[-1]:.1f}s")
    last = rows[-1]
    print(f"- 结果: 通过 {last.get('passed')}/{last.get('total')} 失败 {last.get('failed')} 跳过 {last.get('skipped')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
