# ADR-091: 门禁入口单源化，编排唯一、判定降为被调用库、阈值与基线各一处真源

**状态**: 接受
**日期**: 2026-12-11
**影响范围**: `tools/scripts/hooks_runner.py`（`quality-gate-new` 子命令）、`tools/scripts/quality_gate.py`（812 行）、`tools/scripts/ai_quality_gate.py`（646 行常量）、`tools/scripts/rules_engine/`（阈值真源）、`.jcode/baseline.json`（棘轮格式）、`tests/test_quality_gate_full.py`、`tests/test_baseline_schema_isolation.py`、`tests/test_hooks_runner_round2.py`

## 背景

优化方案 P1 第 1 项记录「四路并行」：`quality_gate.py` / `ai_quality_gate.py` / `hooks_runner.py` / `rules_engine.checker`。2026-12-11 实测后现状比记录收敛，但仍有三处双源：

1. **编排入口名义单源、实际双命令**：主路径是 `hooks_runner quality-gate`（经 `domain_checks.run_quality_gate` 收集文件、调 `ai_quality_gate.check_file`、套 `.jcode/baseline.json` 棘轮）。另有 `quality-gate-new` 子命令（`_handle_quality_gate_new`）先跑 `rules_engine.checker.check_directory` 再交 `quality_gate.QualityGateEngine` 判定，仓内无 CI/hooks/pre-commit 引用，仅测试覆盖；
2. **行数阈值双写**：`rules_engine/complexity_checker.py` 的 `max_lines_per_file` 默认 300 与 `ai_quality_gate.MAX_FILE_LINES = 300` 各写一份（后者注释自承 GOVERNANCE 单文件 ≤300）。ADR-088 已声明此双来源，改一处漏一处即口径漂移；
3. **基线双模型**：仓内生产路径用 `.jcode/baseline.json` 棘轮格式（`{version, files: {path: {issue_key: count}}}`，由 `hooks/baseline.py` 维护）；`quality_gate.BaselineManager` 另有一套基线文件格式与对比逻辑，仅被 `QualityGateEngine` 与两个测试文件使用。两套基线互不可读，是「基线刷新后另一入口仍报漂移」类问题的根源类别。

另实测澄清方案记录一处误判：`quality_gate.py` 并非第四路编排——`QualityGateEngine.evaluate` 只接收已算好的 `CheckResult` 列表做闸门判定与报告生成，不收集文件、不跑检查，本质是判定/报告库，应按被调用库定性而非退役。

## 决策

1. **编排唯一入口为 `hooks_runner`**：`quality-gate` 命令保持唯一门禁编排入口（收集 → 检查 → 棘轮豁免 → 结论）。`quality-gate-new` 子命令退役：从 `hooks_runner` 的命令表与分发中移除，`tools/scripts/quality_gate.py` 保留为被调用的判定/报告库（`QualityGateEngine` / `run_quality_gate` 门面签名不变），其文档字符串标注「仅供库调用，禁止新增编排入口」；
2. **行数阈值唯一真源为 `rules_engine`**：`ai_quality_gate.MAX_FILE_LINES` 改为从 `rules_engine.complexity_checker` 的阈值函数读取（保留同名常量转发，调用方零改动），全仓行数阈值只此一处可调；
3. **基线唯一模型为棘轮格式**：`BaselineManager` 的文件格式与对比实现收敛到 `.jcode/baseline.json` 棘轮 schema（`hooks/baseline.py` 的载入/计数函数为唯一实现），`QualityGateEngine` 经该实现读写基线。旧格式基线文件由载入层做显式一次性转换或明确报错，禁止静默双读；
4. **一次一条路径分批落地**：每步独立提交、独立门禁（定向测试 + `baseline recompute` 零差异 + 全量质量门禁），顺序为阈值单源 → 基线单源 → `quality-gate-new` 退役。

## 后果

- ✅ 门禁入口从「一主一新两命令」收敛为单一编排入口，后续新增检查只需挂 `hooks_runner` 主路径；
- ✅ 行数阈值与基线格式各一处真源，杜绝改一漏一的口径漂移；
- ✅ `quality_gate.py` 812 行判定逻辑（闸门规则、SARIF 报告）保持可用，不做无谓重写；
- ⚠️ `quality-gate-new` 是已发布的 CLI 子命令（`adg` 体系外无外部引用证据，仓内引用面仅测试需同步改），退役时在帮助文本保留一行迁移提示一个版本周期；
- ⚠️ `BaselineManager` 测试（`test_baseline_schema_isolation.py`、`test_quality_gate_full.py`）需随收敛同步改导入与断言，旧格式样本转为转换用例。
