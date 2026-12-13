# ADR-137: release 拆分（17 函数含 main 按版本/提交解析/变更日志/命令/入口切分、cmd_version 替身面经门面保全）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/release.py`（原 388 行，17 函数含 `main`）拆为门面与域子模块；门面保留 17 函数对外形态与命令分发表；既有 `tools/scripts/_release_semver.py` 零触碰。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时盘点（以拆分前 388 行版本为准）：17 个顶层函数——`run_cmd`、`get_current_version`、`bump_version`、`get_git_log`、`parse_conventional_commit`、`group_commits_by_type`、`generate_changelog_entry`、`update_changelog`、`update_version_files`、`create_git_tag`、`push_git_tag`、`get_last_tag`、`cmd_version`、`cmd_bump`、`cmd_changelog`、`cmd_verify`、`main`（47 行，含子命令解析与 `handlers` 分发表）。头部自 `._release_semver` 导入 `parse_version`；模块常量 `REPO_ROOT`/`CHANGELOG_PATH`/`PYPROJECT_PATH`/`VERSION_FILE`/`COMMIT_TYPES`/`VERSION_TYPES` 六项。

消费面核查（落盘前实测）：

- 替身面结论（本文件关键事实）：字符串 patch 1 处打门面 `cmd_version`——`tests/test_release.py:325` 以 `patch("tools.scripts.release.cmd_version", return_value=0)` 替换门面名并断言被调；真实调用点为 `main` 内 `handlers` 分发表（`release.py:378` `"version": cmd_version`，该字典在 `main` 执行时按门面当前属性组装）；`tests/test_release.py:281` 另直调 `rel.cmd_version(SimpleNamespace())`。拆分后 `main` 的分发表必须继续经门面当前属性解析 `cmd_version`，禁止在子模块内以导入时绑定的直引组装分发表绕过门面；
- 域划分（以拆分前函数面为准）：版本域（`run_cmd`/`get_current_version`/`bump_version`/`get_last_tag`）、提交解析域（`get_git_log`/`parse_conventional_commit`/`group_commits_by_type`）、变更日志域（`generate_changelog_entry`/`update_changelog`/`update_version_files`）、标签域（`create_git_tag`/`push_git_tag`）、命令与入口域（`cmd_version`/`cmd_bump`/`cmd_changelog`/`cmd_verify`/`main`）；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行，逐文件目标 ≤300 行；本文件 `structure` 存量（文件超过 N 行 1 条）随拆分删除。

窗口前提（本窗六拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。此前波六、波七 ADR-128~135 已收敛 8 文件、基线降至 37/25，本波为清存量最后六个超 300 行文件之一。

## 决策

1. **门面留发布命令对外形态**：`release.py` 重写为门面，保留原 docstring 与用法要旨，自子模块显式再导出 17 函数，并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。既有导入面与函数签名逐字不变；
2. **替身面保全（本文件硬约束）**：1 处打门面 `cmd_version` 的字符串 patch 拆分后必须仍经门面当前属性命中真实调用点；`main` 的 `handlers` 分发表组装须读取门面属性（或经等价门面解析路径），不得在子模块以 `from ._release_cmds import cmd_version` 的导入绑定值固化分发表（沿 ADR-103/110/135 门面解析通则）；
3. **按域逐字迁入子模块**：版本域、提交解析域、变更日志域、标签域、命令与入口域按域逐字迁入子模块，函数体零改动，仅每子模块头文件按实测全局引用补齐导入；`main` 编排与子命令参数形态逐字保全；各域落点与最终行数以整合实测为准，本 ADR 不预断（登记未决项 U137-1）；
4. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（17 函数与 6 常量等于门面与子模块集合）与定向测试证明（登记未决项 U137-2）。

## 后果

- ✅ 388 行单文件收敛为门面加域子模块，发布脚本消费面零改动；
- ⚠️ `cmd_version` 若改为子模块直引固化分发表将致 1 处 patch 静默失效而测试假绿，须活体复验（决策 2）；
- ⚠️ `REPO_ROOT` 等路径常量派生自 `__file__`，子模块落点不同层级时须单源定点，禁止复制后指向不同仓库根；
- ⚠️ `_release_semver.parse_version` 为既有真源，误复制将生双真源漂移（决策 3 零触碰清单）。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 形态先例）
- ADR-135：cmd_check 拆分（字符串 patch 经门面解析、分发表/加载面保全先例）
- ADR-102：300 行生效口径、基线不新增条目

## 验证

- 整合实测（388 行，原 17 函数含 `main`）：
  - 门面 `tools/scripts/release.py` 76 行，零函数体，保留 `REPO_ROOT` 等 6 常量与再导出面；
  - `_release_core.py` 221 行：版本、提交解析、变更日志、标签域 12 函数（`run_cmd`、`get_current_version`、`bump_version`、`get_git_log`、`parse_conventional_commit`、`group_commits_by_type`、`generate_changelog_entry`、`update_changelog`、`update_version_files`、`create_git_tag`、`push_git_tag`、`get_last_tag`）；
  - `_release_cli.py` 167 行：命令与入口域 5 函数（`cmd_version`、`cmd_bump`、`cmd_changelog`、`cmd_verify`、`main`）；
  - `_release_resolver.py` 29 行：`_resolve_attr` 解析器（收敛 U137-1：命令与入口域合居一文件，未预断的五域切分按实测收敛为 core/cli 两域）；
  - 既有 `_release_semver.py` 零触碰，`git diff` 为空；HEAD 符号集合核对：17 函数零缺失，`parse_version` 真源不变；
- 替身面复核（U137-2 关闭）：`tests/test_release.py:325` 的 `patch("tools.scripts.release.cmd_version")` 经 `main` 的 `handlers` 分发表活体命中（狼道复验 32 例绿）；门面 `cmd_version.__module__` 为 `_release_cli`，分发逻辑经 `_resolve_attr` 读门面当前属性，未固化导入绑定；
- 计划命令复跑（U137-3 关闭）：门面加子模块 `ruff format` 先行，`ruff check`、`ruff format --check`、`mypy` 均零问题；定向 `tests/test_release.py` 32 例与六文件族联合复验 190 例全绿；`python -m tools.scripts.release --help` 与 `python tools/scripts/release.py --help` 均 `rc=0`；
- 基线（U137-4 关闭）：`tools/scripts/release.py` 的 `structure:文件超过 N 行` 1 条随拆分删除，无新登记；全波基线 37/25 降至 30/19（基线文件 7 条 structure 条目删除，零新增）；
- 路径常量单源：`REPO_ROOT` 等 6 常量留门面单一真源，子模块经门面解析读取，未复制派生导致仓库根漂移；
- 远程 CI 以推送后新 run 结果为准。

残余未决：U137-1 至 U137-4 全部关闭（非阻塞）。
