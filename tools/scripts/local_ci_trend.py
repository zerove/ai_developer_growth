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


def _load_rows(path: Path, last: int) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            rows.append(obj)
    return rows[-last:]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="汇总 local_ci_mirror 趋势")
    parser.add_argument("--file", default=".quality-trends/local_ci_mirror.jsonl")
    parser.add_argument("--last", type=int, default=10)
    parser.add_argument("--top", type=int, default=5, help="显示最慢 gate 数")
    parser.add_argument("--json", action="store_true", help="JSON 输出")
    args = parser.parse_args(argv)

    path = Path(args.file)
    if not path.exists():
        print(f"❌ 趋势文件不存在: {path}")
        return 1
    rows = _load_rows(path, args.last)
    if not rows:
        print("❌ 无可用趋势记录")
        return 1

    last = rows[-1]
    stats: dict[str, list[float]] = {}
    for row in rows:
        durations = row.get("durations", {})
        if not isinstance(durations, dict):
            continue
        for gate, value in durations.items():
            if isinstance(value, (int, float)):
                stats.setdefault(str(gate), []).append(float(value))
    ranked = sorted(
        ((g, sum(v) / len(v), max(v), v[-1]) for g, v in stats.items() if v), key=lambda x: x[1], reverse=True
    )
    top_rows = [
        {"gate": g, "avg": round(avg, 2), "max": round(mx, 2), "last": round(last_v, 2)}
        for g, avg, mx, last_v in ranked[: max(args.top, 0)]
    ]
    if args.json:
        print(
            json.dumps({"file": str(path), "count": len(rows), "latest": last, "slowest": top_rows}, ensure_ascii=False)
        )
        return 0
    print(f"最近 {len(rows)} 次 local_ci_mirror 记录（{path}）")
    print(
        f"- 最新: {last.get('ts', '?')} 通过 {last.get('passed')}/{last.get('total')} "
        f"失败 {last.get('failed')} 跳过 {last.get('skipped')}"
    )
    for item in top_rows:
        print(f"- {item['gate']}: avg={item['avg']:.1f}s max={item['max']:.1f}s last={item['last']:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
