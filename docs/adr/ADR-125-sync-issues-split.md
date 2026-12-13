# ADR-125: sync_issues 拆分（三类二十余方法含 main 按域切分、既有三子模块零触碰、TYPE_CHECKING 回引保全）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/sync_issues.py`（原 486 行，三类：`ProjectCard`/`_SimpleCard`/`GitHubProjectsSync`，加 `create_sync_tool`/`_execute_sync_command`/`_run_with_sync`/`main`）拆为门面与域子模块；既有 `_sync_issues_dispatch.py`（30 行）/`_sync_issues_io.py`（19 行）/`_sync_issues_parser.py`（38 行）零触碰；门面保留三类对外形态与 `main` 入口。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核（以拆分前 486 行版本为准）：三类四函数——`ProjectCard`（36 行，dataclass 无方法）、`_SimpleCard`（46 行，dataclass 无方法）、`GitHubProjectsSync`（55 行，21 方法：`__init__`、`_init_caches`、`sync_issue_to_project`、`_get_project_cards`、`_create_project_card`、`_update_project_card`、`_find_column_for_labels`、`_find_column_for_state`、`_default_column_id`、`_get_target_column_id`、`sync_project_to_issues`、`_resolve_column_name`、`_sync_label`、`_sync_state`、`_sync_card_to_issue`、`full_sync`、`sync_specific_issues`、`get_project_info`、`_extract_issue_number`、`_build_issue_summary`、`list_project_issues`）；模块函数 `create_sync_tool`（427 行）、`_execute_sync_command`（439 行）、`_run_with_sync`（450 行）、`main`（464 行）。头部经 31-33 行以显式别名导入既有三子模块的 `_dispatch_sync_command`/`_print_json_result`/`_resolve_token`/`_build_sync_parser`，并导入 `requests` 与 PyGithub 符号。

消费面核查（落盘前实测）：

- 既有三子模块回引门面（硬约束）：`tools/scripts/_sync_issues_dispatch.py:9` 在 `TYPE_CHECKING` 块内 `from tools.scripts.sync_issues import GitHubProjectsSync` 回引本门面类型（`_dispatch_sync_command` 签名引用该类）。拆分后该回引路径必须仍可达且类型同一；三子模块文件本身零触碰；
- 测试模块绑定导入：`tests/test_sync_issues.py:23` 以 `import tools.scripts.sync_issues as si` 绑定门面，经 `si.GitHubProjectsSync` 构造与 `python -m tools.scripts.sync_issues` 子进程路径（238 行）双路覆盖，模块绑定与 `-m` 入口形态必须逐字保全；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），逐文件目标 ≤300 行；本文件 `structure` 存量随拆分删除，新代码不进存量（逐条对应待整合实测回填）。

窗口前提（本窗四拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析（被替换名一律经门面当前属性解析，不得直引子模块全局）；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。

## 决策

1. **门面留三类与入口形态**：`sync_issues.py` 重写为门面，保留原 docstring 要旨，自子模块显式再导出 `ProjectCard`/`_SimpleCard`/`GitHubProjectsSync` 及 `create_sync_tool`/`main` 等对外符号并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。三类字段与方法签名逐字不变；`python -m tools.scripts.sync_issues` 入口经门面 `main` 语义不变；
2. **既有三子模块零触碰（本文件硬约束）**：`_sync_issues_dispatch.py`/`_sync_issues_io.py`/`_sync_issues_parser.py` 真源、内容、被导入路径全部不变；门面继续以显式别名自三子模块导入四符号（31-33 行形态保全），且`_execute_sync_command` 等门面侧调用点经门面当前导入解析，不得改走子模块直引而令替身边界漂移；
3. **TYPE_CHECKING 回引保全**：`_sync_issues_dispatch.py:9` 自门面回引 `GitHubProjectsSync` 的路径与类型同一性在整合时复核回填；若 `GitHubProjectsSync` 整类迁子模块，门面再导出须保证 `is` 同一与构造路径不变，落点以整合实测为准（登记未决项 U125-1），本 ADR 不改其 import 块；
4. **类体按域逐字迁入子模块**：卡片模型域（`ProjectCard`/`_SimpleCard`）、同步域（`GitHubProjectsSync` 的 issue↔project 同步与列查找方法簇）、入口域（`create_sync_tool`/`_execute_sync_command`/`_run_with_sync`/`main`）按域逐字迁入子模块，方法体零改动，仅每子模块头文件按实测全局引用补齐导入；缓存状态（`_init_caches`）随类本体同文件，不得拆散致双实例；
5. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原三类加四函数及 `GitHubProjectsSync` 21 方法等于门面与子模块集合）与定向测试证明。

## 后果

- ✅ 486 行单文件收敛为门面加域子模块，既有三子模块与 `-m` 入口零改动；
- ⚠️ dispatch 的 `TYPE_CHECKING` 回引指门面：类真源迁移后门面再导出同一性破损，类型检查将先行报错，须以 `mypy` 复验（决策 3）；
- ⚠️ `_init_caches` 状态若跨文件拆散将致缓存不一致，须同域同文件并以初始化用例复验（决策 4）；
- ⚠️ 测试以模块绑定经门面构造，子模块直引构造将绕过替身边界，须以全文件复验拦截（决策 2）。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 形态先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-123：secret_scanner 拆分（`TYPE_CHECKING` 回引门面保全先例）

## 验证

- 整合实测（行数）：原 486 行 → 门面 `sync_issues.py` 94 行 + `_sync_issues_core` 59 行 + `_sync_issues_project` 178 行 + `_sync_issues_from_project` 118 行 + `_sync_issues_bulk` 125 行 + `_sync_issues_cli` 79 行 + `_sync_issues_resolver` 55 行，全部在 300 行上限内；既有 `_sync_issues_dispatch` 30 行、`_sync_issues_io` 19 行、`_sync_issues_parser` 38 行零触碰（`git diff` 为空），其 `TYPE_CHECKING` 回引门面 `GitHubProjectsSync` 绑定保持成立；
- 计划命令复跑：`ruff check` 与 `ruff format --check` 全绿，`mypy tools/scripts/sync_issues.py` 成功无问题，定向测试 `test_sync_issues.py` 28 passed，`python -m tools.scripts.sync_issues --help` 退出 0；
- 整合修复留痕：混入类 `TYPE_CHECKING` 属性声明误用 `if TYPE_CHECKING:` 块包裹致 mypy 11 处错误（no-redef/attr-defined），已统一改为类级注解直写、仅方法存根留在 `TYPE_CHECKING` 内并移除未用导入，修复后四门全绿，与 ast_fixer 先例同口径；
- 结构检查：`check_structure_patterns` 对门面与新六子模块零命中，本文件结构存量 1 条随拆分删除；新增 `type:使用 Any 类型` 存量经 `hooks_runner baseline recompute` 实测入基线（bulk 2、core 2、from_project 1、project 2，合 7 条，系原文件既有 Any 随方法迁移显形，非新增引入）；
- 远程 CI 以推送后新 run 结果为准。

残余未决：无阻塞项。U125-1 组合类落门面与三回引同一性以本节为准；U125-2 缓存状态随核心混入单点构造、经组合类实例共享；U125-3 `-m` 入口冒烟退出 0、模块绑定导入逐字可用；U125-4 行数与基线对应关系以本节回填闭合（Any 七条为迁移显形已入基线登记）。
