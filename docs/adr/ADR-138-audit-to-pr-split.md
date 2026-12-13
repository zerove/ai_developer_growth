# ADR-138: audit_to_pr 拆分（21 函数按审计执行/行解析/报告格式化/GitHub PR/工作流编排切分、字符串 patch 20 处精确打门面）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/audit_to_pr.py`（原 382 行，21 函数含 `main`）拆为门面与域子模块；门面保留 21 函数对外形态；既有 `_audit_to_pr_cli`/`_audit_to_pr_counts`/`_audit_to_pr_format`/`_audit_to_pr_parse` 四子模块零触碰。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时盘点（以拆分前 382 行版本为准）：21 个顶层函数——`run_governance_audit`、`_process_audit_line`、`parse_audit_output`、`format_pr_report`、`_check_git_repo`、`_check_gh_cli`、`_get_current_branch`、`_create_temp_branch`、`_push_branch`、`_create_pr_with_body`、`_write_body_to_tempfile`、`_resolve_head_branch`、`create_github_pr`、`format_audit_results_json`、`_handle_stdin_mode`、`_run_audit_and_generate_report`、`_handle_output`、`_handle_create_pr`、`_handle_stdout_output`、`_run_audit_workflow`、`main`。头部已自四既有子模块分行导入辅助符号（cli 2、counts 2、format 9、parse 2），本文件余体为审计执行、报告组装与 PR 创建。

消费面核查（落盘前实测）：

- 替身面结论（本文件关键事实）：字符串 patch 共 20 处精确打门面——`tests/test_audit_to_pr_pr.py` 以 `@patch("tools.scripts.audit_to_pr.run_governance_audit")` 4 处、`parse_audit_output` 4 处、`format_pr_report` 4 处、`create_github_pr` 2 处及 `subprocess.run` 6 处（属性面打门面模块的 `subprocess` 名）；被替换四函数须在拆分后仍经门面当前属性被其真实调用点（工作流编排 `_run_audit_workflow`/`_handle_*` 簇）解析；`subprocess.run` 面须保门面模块名 `subprocess` 可被设为替身对象且子模块调用点经同一门面名解析，禁止改为子模块自有 `import subprocess` 隔离绑定；
- 域划分（以拆分前函数面为准）：审计执行域（`run_governance_audit`/`_process_audit_line`/`parse_audit_output`）、报告格式化域（`format_pr_report`/`format_audit_results_json`）、GitHub PR 域（`_check_git_repo`/`_check_gh_cli`/`_get_current_branch`/`_create_temp_branch`/`_push_branch`/`_create_pr_with_body`/`_write_body_to_tempfile`/`_resolve_head_branch`/`create_github_pr`）、工作流编排域（`_handle_stdin_mode`/`_run_audit_and_generate_report`/`_handle_output`/`_handle_create_pr`/`_handle_stdout_output`/`_run_audit_workflow`/`main`）；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行，逐文件目标 ≤300 行；本文件 `structure` 存量（文件超过 N 行 1 条）随拆分删除。

窗口前提（本窗六拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。此前波六、波七 ADR-128~135 已收敛 8 文件、基线降至 37/25，本波为清存量最后六个超 300 行文件之一。

## 决策

1. **门面留审计到 PR 对外形态**：`audit_to_pr.py` 重写为门面，保留原 docstring 与用法要旨，自子模块显式再导出 21 函数及四既有子模块的既有再导出符号，并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。既有导入面与函数签名逐字不变；
2. **字符串 patch 面保全（本文件硬约束）**：20 处字符串 patch 所指四函数与 `subprocess.run` 属性面在拆分后必须仍经门面当前属性被真实调用点解析；工作流编排域调用点须经门面解析或等价门面属性读取路径，不得在子模块内直引同名真源绕过门面；门面须保留模块名 `subprocess` 供属性面替换同一性（沿 ADR-103/110/135 门面解析通则）；
3. **按域逐字迁入子模块并守既有四子模块零触碰**：审计执行域、报告格式化域、GitHub PR 域、工作流编排域按域逐字迁入新子模块，函数体零改动，仅每子模块头文件按实测全局引用补齐对四既有子模块的导入；`_audit_to_pr_cli`/`_audit_to_pr_counts`/`_audit_to_pr_format`/`_audit_to_pr_parse` 内容与被导入路径全部不变，禁止把其符号迁入新子模块（登记未决项 U138-1）；
4. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（21 函数等于门面与子模块集合）与定向测试证明（登记未决项 U138-2）。

## 后果

- ✅ 382 行单文件收敛为门面加域子模块，审计报告与 PR 创建消费面零改动；
- ⚠️ 四函数若改为子模块直引将致 14 处 patch 静默失效而测试假绿；`subprocess` 若子模块隔离绑定将致 6 处属性面 patch 失效，须全量活体复验（决策 2）；
- ⚠️ 四既有子模块再导出面（format 9 符号等）若在门面漏列将致未知消费面断链，须头部导入清单逐行核对；
- ⚠️ GitHub PR 域涉真实分支推送与 PR 创建外部副作用，逐字搬移中任何调用次序改动均扩大 blast radius，须结构性调用点清点。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 形态先例）
- ADR-135：cmd_check 拆分（字符串 patch 经门面解析保全先例）
- ADR-127：semantic_checker 拆分（既有子模块零触碰先例）
- ADR-102：300 行生效口径、基线不新增条目

## 验证

- 整合实测（382 行，原 21 函数含 `main`）：
  - 门面 `tools/scripts/audit_to_pr.py` 103 行，零函数体，保留四既有子模块再导出面与模块名 `subprocess`；
  - `_audit_to_pr_core.py` 148 行 5 函数（`run_governance_audit`、`_process_audit_line`、`parse_audit_output`、`format_pr_report`、`format_audit_results_json`）；
  - `_audit_to_pr_pr.py` 139 行 9 函数（GitHub PR 域：`_check_git_repo`、`_check_gh_cli`、`_get_current_branch`、`_create_temp_branch`、`_push_branch`、`_create_pr_with_body`、`_write_body_to_tempfile`、`_resolve_head_branch`、`create_github_pr`）；
  - `_audit_to_pr_main.py` 107 行 7 函数（`_handle_stdin_mode`、`_run_audit_and_generate_report`、`_handle_output`、`_handle_create_pr`、`_handle_stdout_output`、`_run_audit_workflow`、`main`）；
  - `_audit_to_pr_resolver.py` 29 行：`_resolve_attr` 解析器；
  - 四既有子模块 `_audit_to_pr_cli`/`_audit_to_pr_counts`/`_audit_to_pr_format`/`_audit_to_pr_parse` 零触碰，`git diff` 为空；HEAD 符号集合核对：21 函数零缺失；
- 替身面复核（U138-2 关闭）：全仓实测分布修正起草口径：`tests/test_audit_to_pr_pr.py` 内字符串 patch 共 16 处（四函数 14 处：`run_governance_audit` 4、`parse_audit_output` 4、`format_pr_report` 4、`create_github_pr` 2，另 `audit_to_pr.subprocess` 属性面 2 处与文件直调 6 次）。活体：门面 `run_governance_audit` 替身同一性成立，`subprocess` 模块名留门面供属性面替换同一对象；工作流编排调用点经门面当前属性解析，未改为子模块直引；定向 `tests/test_audit_to_pr_pr.py` 计入联合复验（见下）全绿，14 处函数面与属性面 patch 均命中真实调用点；
- 计划命令复跑（U138-3 关闭）：门面加子模块 `ruff format` 先行，`ruff check`、`ruff format --check`、`mypy` 均零问题；定向 `tests/test_audit_to_pr_pr.py` 计入六文件族联合复验 190 例全绿；`python -m tools.scripts.audit_to_pr --help` `rc=0`；
- 基线（U138-4 关闭）：`tools/scripts/audit_to_pr.py` 的 `structure:文件超过 N 行` 1 条随拆分删除，无新登记；全波基线 37/25 降至 30/19（基线文件 7 条 structure 条目删除，零新增）；
- 四既有子模块再导出面（format 9 符号等）门面逐行核对保留；
- 远程 CI 以推送后新 run 结果为准。

残余未决：U138-1 至 U138-4 全部关闭（非阻塞）。
