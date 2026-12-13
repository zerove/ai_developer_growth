# ADR-118: adg_cli/detect 拆分（20 函数按检测域切分、_load_yaml 硬契约门面保全、detect_language 替身经门面解析）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/adg_cli/detect.py`（497 行，20 个顶层函数）拆为门面与域子模块。门面保留三组模块常量（`CONFIG_MARKERS`、`FRAMEWORK_SIGNATURES`、`_RULE_SECTIONS`）与对外全量再导出，`_load_yaml` 的对外路径与失败语义不变。子模块最终行数与逐函数归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核：`detect.py` 497 行，20 个顶层函数（无类），自 `detect_language`（57-80 行）至 `_process_section_content`（475-497 行）。按职责分三簇：语言检测簇（`detect_language`、`_check_config_markers`、`_count_extension_languages`、`_detect_language_from_file`）、框架检测簇（`_detect_framework` 与六个按生态分派的 `_detect_framework_from_*` 辅助）、YAML 与规则解析簇（`_load_yaml`、`_simple_yaml_parse`、`_finalize_rule`、`_process_line`、`_process_top_level_key`、`_handle_skip_patterns_line`、`_handle_kv_section_line`、`_apply_rule_field`、`_process_section_content`）。模块头导入 `_common.EXTENSION_MAP`、`_common.detect_language`（别名 `_common_detect_language`）、`adg_cli._paths.MAX_FILES` 与 `is_skipped_dir`。

消费面与替身面核查（落盘前实测）：

- `_load_yaml` 硬契约：`adg_cli/rules.py:6` 顶层导入本名，`_config_loader.py:77` 于函数体内注释明示解析仍走 `adg_cli.detect._load_yaml` 一条链，测试自本模块导入 `_load_yaml` 与 `_simple_yaml_parse`。其失败语义为三分支：PyYAML 可用时 `yaml.safe_load` 或空字典，缺失时回退 `_simple_yaml_parse`，`OSError`/`UnicodeDecodeError`/`ValueError`/`yaml.YAMLError` 等解析异常时返空字典。拆分不得改路径、不得改三分支。
- `detect_language` 替身：`tests/test_adg_cli_v2_commands.py:81` 与 109 行以字符串 patch 替换 `tools.scripts.adg_cli.detect.detect_language`。源码消费方 `_check_collect.py:16`、`commands/cmd/_shared.py:27` 与 `check.py:97-98` 均以顶层导入绑定本名再导出或直用，替身到达性须按门面解析通则在整合时逐点复核（见决策 3）。
- 直接导入面：`_detect_language_from_file` 被 `_check_collect`、`_shared`、`fix.py:8` 三处顶层导入。`_simple_yaml_parse` 被 `test_property_chaos.py:11` 与 `test_rules_liveness.py:29` 两处测试直引。
- 懒加载登记待核：`adg_cli/__init__.py` 的 `_LAZY_GROUPS` 于 `detect` 组登记五符号（`_detect_framework`、`_detect_language_from_file`、`_load_yaml`、`_simple_yaml_parse`、`detect_language`，40-46 行），经 PEP 562 懒加载再导出。登记指向门面路径，拆分后该组解析、缓存与首次访问语义须整合实测并回填核查结论，本 ADR 不预断结论。

窗口前提：行数阈值口径以 ADR-102 纠偏为准，生效文件上限 300 行，逐文件目标 ≤300 行，原文件基线 1 条 `structure` 存量随拆分删除且禁新增存量（ADR-102 决策 2）。patch 面通则沿 ADR-103/110 门面解析先例。逐字搬移等价性以符号集合核对加定向测试证明。

## 决策

1. **三域逐字切分**：按上述三簇逐字迁入子模块，函数体、docstring 与常量引用零改动，仅子模块头文件按实测全局引用补齐导入。`detect.py` 重写为门面，自子模块显式再导出 20 函数与三组常量，并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103 门面形态）。三处源码导入点与两处测试直引的导入面逐字不变，`check.py` 的两名再导出路径不变。
2. **`_load_yaml` 硬契约逐字保全**：`_load_yaml` 的三分支失败语义与回退链（至 `_simple_yaml_parse`）整段不变。真源落子模块时门面仍以 `detect._load_yaml` 路径对外可达，`rules.py` 顶层导入与 `_config_loader.py` 函数内导入零改动。`_simple_yaml_parse` 与解析簇辅助随同一子模块迁移，不得拆散回退链两侧。
3. **`detect_language` 替身经门面解析**：簇内对 `detect_language` 的相互调用（若有）与源码消费方的替身到达性一律按 ADR-103/110 门面解析通则处理，运行期读取门面当前属性。已以顶层导入绑定本名的消费方若不经门面读取，其替身到达结论待整合逐点核查回填，本 ADR 不预断。
4. **懒加载登记待核关闭**：整合时实测 `_LAZY_GROUPS` 的 `detect` 组五符号经门面懒加载首次访问即解析、二次访问命中缓存、且与直引同一对象，回填结论至本节未决项。登记文本本身指向门面模块路径，预期不改，但以整合实测为准。
5. **基线与迁移脚本**：删除本文件 1 条 `structure` 条目，子模块新增存量为零（沿 ADR-102 决策 2）。一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原 20 函数与三组常量）与定向测试证明（沿 ADR-103 决策 5）。

## 后果

- ✅ 497 行单文件收敛为门面加三域子模块，五处源码导入点与 `_LAZY_GROUPS` 登记文本零改动。
- ⚠️ `detect_language` 替身的两处断言位于命令路径测试，消费方绑定形态各异，到达性未逐点核查关闭前不得宣称该面已保全（决策 3）。
- ⚠️ `_load_yaml` 为多消费方硬契约，回退链三分支任一漂移将静默改变规则装载口径，须以 `test_adg_cli_v2` 的 YAML 分支用例复验（决策 2）。
- ⚠️ 懒加载组登记与门面再导出并存，新增对外符号须同步登记 `_LAZY_GROUPS`，否则包级首次访问将解析失败（决策 4）。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（patch 面经门面解析通则）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-111：adg_cli/check 拆分（同包门面再导出与懒加载登记先例）
- ADR-099：exception_manager 拆分（门面 `__all__` 形态）

## 验证

- 整合复验（2026-12-13，协调者独立复跑）：门面 115 行、`_detect_language.py` 145 行、`_detect_frameworks.py` 190 行、`_detect_yaml.py` 252 行、`_detect_resolver.py` 52 行，全部 ≤300 行。计划六测试文件 138 passed 并入四路合并 276 passed（车道自报合并 303 passed 含额外联动文件）；`ruff check`/`format --check`/`mypy` 五文件与五检查全绿。逐函数归属：语言域实现 `_detect_language_impl` 加转发分发器 `detect_language` 及三辅助；框架域实现 `_detect_framework_impl` 加转发分发器 `_detect_framework` 及六子探测；YAML 域九函数与 `_RULE_SECTIONS`，回退链同域不拆散。硬契约活体关闭：`_load_yaml` 在门面/子模块/`rules.py`/`_config_loader.py` 间同一对象，今有 YAML（`{a: 1}`）、缺失文件返空字典、简易解析回退三分支正常。替身结论（修正草稿预断）：`patch` 门面 `detect_language` 经转发分发器在调用时读取门面当前属性到达 `_check_collect` 与 `_shared` 两路绑定（原代码实测不到达属潜伏失效，本次一并修复）；框架子探测经门面解析可达。`_LAZY_GROUPS` 五符号首次访问即解析、二次访问同对象且与直引同一（关）；初版子模块名与 `_detect_framework` 同名曾碰撞包属性致懒路径拿到模块对象（15 测试红），改名 `_detect_frameworks.py` 修复，登记文本零改动。`_common_detect_language` 别名与 `MAX_FILES`/`is_skipped_dir` 随域归属子模块头（关）。`_detect_resolver` 跨域视图兜底仅在直接导入子模块且门面缺席时触发，属解析器既有通则内防御，终裁判读保留。
- 基线：本文件 1 条 `structure` 存量已随拆分删除，子模块零新增存量；全波 `quality-gate --full` 431 通过 0 失败，`baseline recompute` 44 条/33 文件（48/37→44/33）。
- 远程 CI 以推送后新 run 结果为准。

未决项登记（整合后更新）：三处绑定替身到达已逐点活体验（关）；惰加载解析与缓存语义已实测（关）；别名与路径助手归属已回填（关）；行数与归属已实测（关）；基线已删并复算一致（关）。本 ADR 验证完成，终裁以远程 CI 为准。
