# Ponytail A/B 试用

## 目标

在当前治理规则不变的前提下，用一个独立小 PR 试用 `ponytail` skill，量化它对本仓库是否真的减少过度工程、输出 token、成本、时间，并保持正确性/安全/测试质量。本文件和 `.opencode/skills/ponytail/` 是试用装配，**不替代** `.jcode/AGENTS.md`、`GOVERNANCE.md`、`_common`、`_bootstrap`、`hooks_runner`、`rules_engine`、TS-JS、`supply_runner` 等现有机制。

Ponytail 来源：`https://github.com/DietrichGebert/ponytail`（正确仓库名是 `ponytail`，不是 `ponytai`），MIT。本仓库保留 `.opencode/skills/ponytail/SKILL.md` 与 `.opencode/skills/ponytail/LICENSE`，并在 `SKILL.md` 末尾加入本仓库优先级。

## 硬约束不变

- `master` commit `type(scope): 中文描述`；分支 `master` / `feature/*` / `fix/*` / `trial/*`。
- `CI=true`；`.venv/bin/python`；ruff format + ruff check + mypy + targeted/full pytest + `update_stats --check` + `baseline recompute` + quality-gate + `CI Summary`。
- no auto-merge；no `--auto` / `--admin`；只有 `squash merge PR <N>` 显式指令。
- no `exec`；no `# noqa`；no baseline faking；no test changes to fake passes；不要删除 `patterns`/`noqa` 隐藏问题；不要无依据删除 `.jcode/baseline.json` stale entry。
- 保留 `_common` `handle_error` / `print_check` / `print_section`；不盲目拆 `_common` / `_bootstrap` / `hooks_runner` / TS-JS / `supply_runner`。
- ADR-088 增量；不与其它 PR 混入。
- Ponytail “更少代码”不能覆盖 `_bootstrap`、`python -m`、`python tools/scripts/X.py`、`_COMMAND_BUILDERS`、`_build_parser`、`_add_*`、`_scan_default_root`、`_collect_files`、`_try_apply_fix`、`check_file`、`fix_file`、`_process_file`、`main`、`guard_pattern`、`_keywords`、`_patterns`、`ts`、`HTML`、`FixEngine`、`_parse_languages`、original re-export/monkeypatch paths、`_original_performance_optimizer`、`performance_optimizer.SmartCacheManager/ParallelProcessor` 等兼容面。

## A/B 设计

1. **不要在本 PR 混入任何代码任务**；本 PR 只增加 trial skill + 本文档。
2. 试用时从同一个 `master` commit 创建两个单独临时 `feature/*` / `fix/*` branch；同 agent、同 model、同 task、同输入、同质量门禁。
   - baseline：no Ponytail；`/ponytail off` 或不加载 `.opencode/skills/ponytail/`。
   - trial：`/ponytail full`（也可分别记录 `lite` / `full` / `ultra`，不混在一个样本里）。
3. 先选 **不涉及 ADR-088 拆分** 的既有小任务，避免与 `_bootstrap`、`_common`、`hooks_runner`、`supply_runner`、TS-JS 敏感面。每个任务每个 arm 至少 **5 runs**；fresh workspace；`CI=true`。
4. baseline 和 trial 都必须跑同样 gates；不能用 Ponytail 理由跳过测试、降低 `baseline`、加 `# noqa`、改测试造绿、只看 no-shell 结果。
5. 若 Ponytail 建议删除/合并 API、改 `_COMMAND_BUILDERS`/`_build_parser`/`_add_*`/monkeypatch/re-export，应拒绝并保持兼容。

## 记录指标

每 run 记录；聚合时用 median + bootstrap，保留 per-task 表。

- source LOC（comments included, tests excluded）与 gzip 代码信息量；测试行数单独记录，不算 bloat。
- output tokens / input tokens / cost / time / turns。
- hidden checks passed；已有测试 passed；`ruff` / `mypy` / quality-gate / baseline recompute / `CI Summary`。
- “需要测试的逻辑有测试”率；测试能跑率；注入小 bug（flipped comparison / dropped if / off-by-one）被 agent 自己测试抓到率；“不需要测试的场景也写测试”率。
- completeness（不是更短 stub）；reply quality；skipped/not checked 是否诚实。

## 当前边界

Ponytail 不是安全保证、不是生产可用证明、不是替代 review；它的公开 benchmark 是 Claude Code/Opus 主结果 + no-shell，不能直接外推到本仓库、其它 model、其它 agent、真实 shell/debug/CI。Ponytail 本身建议 `shortcut:` known-limit 标注，但本仓库 no `# noqa` 与 baseline 防篡改优先；永久 shortcut 应单独 issue/ADR，不用于隐藏问题。

## 参考

- `https://github.com/DietrichGebert/ponytail`
- `https://github.com/DietrichGebert/ponytail/blob/main/skills/ponytail/SKILL.md`
- `https://github.com/DietrichGebert/ponytail/blob/main/benchmarks/results/2026-10-07-agentic.md`
