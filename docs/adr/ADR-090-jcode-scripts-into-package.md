# ADR-090: `.jcode/scripts` 游离层迁入包内，入口保留转发壳

**状态**: 接受
**日期**: 2026-12-11
**影响范围**: `.jcode/scripts/*.py`（14 个文件，2977 行）、`tools/scripts/agents/`（新建）、`.jcode/hooks.json`、`pyproject.toml`、`tests/test_jcode_*.py` 等引用测试

## 背景

`.jcode/scripts/` 是包外游离层：2977 行生产逻辑（context-sync 584 行、governance-auditor 486 行、hooks_runner 282 行等）

1. 以带连字符文件名存在（`context-sync.py` 不是合法模块名），只能用 `spec_from_file_location` 动态加载，不可静态导入；
2. 类型检查（mypy）不可达，ruff 与覆盖率门禁口径与包内不一致（`pyproject.toml` 覆盖率 source 虽含 `.jcode/scripts`，但门禁实践中仍以包内为准）；
3. 存在示例/生产倒置：`.jcode/scripts/multi-agent-orch.py` 反向调用 `examples/multi-agent-orch` 的 mock LLM 实现，生产入口依赖演示代码；
4. `.jcode/scripts/_common.py` 是 57 行转发垫片（正例），证明「包外只留壳、包内放实现」的形态在本仓可行。

## 决策

按文件逐个迁移，一次一个文件、一个提交（遵循 ADR-088 棘轮与 P1「一次一条路径」）：

1. **实现迁入 `tools/scripts/agents/`**，文件名改为下划线合法模块名（如 `context_sync.py`、`governance_auditor.py`、`hooks_runner_entry.py`、`multi_agent_orch.py`）；
2. **`.jcode/scripts/<原名>.py` 改为薄转发壳**：只做路径注入 + `from tools.scripts.agents.<mod> import main` + `raise SystemExit(main())`，保持 hooks.json、文档与用户命令的调用方式零改动；
3. **纳入包内门禁**：迁入文件同步进入 ruff/mypy 覆盖范围；`pyproject.toml` 覆盖率 source 保留 `.jcode/scripts`（壳也计入）直到全部迁移完成，再收敛为 `tools`；
4. **示例/生产倒置同批矫正**：`multi-agent-orch` 的真实实现上提包内（队列/文件锁逻辑），`examples/multi-agent-orch` 改为反向引用包内实现，mock 模式在入口帮助与 README 中显式标注「演示模式」；
5. **兼容策略**：测试中现有的动态加载用法（如 `test_jcode_hooks_runner.py` 的文件直加载修复，见 `95b61be`）随迁移改为包导入；带连字符的包外文件名不再作为模块被导入，仅作为可执行入口存活。

## 后果

- ✅ 2977 行实现全部可静态导入、可类型检查、可覆盖率度量；
- ✅ hooks 入口与命令方式不变，`.jcode/hooks.json` 无需改路径；
- ✅ 示例与生产方向恢复正常（生产 → 示例 单向依赖消除）；
- ⚠️ 迁移期间包内包外双存，必须逐文件切换并在同一提交内完成「迁入 + 改壳 + 改测试」，避免半迁移状态；
- ⚠️ `_common.py` 垫片与 `scheduled_dispatch.py` 等被多处子进程调用的文件需保留可执行位与 shebang，转发壳必须透传退出码。
