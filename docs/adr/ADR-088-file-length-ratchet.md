# ADR-088: 单文件 300 行限制以棘轮方式接入 quality-gate

**状态**: 接受
**日期**: 2026-12-01
**影响范围**: `tools/scripts/ai_quality_gate.py`、`.jcode/baseline.json`、`tests/test_quality_gate_file_length.py`、`GOVERNANCE.md`、`docs/adr/ADR.md`、`README.md`

## 背景

ADR-087 将 `GOVERNANCE.md` 的“单文件 ≤300 行”下调为建议，理由是当时没有硬性检查，且存量超限文件较多。P2#9 step1 已在 `tools/scripts/rules_engine/complexity_checker.py` 增加 `max_lines_per_file=300` 能力，但该能力只在 `rules_engine.check_directory` / `adg check --path` 路径生效，**pre-commit 的 `quality-gate` 并不走这条路径**，因此规则仍未真正拦截新增文件。

实测当前仓库有 82 个可检查代码文件超过 300 行（最大 `tools/scripts/hooks/supply_runner.py` 1443 行）。一次性拆分全部文件风险高、难以 review；但继续不检查会让新文件持续放大债务。

## 决策

1. **在 `quality-gate` 的 structure 检查中加入文件行数**：`ai_quality_gate.check_structure_patterns` 使用 `MAX_FILE_LINES = 300`，超过即产生 `structure` issue（`文件超过 300 行 (实际 N 行)`）。pre-commit 的 `quality-gate` 已启用 `--check-structure`，因此 `tools/scripts` 下的新文件会被直接拦截。
2. **存量走 baseline 棘轮，不做一次性大拆分**：82 个存量超限文件按现有 `.jcode/baseline.json` 机制登记为豁免；新文件/新增长仍会失败。CI 的 `doctor-gate / Baseline Anti-Tamper Check` 执行 `baseline recompute`，覆盖 `tools/scripts` 之外的路径，防止通过绕过 pre-commit 路径新增超限文件。
3. **拆分是增量动作**：每拆完一个文件（≤300 行），删除其 baseline 条目；`baseline recompute` 会因“基线 > 实际”失败，提醒清理失效条目，保持棘轮只紧不松。
4. **阈值单一来源**：`rules_engine` 的 `max_lines_per_file` 仍可配置（默认 300）；`quality-gate` 的 `MAX_FILE_LINES` 与其默认值一致。两者服务于不同入口：前者供规则引擎/`adg`，后者供 pre-commit 质量门禁。

### 最佳实践：避免为拆分而拆分

- 只抽具有独立职责、可独立测试、可保留原名 re-export 的自包含 helper；不为满足行数增加空壳、重复封装、`exec`/`noqa` 格式化规避或 baseline 伪造。
- 按“纯数据/常量 → 自包含 helper → core logic → TS-JS”顺序；优先 output/scanner/IO 与 core orchestrator 真实分离。
- 小 output helper 单独抽出后仍超 300 行时，不把 partial PR 当完成；补齐一个有职责边界的主拆分（如 `_smart_scan_ruff_issues`），并验证 `cmd_fix._smart_scan_ruff_issues` 等原 patch 路径。
- 每个 PR 一个小安全增量；删除已失效 `.jcode/baseline.json`；`baseline recompute` + `update_stats --check` + `quality-gate` + full pytest；独立 commit/PR；`CI Summary`；不 `--auto` / `--admin`；等显式 `squash merge PR <N>`。

## 后果

- ✅ `quality-gate` 对 `tools/scripts` 通过：220 passed / 0 failed，baseline 豁免 81 个存量问题（70 个文件行数 + 11 个既有结构/类型问题）。
- ✅ 新增 `tests/test_quality_gate_file_length.py`：301 行必须报错，300 行（含末尾换行）必须放行。
- ✅ `baseline recompute` 与现状一致（88 文件 / 105 个问题）。
- ⚠️ baseline 从 14 文件增长到 88 文件；这是冻结存量债务的显式代价，后续拆分应逐步减少。
- ⚠️ 本 ADR 取代 ADR-087 第 6 条中“单文件行数不做硬性检查”的表述；单函数 ≤50 行与圈复杂度 ≤10 的强制要求不变。
