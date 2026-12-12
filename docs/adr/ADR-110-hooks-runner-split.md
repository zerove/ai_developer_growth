# ADR-110: hooks_runner 拆分（注册表与别名留门面、处理器域迁子模块、patch 面经门面解析）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `tools/scripts/hooks_runner.py`（814 行，31 个顶层符号）拆为门面与域子模块；门面保留转发注册表（`_FORWARDED_GROUPS`/`_FORWARDED`、`__getattr__` 与 `_resolve`）、`run_*` 兼容别名、`_build_handlers`/`_dispatch` 与 `main`；doctor/baseline/secret-scan 与语言规则处理器按域迁入同目录子模块。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核：`hooks_runner.py` 814 行，31 个顶层符号（29 函数 + `__getattr__`/`_resolve`，另有 `logger`、`_SIMPLE_COMMANDS`、`_MULTI_COMMANDS` 等模块常量）。结构分两层：其一，上半为兼容层（约 1-250 行）——`_FORWARDED_GROUPS` 按七组登记历史转发符号，`__getattr__`（PEP 562）按需解析并回填 `globals()`，`_resolve(name)` 经 `sys.modules[__name__]` 取当前属性，`run_lint`/`run_format_check`/`run_typecheck`/`run_tests`/`run_security` 五个别名（220-247 行）再经 `_resolve("_orig_*")` 委托 `hooks.basic_checks` 原实现；其二，下半为本文件自有处理器（约 248-814 行）——`_print_check_result`、`_language_rules_*`、`_handle_quality_gate`/`_handle_governance_audit`、doctor 三探针与 `_handle_doctor`、`_handle_ci_heartbeat`、baseline 三处理器、`_handle_secret_scan` 系列，以及 `_build_handlers`（735-773 行，27 命令别名表）与 `_dispatch`（776-804 行）、`main`（807-810 行）。

patch 面核查（落盘前实测，与主会话初步结论一致并补全）：

- 字符串 patch 十五处，分布于 `tests/test_hooks_runner.py`（246/256/265/274/283/306/329/362/371 行）与 `tests/test_hooks_runner_contracts.py`（44/52/69/82/107/115 行），被 patch 名为 `run_lint`、`run_format_check`、`run_typecheck`、`run_tests`、`run_security`、`run_quality_gate`、`run_diff_checks`、`scan_secrets`、`_handle_doctor`、`_handle_ci_heartbeat`；其中后五者在 `_build_handlers` 中以裸名入表（`doctor`/`ci-heartbeat`/`secret-scan` 三条）或经 `_resolve` 间接解析（`scan_secrets` 由 `_handle_secret_scan` 调用）；
- `patch.object` 面分布更广：`tests/test_hooks_runner_handlers.py:145` 以 `patch.object(hooks_runner, "run_quality_gate", ...)` 替换后由 `_handle_quality_gate` 调用；`tests/test_hooks_runner_round2.py` 以 `patch.object(hr.subprocess, "run", ...)` 六处（65/77/89/97/102/107 行）锁定 `_check_pre_commit_hook` 与 `_check_tool_available` 两处 `subprocess.run` 调用（398 与 414 行，另两处为 `subprocess.TimeoutExpired` 异常引用），并以 `patch.object` 替换 `_check_pre_commit_hook`、doctor 三探针、`_count_current_issues`、`scan_secrets`、`_run_simple`、`_build_parser`、`_dispatch` 等本文件处理器；
- 直接导入面：`test_hooks_runner.py:21-33` 自门面导入十二个历史转发符号，`tests/test_gate_hardening.py:112/142/154` 导入 `_doctor_check_toolchain`/`_check_pre_commit_hook`，`tests/test_phase2_5_integration.py:88-116` 导入 `_build_parser`/`_dispatch`。拆分后门面导入面必须逐字不变，且经 `__getattr__` 转发的符号不得被子模块化误伤。
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`，含末行换行口径亦超），逐文件目标 ≤300 行；本文件基线 1 条 `structure` 存量（54 存量之一）随拆分删除，新代码不进存量。

## 决策

1. **门面留兼容层与分发层**：`hooks_runner.py` 重写为门面，保留原 docstring 要旨与 ADR-079 自举块，保留 `_FORWARDED_GROUPS`/`_FORWARDED`、`__getattr__` 与 `_resolve`（二者为 patch 语义真源，沿 ADR-100/103 门面解析先例）、五个 `run_*` 别名、`_SIMPLE_COMMANDS`/`_MULTI_COMMANDS`、`_CHECK_PHASES`/`_PHASE_INDEX` 与 `_full_*` 全局、`_build_handlers`/`_dispatch`/`main`。`_build_handlers` 的别名表形态不变：本文件自有处理器仍以裸名入表，历史转发处理器仍经 `_resolve("_handle_*")` 解析，测试对裸名与 `_resolve` 名的 patch 均须在门面命名空间生效；
2. **处理器按域逐字迁入子模块**：doctor 域（`_doctor_check_*` 三探针 + `_handle_doctor` + `_check_tool_available`）、baseline 域（`_baseline_file_for`/`_handle_baseline_validate`/`_count_current_issues`/`_compare_baseline_with_current`/`_handle_baseline_recompute`）、secret-scan 域（`_print_secret_text`/`_output_secret_result`/`_handle_secret_scan`）、语言规则与门禁域（`_print_check_result`/`_language_rules_*`/`_handle_language_rules`/`_handle_quality_gate`/`_handle_governance_audit`/`_check_pre_commit_hook`）按域迁入子模块，方法体逐字不变，仅每子模块头文件按实测全局引用补齐导入；子模块内被 patch 名的调用点（`_handle_doctor` 内调三探针、`_handle_baseline_recompute` 内调 `_count_current_issues` 与 `_compare_baseline_with_current`、`_handle_secret_scan` 内调 `scan_secrets`、`_handle_quality_gate` 内调 `run_quality_gate`）一律改走门面解析（`_resolve("<名>")` 或等价真源读取门面当前属性，同 ADR-103 决策 2），不得直引子模块全局；
3. **`subprocess` patch 面专项核查（未决登记）**：本文件 `subprocess.run` 两处调用点（`_check_pre_commit_hook` 398 行、`_check_tool_available` 414 行）被 `test_hooks_runner_round2.py` 以 `patch.object(hr.subprocess, "run", ...)` 六处锁定。拆分后若该二函数迁入子模块，子模块以 `import subprocess` 绑定的是同一模块对象，`patch.object(hr.subprocess, "run")` 仍作用于该对象、语义不变；但整合时须逐一复核六处断言（含 `TimeoutExpired` 与 `OSError` 分支）并回填核查结论为未决转关闭项，本 ADR 不预断结论。门面须保留 `import subprocess` 使 `hr.subprocess` 属性可达；
4. **中段导入（E402）沿用**：门面保留 `_resolve` 定义后三行中段导入并以 `# noqa: E402` 沿用现有形态（`Language`/`CheckResult`/`SecretScanResult`/`scan_secrets`，207-211 行），仅供语言规则与门禁域处理器自门面取用；子模块各自头文件导入按实测补齐，不借门面中转 import 规避 E402。门面 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103 门面形态），`__all__` 须覆盖五 `run_*` 别名与 `_build_handlers`/`_dispatch`/`main` 等门面直留符号；
5. **基线与迁移脚本**：删除本文件 1 条 `structure` 条目，子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原 31 顶层符号 + 常量 = 门面与子模块集合）与定向测试证明（沿 ADR-103 决策 5）。

## 后果

- ✅ 814 行单文件收敛为门面 + 域子模块，转发兼容层与分发层零改动，历史导入面逐字保全；
- ⚠️ patch 面厚重：十五处字符串 patch 与两文件 `patch.object` 面须逐个经定向测试复验，静默失效风险集中在 `_build_handlers` 裸名入表三条与 `_handle_quality_gate` 的 `run_quality_gate` 调用点（决策 2）；
- ⚠️ `subprocess` 二处调用的 patch 面结论待整合核查回填（决策 3），未关闭前不得宣称该面已保全；
- ⚠️ 门面中段导入与 `__getattr__` 转发并存：新增历史符号须同步登记 `_FORWARDED_GROUPS` 与门面导入，否则子模块解析将回退到子模块全局而非门面替换对象（同 ADR-103 后果条）。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-100：auto_fix 一级拆分（`_resolve_guard` 门面解析先例）
- ADR-099：exception_manager 拆分（门面 `__all__` 形态）

## 验证

- 整合复验通过。命令：`python -m pytest tests/test_hooks_runner.py tests/test_hooks_runner_contracts.py tests/test_hooks_runner_handlers.py tests/test_hooks_runner_round2.py tests/test_gate_hardening.py tests/test_phase2_5_integration.py -q`；定向四文件 90 passed（车道工报告），`test_gate_hardening.py` 等集成批在最终工作区复跑通过（见 ADR-115 批注基线节）。
- 字符串 patch 十五处逐条覆盖：`scan_secrets`/`_handle_doctor`/`_handle_ci_heartbeat` 等裸名替身经门面解析到达（`_build_handlers` 条目与子模块调用点均经门面当前属性读取），上行四文件全过即证据。
- `subprocess` 二处 patch 面关闭：全仓无 `patch("tools.scripts.hooks_runner.subprocess...")` 字符串替身，仅 `patch.object(hr.subprocess, "run")` 改全局 subprocess 模块属性；doctor 子模块两探针调用改经门面取 `subprocess`（其 docstring 明示「替换门面 subprocess.run 时真实路径读到当前值」），该面在定向四文件内覆盖。
- 符号集合核对：原 31 顶层函数 = 门面与子模块集合，门面 `__all__` 56 符号（原导入面 + 31 函数，含历史 PEP 562 转发），无缺失。整合中另修两处：`_hooks_runner_language.py` 四处 `: Any` 类型声明改为与真源对齐的精确签名（新存量不进基线，ADR-102 口径）；解析器 `_hooks_runner_resolver.py` 在 `-m` 形态下候选键全名→正向判定的 `__main__` 加模块级缓存（门面注册为 `__main__` 时无全名键、回退不得用解析器自身），双路 `--help` 与 `baseline recompute` 入口冒烟通过。
- `ruff check` + `ruff format --check` + `mypy` 七文件全绿（车道复验与主会话复核一致）。
- `ai_quality_gate.check_file` 五检查七文件全过、0 issues；行数实测：门面 284、`_forwarded` 199、`_doctor` 191、`_language` 123、`_baseline` 113、`_secret` 75、`_resolver` 79（全 ≤300）。
- `baseline recompute`：本文件 structure 条目已随六拆统一删除（基线 54/43→48/37，见 ADR-115 基线节），零新存量。
- 远程 CI 以推送后新 run 结果为准。
