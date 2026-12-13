# ADR-140: rule_author 拆分（8 函数含 main 按命令/规则详情/入口切分、字符串 patch 29 处以 _rules_dir 为主）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/rule_author.py`（原 350 行，8 函数含 `main`）拆为门面与域子模块；门面保留 8 函数对外形态与 `_rules_dir` 再导出面；既有 `_rule_author_helpers`/`_rule_author_validate` 两子模块零触碰。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时盘点（以拆分前 350 行版本为准）：8 个顶层函数——`cmd_init`（28 行）、`_get_rule_details`（27 行）、`_prompt_required_pair`（19 行）、`cmd_add_rule`（40 行）、`cmd_validate`（24 行）、`cmd_scaffold`（27 行）、`cmd_template`（14 行）、`main`（47 行，含子命令分发）。头部自 `._rule_author_validate` 导入 `_check_duplicate_id`/`_validate_pattern`，自 `._rule_author_helpers` 分行导入七辅助符号，自 `._common` 以 `handle_error` 与 `rules_dir as _rules_dir` 导入两名（后者带 `# noqa: E402`）。

消费面核查（落盘前实测）：

- 替身面结论（本文件关键事实）：字符串 patch 共 29 处以 `_rules_dir` 为主——`tests/test_rule_author.py` 13 处与 `tests/test_rule_author_v2.py` 16 处以 `@patch("tools.scripts.rule_author._rules_dir")` 或上下文管理器形式替换门面路径名（其余同名面为其内部参数/属性引用）；真实调用点为各 `cmd_*` 内对 `_rules_dir()` 的调用（init/add-rule/scaffold/template 等落点目录解析）。拆分后 `_rules_dir` 必须仍经门面当前属性被命令域真实调用点解析，且门面须保留 `_rules_dir` 名与 `._common.rules_dir` 同一对象，禁止子模块直调真源绕过门面；
- 域划分（以拆分前函数面为准）：命令域（`cmd_init`/`cmd_add_rule`/`cmd_validate`/`cmd_scaffold`/`cmd_template`）、详情交互域（`_get_rule_details`/`_prompt_required_pair`）、入口域（`main`）；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行，逐文件目标 ≤300 行；本文件 `structure` 存量（文件超过 N 行 1 条）随拆分删除。

窗口前提（本窗六拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。此前波六、波七 ADR-128~135 已收敛 8 文件、基线降至 37/25，本波为清存量最后六个超 300 行文件之一。

## 决策

1. **门面留规则创作对外形态**：`rule_author.py` 重写为门面，保留原 docstring 与用法要旨，自子模块显式再导出 8 函数及既有再导出面（`_rules_dir`/`handle_error` 与两既有子模块导入符号），并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。既有导入面与函数签名逐字不变；
2. **字符串 patch 面保全（本文件硬约束）**：29 处以 `_rules_dir` 为主的字符串 patch 拆分后必须仍经门面当前属性命中真实调用点；命令域的 `_rules_dir()` 调用须经门面解析或等价门面属性读取路径，不得在子模块直引 `._common.rules_dir` 真源（沿 ADR-103/110/135 门面解析通则）；
3. **按域逐字迁入子模块并守既有两子模块零触碰**：命令域、详情交互域、入口域按域逐字迁入新子模块，函数体零改动，仅头文件按实测补齐对 `_rule_author_helpers`/`_rule_author_validate` 的导入；两既有子模块内容与被导入路径全部不变，禁止把其符号迁入新子模块（登记未决项 U140-1）；
4. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（8 函数等于门面与子模块集合）与定向测试证明（登记未决项 U140-2）。

## 后果

- ✅ 350 行单文件收敛为门面加域子模块，规则创作 CLI 消费面零改动；
- ⚠️ `_rules_dir` 若改为子模块直引真源将致 29 处 patch 静默失效、测试落到真实规则目录，须全量活体复验（决策 2）；
- ⚠️ `_rules_dir` 别名面（`rules_dir as _rules_dir`）若遗漏将致 patch 目标名不存在直接报错，须同行保全；
- ⚠️ 交互簇（`_get_rule_details`/`_prompt_required_pair`）涉 stdin 提示，与命令域跨域调用，落点错误将致交互顺序漂移。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 形态先例）
- ADR-135：cmd_check 拆分（字符串 patch 经门面解析保全先例）
- ADR-127：semantic_checker 拆分（既有子模块零触碰先例）
- ADR-102：300 行生效口径、基线不新增条目

## 验证

- 整合实测（350 行，原 8 函数含 `main`，47 行）：
  - 门面 `tools/scripts/rule_author.py` 121 行，保留 `main`（含原解析与 `commands` 分发表）、`_rules_dir` 活名与两既有子模块再导出面；
  - `_rule_author_scaffold.py` 208 行 8 定义：命令域（`cmd_init`、`cmd_add_rule`、`cmd_validate`、`cmd_scaffold`、`cmd_template`）与交互转发（`_resolve_rules_dir`、`_get_rule_details`、`_prompt_required_pair`）；
  - `_rule_author_details.py` 38 行：`_get_rule_details` 真源（经门面活属性转发保替身面）；
  - `_rule_author_templates.py` 63 行：纯常量（`TEMPLATES`、`SEVERITY_LEVELS`、`CATEGORY_TYPES`），零函数；
  - 两既有子模块 `_rule_author_helpers`/`_rule_author_validate` 零触碰，`git diff` 为空；HEAD 符号集合核对：8 函数零缺失；
- 替身面复核（U140-2 关闭）：29 处 `_rules_dir` 字符串 patch（`tests/test_rule_author.py` 13 处与 `tests/test_rule_author_v2.py` 16 处，起草口径全仓实测为 29）经门面活属性命中：主会话以 `patch("tools.scripts.rule_author._rules_dir")` 活测确认 `_resolve_rules_dir()` 返回替身路径，调用点在 `_rule_author_scaffold` 经门面模块读取当前绑定（原直调 `_common.rules_dir` 已改为门面解析）；门面 `_rules_dir` 与 `._common.rules_dir` 同一对象；
- 计划命令复跑（U140-3 关闭）：门面加子模块 `ruff format` 先行，`ruff check`、`ruff format --check`、`mypy` 均零问题；定向 `tests/test_rule_author_v2.py` 34 例与六文件族联合复验 190 例全绿，其中相对波八起草期新增 `test_rule_author.py` 复跑亦绿；`python -m tools.scripts.rule_author --help` `rc=0`；
- 基线（U140-4 关闭）：`tools/scripts/rule_author.py` 的 `structure:文件超过 N 行` 1 条随拆分删除，无新登记；全波基线 37/25 降至 30/19（基线文件 7 条 structure 条目删除，零新增）；
- 远程 CI 以推送后新 run 结果为准。

残余未决：U140-1 至 U140-4 全部关闭（非阻塞）。
