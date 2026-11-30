# ADR-087: 治理加固、统计单一来源与多 Agent 队列原子持久化

**状态**: 接受
**日期**: 2026-11-30
**影响范围**: `.jcode/hooks.json`、`.jcode/registry.json`、`.jcode/scripts/hooks_runner.py`、`.jcode/scripts/multi-agent-orch.py`、`tests/`、`docs/`、`agents/`、`CONTEXT.md`、`README.md`、`CLAUDE.md`、`GOVERNANCE.md`、`.adg/config.yml`、`.gitignore`

## 背景

一次"按优先级全部实施并验证"的治理加固会话中，实测发现若干会破坏既有不变量的问题，需固化为决策：

1. `.jcode/hooks.json` 被极度精简后，`tests/test_check_hooks_json_integrity.py::test_real_config_has_subcommand_hook_and_passes` 红（缺 `on_pr` self-correction），且丢失 `hooks-json-integrity-check` / `rules-yml-integrity-check` / `adr-index-check` / `multi-agent-design`。**门禁不可 fail-open**（ADR-057/061…）不允许以"简化"换取削弱治理。
2. 多 Agent 编排 `multi-agent-orch.py` 把运行时任务 `tasks` **写进 skill 注册表 `.jcode/registry.json`**（HEAD 无此键），污染其 `version/skills/workflows` schema；并 `except Exception: pass` + 非原子 `write_text`（丢结果、无跨进程互斥，违反 ADR-073/074/075/076/078）；且覆盖了原 `waterfall/fanout -> demo.run_waterfall / demo.run_fan_out` 编排。
3. 你的 scratch `test_orch_api_mock.py` 放在 `.jcode/scripts/`：默认 `pytest testpaths=tests + ai-dev-framework/tests` **不收集**，且 coverage `source` 含 `.jcode/scripts` 会 0% 拖低，且无 `assert`。
4. 文档/配置漂移：`INDEX.md`（实为 `docs/MOC.md` + `docs/adr/ADR.md`）、`case-studies/`（实为 `docs/case-studies/`）、`validate_case_study --scan/--file/--pr`（实 CLI `--all/--path/...`）、`link_auditor --check/--update-moc`（不存在）、`mypy .`（实 `mypy tools .jcode ai-dev-framework/src`）、`update-moc`（恒"尚未实现"）、`main` vs 实际 `master`、提交格式、数字（415/417/418、81/83、6006/6009、17→44）；`GOVERNANCE` "单文件≤300"未被强制。
5. `.adg/config.yml` skip_patterns 指向不存在 `examples/ai-growth-vscode`/`ai-growth-slack`；`.jcode/registry.json` `update-moc` `.command` 等。

## 决策

1. **hooks.json 不削弱治理**：保留用户精简，仅恢复 `on_pr.self-correction` + `on_pr.multi-agent-design` + `on_commit.hooks-json-integrity-check` + `rules-yml-integrity-check` + `adr-index-check`；schema 不变（`hooks` dict，每事件 list）；`check_hooks_json_integrity.sh` + `test_check_hooks_json_integrity` + `test_jcode_skill_entries` 必须绿；**不改测试以放行**；`context-sync` 不静默改写治理文档（ADR-061）。
2. **`hooks_runner` 健壮性**：`load_hooks_config` list→dict backward-compat 保留；`run_event_hooks` 对 `hooks.get(event)` **None→`or []`** + `isinstance(list)` fail-closed；移除未用变量；无 trailing ws；fail-closed 不 fail-open。
3. **多 Agent 队列独立 + 原子 + 并发安全**：`.jcode/scripts/multi-agent-orch.py` 写**独立 `.jcode/queue.json`**（gitignored），**不碰 `.jcode/registry.json`**；**`fcntl.flock` 跨进程排他 + `tmp`+`os.replace` 原子写 + 不吞异常**（ADR-073/074/075/076/078）；**恢复 `waterfall/fanout` + `_load_orch` + `demo.run_waterfall`/`demo.run_fan_out`**；时间 `datetime.now(timezone.utc)`；mypy strict。移除 registry 注入 `tasks` + `update-moc`（尚未实现）。
4. **测试位置 + 真实断言**：scratch test 移 `tests/`；`.jcode/scripts`（coverage source）下不放 `test_*.py`；加真实 `assert`；中文注释 + 项目风格。
5. **统计单一来源 + 漂移修复**：`python -m tools.scripts.update_stats` + `make stats-check` + `generate_adr_index --check` + `link_auditor --check-all` + `governance-docs-validator`；**不手写漂移数字**；`INDEX.md`→`docs/MOC.md`；`case-studies/`→`docs/case-studies/`；CLI 对齐 `--help`；`mypy tools .jcode ai-dev-framework/src`；`master`；`type(scope): 中文`；过时报告加横幅。
6. **`GOVERNANCE` 单文件300**：下调为"建议"，仅强制单函数≤50 + cc≤10（ADR-056），不虚报。
7. **环境**：**`.venv/bin/python`（3.11）跑门禁**；不改 `.mise.toml`（`make` 用裸 `python` + `python -m` + `.venv` 工具，已验证；pre-push 优先 `.venv`）。
8. **不削弱 P3**：`test_optimized_check_directory_parallel` 等未复现项不宣称已解决；不改测试糊弄；不 fail-open。
9. **Gate4**：本决策即 ADR-087；`docs/adr/ADR.md` 重新生成；`docs/architecture/multi-agent-queue.md`（用户）配套。

## 后果

- ✅ `make check` 全绿（含 `hooks_runner test` 覆盖率门禁 + 全量 pytest，tests=6014，6008 passed + 4 skipped 口径以最新 `update_stats` 为准）；`make lint/format/typecheck/doctor`、`make check` 组件、`stats-check`、`adr-index`、`link-audit`、`check_hooks_json_integrity`、`P2#10 跨进程并发/原子/不吞异常测试` 绿。
- ✅ 多 Agent 队列并发无丢、不污染 registry；编排恢复。
- ✅ 文档/代码单一数据源，减少反复漂移。
- ⚠️ 统计计数随你未跟踪文档/新增测试变化，须 `update_stats` 后 `stats-check`；提交前 `git diff` 受控文件；不替用户提交/不 push。
- ⚠️ `.jcode/hooks.json`/`.jcode/registry.json` 你已有 WIP，本 ADR 在其上叠加；与你最终合并内容对齐时再 `generate_adr_index` + `stats-check`。
