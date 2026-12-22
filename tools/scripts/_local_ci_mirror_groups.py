"""local_ci_mirror 分组定义（拆分以满足文件行数门禁）。"""

from __future__ import annotations

GATE_GROUPS = {
    "core": ("lint", "format", "typecheck", "test", "quality-gate", "baseline", "governance-audit"),
    "docs": ("docs-validate", "link-audit", "case-study", "tool-matrix", "agent-validation"),
    "security": ("secret-scan", "sbom", "dep-graph", "semantic-graph", "arch-guard"),
    "ops": ("ci-heartbeat",),
}
