# ADR-109: update_stats 文档计数改 tracked 口径（消除本地/CI 统计漂移假绿）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `tools/scripts/update_stats.py` 的 `count_docs`（核心文档计数口径）；`README.md` 统计表核心文档行同步 444 → 443

## 背景

ADR-106/107/108 三拆收尾生成统计时，本地 `update_stats --skip-quality-gate` 得核心文档 444，README 同步为 444，本地 `--check` 一致。但远端 CI（run 49025518038 的 pre-commit、run 49025517912 的 Docs Governance）同一步骤报：核心文档 444 vs 实际 443。

排查实测（同一工作树）：

- `count_docs` 原实现为 `(root / "docs").rglob("*.md")` 文件系统计数，本地得 444；
- `git ls-files -z docs` 过滤 `.md` 后缀得 443；
- 差值恰为 1：本地未跟踪文件 `docs/plans/optimization-plan-2026-12.md`（13,737 字节，波次期间出现，非本波次产物，未入库）。CI 干净检出无该文件，文件系统计数为 443。

根因：文件系统口径把本地杂文件计入，与 CI 干净检端口径不一致，本地绿、CI 红。历史先例中本地恰无杂文件时无此问题，属于长期存在的口径缺陷本次才暴露。

## 决策

1. **`count_docs` 改 tracked 口径**：经 `git ls-files -z docs` 计数 `.md` 后缀（不区分大小写）文件，与 CI 干净检出同源；用 `-z` 避中文文件名转义（`docs/analysis/四维度深度分析.md` 受跟踪、本地曾因转义误计 442）。git 不可用或无跟踪记录时回退文件系统口径（保留原 `rglob` 分支）。
2. **口径声明同步**：模块 docstring 数据源行与函数 docstring 补 tracked 口径说明（ADR-109 溯源）；`README.md` 核心文档行经 `update_stats` 重生成 444 → 443。
3. **其余计数口径不动**：`count_cases`（`docs/case-studies` rglob）、`count_adrs`（`ADR-*.md` glob）本期未见漂移，但同为文件系统口径，潜在同类风险登记在案，不在本 ADR 处置范围。

## 后果

- ✅ 本地 `--check` 与 CI 同口径，不再因本地未跟踪文件假绿或假红；
- ⚠️ 新文档在 `git add` 前不计入统计（属正确行为：未入库不计数）；提交流程须先跟踪文件再生成统计，否则统计仍漂移（正确漂移、可预测）；
- ⚠️ `count_cases`/`count_adrs` 同病登记（决策 3），后续若本地出现未跟踪案例/ADR 文件将重演本漂移。

## 相关决策

- ADR-106/107/108：本口径修复的触发波次（收尾统计生成时暴露）
- ADR-105：ai_quality_gate 拆分中首见 `max_lines_per_file` 300 口径（与本 ADR 无关，仅同波次引用）

## 验证

- 本地：`count_docs` 新口径得 443（与远端 CI 实际 443 一致）；`update_stats --skip-quality-gate` 重生成后 `README.md` 核心文档 444 → 443（单行变更）；`update_stats --check` 输出「README 统计与实际一致」，exit 0；
- 静态：`ruff check` + `ruff format --check` + `mypy`（`update_stats.py`）主会话复跑干净；
- 远端 CI：以推送后 pre-commit 与 Docs Governance 两处「Stats drift check」步骤结果为准（本提交推送后新 run）。
