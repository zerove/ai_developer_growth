# ai_developer_growth 质量约束契约（机器可验，冲突时以本文件数字与命令为准）

> 本文件是全项目唯一门禁口径。`Makefile`、`AGENTS.md`、`.jcode/AGENTS.md`、CI 与本文件冲突时，以本文件为准并回改冲突方。
> 流程与角色见全局 `~/.jcode/AGENTS.md` 第 5、5.1 节与全局技能 `role-coordination`；本文件只写本项目数字与命令，不重复全局条文。

## 1. 唯一门禁入口（宣称完成前必跑）

```bash
make check-quality
```

等价定义（Makefile 现行）：`hooks_runner full`，即 lint + format --check + mypy + 全量 pytest（含 slow）+ 覆盖率门禁。任一步非零退出即失败，不许跳步、不许用快层冒充。

开发中窄门禁（不算完成证据，用后仍须补全量）：

```bash
make quick          # 增量：lint + 仅改动相关测试（5-60s）
make test           # 快层：跳过 slow，覆盖率未测；与 test-fast 同源（ADR-143）
make test-full      # 全量：含 slow 与覆盖率门禁（ADG_TEST_FULL=1 hooks_runner test）
```

治理附加门禁（发版/审计前跑，不替代 check-quality）：

```bash
make check          # check-quality 另加 validate-docs + check-index + semantic-graph + architecture-guard
make cov-gate BASELINE=.jcode/cov-baseline.json THRESHOLD=2.0
```

## 2. 数值门禁（唯一来源，禁止双写）

| 项 | 当前值 | 唯一来源 | 守则 |
|---|---|---|---|
| 行覆盖率 | `cov_min = 80` | `pyproject.toml` `[tool.adg]` | 只由 hooks 读取并传给 pytest-cov；禁止在 `[tool.coverage.report]` 再写 `fail_under`（历史上已因此漂移，见 pyproject 注释） |
| 分支覆盖率 | `branch_cov_min = 75` | 同上 | 同上 |
| 测试函数数 | 5183（2026-12-22 实测 `def test_`，`rg -n "^\s*def test_" tests ai-dev-framework/tests --glob 'test_*.py'`） | 本文件基线 | 只增不减；删改须 PR 说明并由验证者确认等价覆盖；README/`update_stats.py` 使用 `pytest --collect-only` 为展示口径，两者不同但都应单调不减 |
| 单测试超时 | 300s（pytest-timeout） | `pytest.ini` `timeout = 300` | CI job 30 分钟仅作兜底，不许用 job 超时掩盖单测超时 |
| ruff 行长/版本 | 120 / py311 | `pyproject.toml` `[tool.ruff]` | examples/** 排除在根配置外（示例各有独立配置），不许借排除扩大根范围 |
| mypy | strict（`python_version=3.11`，ignore_missing_imports） | `pyproject.toml` `[tool.mypy]` | warn_return_any=false 系既有取舍（大量裸 str 调用方），不许再新增同类豁免而不登记 |

覆盖率仅全量启用：`make test` 快层不测覆盖率，宣称覆盖率达标必须贴 `test-full` 或 `check-quality` 原始输出。

## 3. 接口与错误模型契约（设计者与实现者共用）

- hooks 统一入口：lint/typecheck/test/security/governance 一律经 `tools/scripts/hooks_runner.py`，禁止各脚本自拼命令旁路（历史串行裁定见 ADR）。
- 规则引擎路径：`tools/scripts/rules_engine/`；resolver 类文件（`tools/scripts/_*_resolver.py`）改动须同步其测试与基线，不得只改实现。
- 治理层文档：GOVERNANCE.md（355 行）为治理正本，AGENTS.md agent 索引与 `.jcode/AGENTS.md` 工作流为指针层；新增规则先落 GOVERNANCE 再加指针，禁止三处各写一份互不一致的流程。
- 配置来源：`pyproject.toml`（ruff/mypy/cov）+ `pytest.ini`（采集与超时）+ `.adg/config.yml` 可覆盖 `[tool.adg]`；改阈值只改 `[tool.adg]` 并同步本表。

## 4. 测试矩阵要求

每个新规则、新 resolver 或 hooks 改动至少覆盖三类，缺一驳回：

1. 正常路径：精确断言（返回值/行数/错误类型全等，禁止只断言非空或通过）；
2. 边界：空输入、超限文件、缺配置、离线/未安装三态（参照 pip-audit 三态用例风格）；
3. 兼容：快层与全量口径一致（同源委托，ADR-143）、基线只减不增（baseline snapshot 拒增须有失败用例）。

慢类标记（slow）按实测分档，禁止为赶快层把重型用例静默标慢而不留复测依据（见近期 mutation/db/hooks 分档提交）。

## 5. 豁免登记（禁止静默放宽）

当前豁免见 `docs/` 与 `.jcode/exceptions.yaml`，本节只登记新增口径：任何新增 allowlist、文件行数豁免或阈值放宽，须逐条写明规则名、位置、理由、到期日、回填任务编号；到期未处理即视为门禁失败。历史「文件行数豁免撤销回填 ADR-142」为正例（豁免必须有回填路径）。

## 6. 完成定义

- 日常变更：`make check-quality` 全绿 + 验证者原始输出；
- 发版/治理审计：另加 `make check` 全绿；
- 仅快层绿、`make test` 绿或子集 pytest 绿，均不许宣称完成。
