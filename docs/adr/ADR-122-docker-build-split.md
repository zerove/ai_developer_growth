# ADR-122: docker_build 拆分（19 函数按配置/执行/流程三域切分、run_cmd 字符串 patch 经门面解析）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/docker_build.py`（原 410 行，19 函数无类）拆为门面与域子模块；门面保留全部 19 函数再导出形态与 `main` 入口，函数按配置常量、命令执行、构建流程三域迁入子模块。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核（以拆分前 410 行版本为准）：19 个顶层函数、无类——命令执行簇 `run_cmd`（58 行）、`get_git_sha`（80 行）、`get_git_tag`（86 行）、`_build_tag_list`（92 行）、`build_image`（100 行）、`generate_sbom`（132 行）、`sign_image`（148 行）、`verify_signature`（156 行）；参数与组件簇 `_parse_build_args`（168 行）、`_select_components`（191 行）、`_filter_components`（207 行）、`_print_unknown_components`（219 行）、`_collect_extra_tags`（231 行）；流程簇 `_print_build_header`（241 行）、`_preflight_checks`（255 行）、`_build_all_components`（293 行）、`_build_single_component`（320 行）、`_print_summary`（367 行）、`main`（387 行）。上游簇函数内部普遍调用 `run_cmd`（如 `get_git_tag`、`build_image`、`generate_sbom`、`sign_image`、`verify_signature`、`_preflight_checks` 等）。

消费面核查（落盘前实测）：

- 硬约束 patch 面：`tests/test_docker_build.py` 对门面 `run_cmd` 共 13 处字符串 patch（含 `monkeypatch.setattr("tools.scripts.docker_build.run_cmd", ...)` 5 处与 `patch("tools.scripts.docker_build.run_cmd", ...)` 8 处，整合复验时实测纠正起草口径，行号 64/93/109/124/140/147/152/158/190/202/216/230/356 等），全部指向门面模块命名空间的 `run_cmd`；另对 `sys.argv` 的 patch（304 行）与直调 `run_cmd` 真实路径用例（47/51/55 行）并存；
- 测试直引面：`tests/test_docker_build.py:36` 自门面批量导入 19 函数中用例所需符号；拆分后导入面必须逐字不变且上述字符串 patch 仍须作用于真实调用路径（决策 2）；
- 源码消费方：起草时粗扫未见其他源码文件导入本模块（`tools/scripts/release.py` 的同名 `run_cmd` 为独立实现，不在本 ADR 范围）；入口为命令行直接运行本文件 `main`，整合时须顺带复核入口脚本引用（登记未决项 U122-2）；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），逐文件目标 ≤300 行；本文件基线 1 条 `structure` 存量随拆分删除，新代码不进存量。

窗口前提（本窗四拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析（被替换名一律经门面当前属性解析，不得直引子模块全局）；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。

## 决策

1. **三域逐字切分**：配置常量域（模块常量 `PROJECT`/`COMPONENTS`/`DEFAULT_PLATFORMS`/`REGISTRY` 等，以整合实测清单为准）、命令执行域（`run_cmd`/`get_git_sha`/`get_git_tag`/`_build_tag_list`/`build_image`/`generate_sbom`/`sign_image`/`verify_signature`）、参数流程域（`_parse_build_args`/`_select_components`/`_filter_components`/`_print_unknown_components`/`_collect_extra_tags`/`_print_build_header`/`_preflight_checks`/`_build_all_components`/`_build_single_component`/`_print_summary`/`main`）按域逐字迁入子模块，函数体零改动，仅每子模块头文件按实测全局引用补齐导入；`docker_build.py` 重写为门面，自子模块显式再导出 19 函数并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）；`main` 经门面入口可达，命令行直接运行门面文件语义不变；
2. **`run_cmd` 字符串 patch 硬约束（经门面解析）**：13 处字符串替身（整合复验实测：``patch`` 8 处加 ``monkeypatch.setattr`` 5 处）指向 `tools.scripts.docker_build.run_cmd`；拆分后所有调用 `run_cmd` 的上游函数，无论落入哪个子模块，其调用点必须经门面当前属性解析（`_resolve("run_cmd")` 或等价真源读取门面当前属性，同 ADR-103 决策 2、ADR-110 决策 1），不得直引子模块全局 `run_cmd`，否则替身静默失效而测试假绿。该面须以 `tests/test_docker_build.py` 全文件复验，未复验前不得宣称保全（登记未决项 U122-1）；
3. **常量单源**：配置常量只在子模块定一处真源，门面再导出、其余子模块自真源导入，禁止多文件复制常量致漂移；逐文件归属以整合实测回填；
4. **基线与迁移脚本**：删除本文件 1 条 `structure` 条目，子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原 19 函数）与定向测试证明。

## 后果

- ✅ 410 行单文件收敛为门面加三域子模块，导入面与命令行入口逐字保全；
- ⚠️ `run_cmd` 13 处字符串 patch 为本文件最高风险面：任一子模块直引全局即静默失效，须全文件复验（决策 2）；
- ⚠️ `release.py` 同名 `run_cmd` 易混淆，整合回填须指明真源路径，禁误伤其独立实现；
- ⚠️ 常量多文件复制风险：须单源定点（决策 3）。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面解析通则先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）

## 验证

- 整合复验（2026-12-13，协调者独立复跑）：门面 141 行（`run_cmd` 与 `main` 本体留门面）、`_docker_build_config.py` 35 行（`REPO_ROOT`/`REGISTRY`/`PROJECT`/`DEFAULT_PLATFORMS`/`COMPONENTS`/`_SBOM_FAILURE` 单真源）、`_docker_build_execution.py` 97 行（七执行函数）、`_docker_build_cli.py` 82 行（五参数函数）、`_docker_build_flow.py` 158 行（五流程函数）、`_docker_build_resolver.py` 60 行，全部 ≤300 行；既有 `_docker_build_helpers.py`（65 行）零触碰。函数体逐字搬移，仅跨域 `run_cmd(...)` 调用点改经解析器按门面模块对象实时读属性。
- ``run_cmd`` 替身到达结论：实测枚举 ``tests/test_docker_build.py`` 对 ``tools.scripts.docker_build.run_cmd`` 共 **13 处**（`patch` 8 处加 ``monkeypatch.setattr`` 5 处；本 ADR 起草时“14 处”口径有误，以实测 13 处为准）。活体冒烟双路确认替身到达：替换门面 ``run_cmd`` 后 ``generate_sbom`` 命中 ``syft`` 调用、``build_image``（非试运行）命中 ``docker buildx`` 调用，均返回成功；``-m --help`` 退出 0。`test_docker_build.py` 34 passed；门面 19 函数与常量导入面完整。
- 基线：本文件 1 条 `structure` 存量已随拆分删除，子模块零新增存量；`release.py` 同名 ``run_cmd`` 独立实现零触碰。
- 远程 CI 以推送后新 run 结果为准。

未决项登记（整合后更新）：U122-1 13 处字符串替身经门面解析复验通过（关，处数口径已纠正）；U122-2 入口 ``-m --help`` 复验通过、源码消费面复核无其他导入方（关）；U122-3 常量单源落 ``_docker_build_config.py`` 并回填（关）。三项全关，终裁以远程 CI 为准。
