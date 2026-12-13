# ADR-139: rule_registry 拆分（16 函数含 main 按注册表存储/磁盘缓存/命令切分、替身面 3 处、附带基线函数级 1 条）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/rule_registry.py`（原 377 行，16 函数含 `main`，附带基线两类存量）拆为门面与域子模块；门面保留 16 函数对外形态。子模块最终行数与逐文件归属、附带存量处置以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时盘点（以拆分前 377 行版本为准）：16 个顶层函数——存储簇 `init_registry`（11 行）、`_registry_dir`/`_packs_dir`/`_registry_file`（各 3 行）、`_load_registry`（13 行）、`_save_registry`（5 行）；磁盘缓存簇 `_load_disk_cache`（15 行）、`_save_disk_cache`（7 行）；命令簇 `cmd_init`、`cmd_list`（15 行）、`cmd_publish`（44 行）、`cmd_install`（41 行）、`cmd_search`（21 行）、`cmd_info`（23 行）、`cmd_remove`（16 行）；入口 `main`（56 行，含子命令分发）。文件头部经 `_bootstrap` 引导后自 `._common` 导入 `file_hash`/`handle_error`（`noqa: E402` 面）。

消费面核查（落盘前实测）：

- 替身面结论（本文件关键事实）：替身面共 3 处——`tests/test_rule_registry.py:33-34` 以 `monkeypatch.setattr("tools.scripts.rule_registry._registry_dir", lambda: tmp_path)` 与同形 `_packs_dir` 两处改写门面路径函数，`init_registry`/`cmd_*` 的目录解析须经门面当前属性读取这两函数方能命中替身；另 `:290` 以 `@patch("tools.scripts.rule_registry.handle_error")` 1 处打门面再导出名。拆分后三名均须经门面属性被真实调用点解析，禁止子模块以导入绑定固化；
- 附带存量：基线函数级 1 条对应 `main` 56 行（函数超限），另文件级 1 条随拆分删除；函数级存量随 `main` 迁移的最终处置（迁移显形或随入口切分消解）以整合实测为准，新代码不进存量（登记未决项 U139-3）；
- 域划分（以拆分前函数面为准）：存储域（`_registry_dir`/`_packs_dir`/`_registry_file`/`_load_registry`/`_save_registry`/`init_registry`）、缓存域（`_load_disk_cache`/`_save_disk_cache`）、命令域（七个 `cmd_*`）、入口域（`main`）；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行，逐文件目标 ≤300 行。

窗口前提（本窗六拆统一援引）：生效上限 300 行；各文件 `structure` 基线随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。此前波六、波七 ADR-128~135 已收敛 8 文件、基线降至 37/25，本波为清存量最后六个超 300 行文件之一。

## 决策

1. **门面留注册表对外形态**：`rule_registry.py` 重写为门面，保留原 docstring、用法要旨与 `_bootstrap` 引导形态，自子模块显式再导出 16 函数及 `file_hash`/`handle_error` 再导出面，并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。既有导入面与函数签名逐字不变；
2. **替身面保全（本文件硬约束）**：3 处替身所指 `_registry_dir`/`_packs_dir`/`handle_error` 在拆分后必须仍经门面当前属性被存储域与命令域真实调用点解析；存储域内部互调（`_registry_file` 调 `_registry_dir`、`init_registry` 调二者）须经门面解析路径读取，不得固化为子模块导入绑定值（沿 ADR-103/110/135 门面解析通则）；
3. **按域逐字迁入子模块**：存储域、缓存域、命令域、入口域按域逐字迁入子模块，函数体零改动，仅每子模块头文件按实测全局引用补齐导入；`main` 的子命令分发表组装形态逐字保全；各域落点与最终行数以整合实测为准，本 ADR 不预断（登记未决项 U139-1）；
4. **基线与迁移脚本**：删除文件级 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；函数级存量 1 条（`main` 56 行）的最终对应与登记方式以整合实测为准（登记未决项 U139-3）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（16 函数等于门面与子模块集合）与定向测试证明（登记未决项 U139-2）。

## 后果

- ✅ 377 行单文件收敛为门面加域子模块，规则包注册表消费面零改动；
- ⚠️ `_registry_dir`/`_packs_dir` 若改为子模块直引将致 `monkeypatch.setattr` 两处静默失效、测试落到真实用户目录，危害高于一般假绿，须重点活体复验（决策 2）；
- ⚠️ `handle_error` 为跨模块共用真源（`._common`），误复制将生双真源；
- ⚠️ `main` 56 行为函数级附带存量：切分时若把分发逻辑拆散到多文件须逐字保全子命令形态，最终条目对应待实测。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 形态先例）
- ADR-135：cmd_check 拆分（字符串 patch/setattr 面经门面解析保全先例）
- ADR-128：phase_runner 拆分（附带函数级存量随迁移显形并登记先例）
- ADR-102：300 行生效口径、基线不新增条目

## 验证

- 整合实测（377 行，原 16 函数含 `main`）：
  - 门面 `tools/scripts/rule_registry.py` 57 行，零函数体，保留 `_bootstrap` 引导形态与 `file_hash`/`handle_error` 再导出面；
  - `_rule_registry_storage.py` 85 行 8 函数（存储与缓存域：`_registry_dir`、`_packs_dir`、`_registry_file`、`_load_registry`、`_save_registry`、`_load_disk_cache`、`_save_disk_cache`、`init_registry`）；
  - `_rule_registry_cmds.py` 196 行 7 函数（`cmd_init`、`cmd_list`、`cmd_publish`、`cmd_install`、`cmd_search`、`cmd_info`、`cmd_remove`）；
  - `_rule_registry_cli.py` 87 行（`_build_parser`、`main`）：`main` 经 `_resolve_attr` 读门面上 `_check_with_cache` 同规范解析 `handle_error`，七子命令 `func` 经门面解析同名符号；
  - `_rule_registry_resolver.py` 25 行：`_resolve_attr` 解析器；
  - HEAD 符号集合核对：16 函数零缺失；
- 替身面复核（U139-2 关闭）：3 处替身活体命中——两处 `monkeypatch.setattr` 路径重定向：临时目录替身上 `_registry_file` 与 `_packs_dir` 稳定命中；`handle_error` patch 经 `main` 活属性解析命中。端口面与真实落盘零触达（临时目录验证）；
- 附带函数级存量处置（U139-3 关闭）：`main` 56 行由新增 `_build_parser` 切分消解（参数构建逐字抽出，原 `main` 仅留解析与分发），函数级 1 条与文件级 1 条均随拆分删除，无新登记，随基线全量刷新自然收敛；未选迁移显形登记口径，与 ADR-128 先例分立；
- 计划命令复跑（U139-4 关闭）：门面加子模块 `ruff format` 先行，`ruff check`、`ruff format --check`、`mypy` 均零问题；定向 `tests/test_rule_registry.py` 计入六文件族联合复验 190 例全绿；`python -m tools.scripts.rule_registry --help` `rc=0`。整合中曾检出 `_rule_registry_cli._build_parser` 函数体缩进多一层四空格致导入崩溃，主会话逐行去缩进修复并以导入与联合定向复验绿灯定案（过程留痕）；
- 基线：`tools/scripts/rule_registry.py` 的 `structure:文件超过 N 行` 与 `structure:函数超过 N 行` 各 1 条随拆分删除，零新增；全波基线 37/25 降至 30/19（基线文件 7 条 structure 条目删除）；
- 远程 CI 以推送后新 run 结果为准。

残余未决：U139-1 至 U139-4 全部关闭（非阻塞）。
