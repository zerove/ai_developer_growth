# ADR-114: dashboard 拆分（路由注册域迁子模块、门面留 create_app/main 与 patch 到达面）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `tools/scripts/rules_engine/dashboard.py`（572 行，12 个顶层函数 + `HTML_TEMPLATE` 模块常量与查询层再导出）拆为门面与路由域子模块；门面保留 `create_app`/`main`、`_load_rules_summary`/`_get_rule_docs` 规则加载域与 `HTML_TEMPLATE`，路由注册函数（basic/ci/record/v3 系列）与 `_get_db_size` 按域迁入子模块。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核：`dashboard.py` 572 行，自有顶层函数 12 个（`_add_basic_routes` 46 行、`_add_ci_routes`、`_add_record_routes`、`_add_v3_health_route`、`_add_v3_check_route`、`_load_rules_summary` 31 行、`_get_rule_docs`、`_add_v3_rules_routes`、`_add_v3_status_route`、`create_app` 28 行、`_get_db_size`、`main` 21 行；模块常量另有 `HTML_TEMPLATE` 一处大模板字符串，前 270 行主体）；另自 `._dashboard_queries` 与 `.store` 再导出 `get_latest_report`/`get_trend_data`/`init_db`/`record_run` 四符号供路由与测试取用。`create_app`（505-532 行）内按固定顺序注册七组路由：`_add_basic_routes` → `_add_ci_routes` → `_add_record_routes` → `_add_v3_health_route` → `_add_v3_check_route` → `_add_v3_rules_routes` → `_add_v3_status_route`，各注册函数以闭包捕获 `app` 与 `conn`。

消费面核查（落盘前实测，与主会话初步结论一致并补全）：

- `tests/test_dashboard.py:7-12` 自门面导入 `get_latest_report`/`get_trend_data`/`init_db`/`record_run` 四再导出符号，141 行起八处以 `from ...dashboard import create_app` 直调取应用；
- `tests/test_dashboard_round2.py:17-27` 自门面导入 `_add_ci_routes`/`_add_record_routes`/`_add_v3_check_route`/`_add_v3_health_route`/`_add_v3_rules_routes`/`_get_db_size`/`_get_rule_docs`/`create_app`/`init_db`，并多处以 `from tools.scripts.rules_engine import dashboard as dash` 做门面属性调用：176/188 行 `dash._load_rules_summary()`（含 194 行错误分支 `["rust"] == -1` 与 269 行 `{"error": "ADG rules module not available"}` 两异常注入锁定）、247/256 行 `dash.main()`（含 uvicorn 缺失与装配两路）；
- `tests/test_misc_runner_round2.py:276` 以字符串 `patch("tools.scripts.rules_engine.dashboard.create_app", return_value=app)` 替换门面 `create_app`，由 `tools/scripts/hooks/misc_runner.py:468` 的函数内导入取用路径消费（该处为运行时导入，patch 面指向门面属性）；
- `_load_rules_summary`（410-440 行）错误分支语义被 round2 异常注入测试锁定：单语言加载失败记 `-1` 继续（433-440 行 `except Exception` 带日志）、模块导入失败整体返回 `{"error": ...}`，拆分不得改此两分支；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`，含末行换行口径亦超），逐文件目标 ≤300 行；本文件基线 1 条 `structure` 存量随拆分删除（基线总量以整合时实测为准，本 ADR 不锁总量数字），新代码不进存量。

## 决策

1. **门面留装配层与规则加载域**：`dashboard.py` 重写为门面，保留原 docstring 与 API v2/v3 说明、查询层四再导出符号、`HTML_TEMPLATE`、 `_load_rules_summary`/`_get_rule_docs`（错误分支语义逐字保全，见背景）、`create_app` 与 `main`。`create_app` 的七组路由注册顺序与参数传递逐字不变，各 `_add_*_routes` 函数体内闭包语义（捕获 `app`/`conn`/`ci_data_dir`）逐字保全；
2. **路由注册域逐字迁入子模块**：`_add_basic_routes`/`_add_ci_routes`/`_add_record_routes`（v2 注册域）与 `_add_v3_health_route`/`_add_v3_check_route`/`_add_v3_rules_routes`/`_add_v3_status_route`（v3 注册域）、`_get_db_size` 按域迁入同目录子模块，函数体逐字不变，仅每子模块头文件按实测全局引用补齐导入（`get_trend_data`/`get_latest_report`/`record_run` 自查询层、`subprocess`/`json`/`sqlite3` 相关引用等）；路由函数之间无互调，迁入后经门面再导出，测试的门面直接导入面（round2 的 9 符号导入）须逐字可达；
3. **`main` 内 `create_app` 调用须经门面解析（未决登记）**：`tests/test_misc_runner_round2.py:276` 的字符串 patch 指向门面属性 `dashboard.create_app`，而 `main` 的调用点位于门面（548-568 行 `app = create_app(...)`）。若 `create_app` 本体留在门面则 patch 天然到达；整合时须逐一复核该处断言与 `dash.main()` 两路测试（247/256 行）并回填核查结论为未决转关闭项，本 ADR 不预断结论。若落盘裁决将 `create_app` 本体迁入子模块，则 `main` 内调用一律改走门面解析（读取门面当前属性，同 ADR-103 决策 2），不得直引子模块全局；
4. **门面 `__all__` 形态与再导出**：门面 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103 门面形态），须覆盖四查询层再导出符号、`create_app`/`main`/`_load_rules_summary`/`_get_rule_docs` 与各 `_add_*_routes`/`_get_db_size`；`misc_runner.py:468` 函数内导入语句零改动；
5. **基线与迁移脚本**：删除本文件 1 条 `structure` 条目，子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原 12 函数 + `HTML_TEMPLATE` + 4 再导出符号 = 门面与子模块集合）与定向测试证明（沿 ADR-103 决策 5）。

## 后果

- ✅ 572 行单文件收敛为门面 + 路由域子模块，七组路由注册序与闭包语义零改动，门面导入面逐字保全；
- ⚠️ patch 到达性集中在 `main` 的 `create_app` 调用点（决策 3）：若本体迁子模块而调用仍直引子模块全局，字符串 patch 将静默失效，须以定向测试复验后回填；
- ⚠️ `_load_rules_summary` 两错误分支被异常注入测试锁定，迁移时若顺带改捕获或返回值形态将直接红，须逐字保全（决策 1）；
- ⚠️ 路由对外经 FastAPI 注册，子模块拆分后注册序漂移只在端到端请求层暴露，须以 TestClient 定向测试覆盖七组路由（v2 三组 + v3 四组）。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、字符串 patch 到达面先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-110：hooks_runner 拆分（门面留分发层、patch 面逐项复核形态）
- ADR-099：exception_manager 拆分（门面 `__all__` 形态）

## 验证

- 整合复验通过。命令：`python -m pytest tests/test_dashboard.py tests/test_dashboard_round2.py tests/test_misc_runner_round2.py -q`；定向三文件 72 passed（15+25+32，车道工报告，主会话抽验 `test_dashboard.py`+`test_dashboard_round2.py` 一致）。
- patch 到达性关闭（原决策 3）：`create_app` 本体留门面、`main` 于门面全局调用，`patch("tools.scripts.rules_engine.dashboard.create_app")` 替身天然到达（主会话活体冒烟：替身经 `main` 被调一次；替换门面 `_load_rules_summary` 后 `GET /api/v3/rules` 返回替身值 `{'python': 999}`，端点经 `_dashboard_v3` 的 `_resolve` 按名读门面当前属性）。无 `_add_*` 替换面（全仓仅该字符串 patch 一处），故 `create_app` 内七组路由注册保持门面全局直调、注册序不变。
- 符号集合核对：原 12 顶层函数 = 门面 {`create_app`, `main`} ∪ 数据域 {`_load_rules_summary`, `_get_rule_docs`, `_get_db_size`} ∪ 基础路由域 {`_add_basic_routes`, `_add_ci_routes`, `_add_record_routes`} ∪ v3 路由域 {`_add_v3_health_route`, `_add_v3_check_route`, `_add_v3_rules_routes`, `_add_v3_status_route`}，无遗漏无重复（额外仅解析器 `_resolve`）；`HTML_TEMPLATE` 整迁 `_dashboard_template.py`。门面 `__all__` 29 符号（含测试实测导入名与 `FastAPI` 类型注解面），与子模块同一对象；`_load_rules_summary` 两错误分支（单语言记 `-1`、模块缺失整体错误）逐字保全，round2 异常注入锁定面在定向批内覆盖。`_dashboard_queries.py` 为既有查询层文件，未在本波拆分内改动。
- `ruff check` + `ruff format --check` + `mypy` 五文件全绿（主会话独立复核）。
- `ai_quality_gate.check_file` 五检查五文件全过、0 issues；行数实测：门面 162、`_dashboard_template` 221、`_dashboard_data` 75、`_dashboard_basic` 100、`_dashboard_v3` 148（全 ≤300）。
- `baseline recompute`：本文件 structure 条目已随六拆统一删除（基线 54/43→48/37，见 ADR-115 基线节），零新存量。
- 远程 CI 以推送后新 run 结果为准。
