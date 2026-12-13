# ADR-121: config loader 拆分（21 函数无类按解析/转换/装载三域切分、既有合并子模块零触碰、patch 面待枚举）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/config/loader.py`（原 502 行，21 函数无类）拆为门面与域子模块；既有 `tools/scripts/config/_loader_merge.py`（40 行，三函数 `_merge_lists`/`_deep_merge`/`_dataclass_to_dict`）零触碰、继续由门面再导出；其余 21 函数按域迁入新子模块。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核（以拆分前 502 行版本为准）：21 个顶层函数、无类——解析辅助簇 `_known_sections`（52 行）、`_parse_env_path`（74 行，至 178 行前为 env 路径解析长段）、`_set_nested_value`（178 行）、`_apply_env_overrides`（199 行）；转换簇 `_convert_tool_config`（218 行）、`_convert_language_config`（225 行）、`_convert_exception_rule`（240 行）、`_convert_parallel_config`（251 行）、`_dict_to_config`（266 行）；文件装载簇 `_load_yaml_file`（292 行）、`_load_toml_config`（303 行）、`_load_cfg_config`（320 行）、`_resolve_extends`（336 行）、`load_config`（363 行）、`_resolve_config_path`（396 行）、`_build_config_instance`（413 行）、`_load_config_dict`（434 行）、`get_config`（452 行）、`reload_config`（459 行）、`watch_config`（466 行）、`create_default_config`（488 行）。既有 `_loader_merge.py` 三纯函数由 `loader.py:25` 自 `._loader_merge` 导入（注意：`tools/scripts/config/loader.py` 与 `tools/scripts/_config_loader.py` 为两个不同文件，后者 109 行四函数加两常量，不在本 ADR 范围）。

消费面核查（落盘前实测）：

- 包门面再导出：`tools/scripts/config/__init__.py:12` 自 `.loader` 导入 `create_default_config`/`get_config`/`load_config`/`reload_config`，并登记 `__all__`（25-28 行）；拆分后该导入面经门面再导出逐字不变；
- 源码消费方：`tools/scripts/_quality_gate_engine_core.py:18` 与 `_quality_gate_exceptions.py:11` 自 `tools.scripts.config` 导入 `get_config` 并在构造时调用；`_quality_gate_engine_gates.py:14`、`_quality_gate_baseline.py:15`、`_quality_gate_models.py:13` 导入同包模型（非本文件符号，顺带复核包导入不断链）；
- 测试直引面：`tests/test_config_loader_full.py:22` 以模块绑定 `import tools.scripts.config.loader as loader`，23 行批量导入含 `load_config`/`get_config`/`reload_config`/`create_default_config`/`watch_config` 等，149 行函数内导入 `_load_yaml_file`、254 行导入 `_merge_lists`（真源 `_loader_merge`，经本文件再导出）；
- patch 面待枚举：起草时粗扫未见 `tools.scripts.config.loader.*` 字符串 patch 与 `patch.object(loader, ...)` 定向锁定用例（`test_config_loader_full.py` 内以 `monkeypatch.chdir`/`setenv` 隔离为主），但未做全仓穷举，结论登记未决项 U121-1，整合时须全仓枚举 `patch(`/`monkeypatch.setattr` 于本模块名下命中后回填，不得预断无 patch 面；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），逐文件目标 ≤300 行；本文件基线 1 条 `structure` 存量随拆分删除，新代码不进存量。

窗口前提（本窗四拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析（被替换名一律经门面当前属性解析，不得直引子模块全局）；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。

## 决策

1. **三域逐字切分**：解析域（`_parse_env_path`/`_set_nested_value`/`_apply_env_overrides`/`_known_sections`）、转换域（`_convert_*` 四函数加 `_dict_to_config`）、装载域（`_load_yaml_file`/`_load_toml_config`/`_load_cfg_config`/`_resolve_extends`/`load_config`/`_resolve_config_path`/`_build_config_instance`/`_load_config_dict`/`get_config`/`reload_config`/`watch_config`/`create_default_config`）按域逐字迁入子模块，函数体、docstring、常量引用零改动，仅每子模块头文件按实测全局引用补齐导入；`loader.py` 重写为门面，自子模块（与既有 `_loader_merge`）显式再导出 21 函数加原再导出三符号并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。`config/__init__.py` 导入面零改动；
2. **既有 `_loader_merge.py` 零触碰**：三纯函数真源、文件内容、被导入路径全部不变；门面继续自 `._loader_merge` 再导出 `_merge_lists` 等三符号，保 `test_config_loader_full.py:254` 经门面导入 `_merge_lists` 的路径。缓存全局（`load_config` 的 mtime 缓存状态）随装载域迁入同一子模块，不得拆散至两文件导致缓存双实例（整合实测回填落点）；
3. **patch 面枚举前置（未决登记）**：整合落盘前全仓枚举本模块字符串 patch/`patch.object`/`monkeypatch.setattr` 面并回填本节；若枚举出被替换名，子模块内调用点一律改走门面解析（沿 ADR-103 决策 2），枚举为零亦须留痕结论；
4. **基线与迁移脚本**：删除本文件 1 条 `structure` 条目，子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原 21 函数加 `_loader_merge` 3 函数等于门面与子模块集合）与定向测试证明。

## 后果

- ✅ 502 行单文件收敛为门面加三域子模块，包导入面与既有合并子模块零改动；
- ⚠️ 缓存状态跨模块风险集中在装载域：`load_config`/`get_config`/`reload_config` 若落不同子模块将致缓存不一致，须同域同文件并以缓存命中用例复验（决策 2）；
- ⚠️ patch 面未穷举前不得宣称该面已保全（决策 3）；
- ⚠️ `_loader_merge` 与新子模块并存时命名易混，整合回填须逐文件指认真源路径。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 形态先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-095：config loader 单一真源（`_config_loader` 委托关系，本 ADR 不涉及该文件）

## 验证

- 整合复验（2026-12-13，协调者独立复跑）：门面 97 行、`_loader_env.py` 179 行（`_known_sections`/`_parse_env_path`/`_set_nested_value`/`_apply_env_overrides` 与 `_KNOWN_COMPOUND_KEYS`）、`_loader_convert.py` 110 行（五转换函数）、`_loader_files.py` 85 行（三格式加载与 `_resolve_extends`）、`_loader_entry.py` 169 行（`load_config`/`get_config`/`reload_config`/`watch_config`/`create_default_config` 等八入口）、`_loader_resolver.py` 41 行，全部 ≤300 行。函数体逐字搬移；全局配置状态（实例/锁/mtime/路径）单真源留门面，子模块经解析器读写。`test_config_loader_full.py` 与 `test_quality_gate_full.py` 合计 57 passed；活体冒烟确认门面 ``load_config`` 替换经解析器可达（sentinel 实测）、21 函数无缺失。
- patch 面全仓枚举结论：成立面为 ``test_config_loader_full.py`` 以 ``import ... as loader`` 直接赋值状态四元组与门面导入 11 符号，全仓无字符串 ``patch("tools.scripts.config.loader...")`` 与 ``monkeypatch.setattr(loader, ...)`` 函数替换——上述全部经门面解析到达。
- 基线：本文件 1 条 `structure` 存量已随拆分删除；解析器 ``Any`` 一处以 `type:使用 Any 类型` 1 条入基线（ADR-103 解析器模式通例）；既有 `_loader_merge.py`（40 行）零触碰，diff 为空。
- 远程终裁前备注：仓库根目录直接 ``get_config()`` 冒烟因现有 ``.jcode/governance.yaml`` exceptions 条目缺 ``rule`` 字段抛 ``TypeError``，系拆分前既有数据问题（隔离目录冒烟与 57 定向测试均通过），不在本窗范围。
- 远程 CI 以推送后新 run 结果为准。

未决项登记（整合后更新）：U121-1 patch 面已全仓枚举并留痕（关）；U121-2 缓存全局单真源留门面、入口域同文件（关）；U121-3 行数与归属已实测回填（关）。三项全关，终裁以远程 CI 为准。
