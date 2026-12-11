# ADR-095: 配置加载单源，`_config_loader` 联合合并为真源

**状态**: 接受
**日期**: 2026-12-11
**影响范围**: `tools/scripts/_config_loader.py`（新建真源）、`tools/scripts/adg_cli/core.py`、`tools/scripts/rules_engine/rule_loader.py`、`tools/scripts/rules_loader/loader.py`（均改薄委托）

## 背景

优化方案 P1 第 6 项记录「配置双源：`.adg/rules.yml` 与 `tools/scripts/rules/` 二选一，`app_config` 为唯一运行时源」。2026-12-11 实测盘点后，记录的两半均需订正：

1. **`tools/scripts/rules/` 不存在**（实测 `ls` 无此目录）。规则类配置只有一处文件源：`.adg/rules.yml`（157 行，`custom_rules`/`severity_overrides` 等段）与 `~/.config/adg/rules.yml` 全局层；`.jcode/rules/` 仅 1 个 11 行 JSON（`adaptive_ai_slop_guard`，独立守卫配置，不在加载链内）；
2. **「双源」真实形态是同文件的两套加载实现**：`adg_cli/core.load_project_config`（`commands/cmd_check.py` + `commands/cmd/_shared.py` + LSP 面调用，三段合并：`custom_rules` 列表拼接、`skip_patterns` 列表拼接、`severity_overrides`/`framework_hints` 字典更新、未知键直通）与 `rules_engine/rule_loader.load_custom_rules`（经 `rules_loader/loader` 与 `validators/pipeline` 两处已有委托转发至此，`check_anti_patterns` 调用，两段合并：仅 `custom_rules` 列表拼接，其余键 `custom` 整体覆盖）；
3. **两套合并语义对同一文件结果不同**：同一 `rules.yml` 经 CLI 路径与经引擎路径合并后，`skip_patterns`/`severity_overrides` 内容取决于走哪条链——这是真分叉而非纯重复；
4. **解析层已基本收口**：`detect._load_yaml`（PyYAML 优先、失败回退手写 `_simple_yaml_parse`）是 `core` 的唯一解析入口；`rule_loader` 走 `_common.load_yaml`（ADR-092 收窄，失败返回 `{}`）。两条解析链均已存在且 ADR-092 已裁定 `_common` 为 YAML 加载真源（fail-soft 形状），本项不再动解析层；
5. **`app_config` 不是规则配置源**：它管运行时设置面（`pyproject.toml [tool.adg]` + `.adg/config.yml` + 环境变量，唯一代码读者 `ai_context_manager` 读 LLM 设置）。它与 `rules.yml` 是两个不同配置面，不构成双源关系。

## 决策

1. **新建 `tools/scripts/_config_loader.py` 为项目配置加载真源**：提供 `load_project_config(dirpath)` 与 `merge_project_configs(base, override)`；`merge` 采用**联合语义**——`custom_rules` 列表拼接、`skip_patterns` 列表拼接、`severity_overrides`/`framework_hints` 字典更新、未知键后段覆盖（即现有 `core._merge_config` 语义）；
2. **三处旧名薄委托、签名与公开面不变**：`adg_cli/core.load_project_config`、`rules_engine/rule_loader.load_custom_rules`（含其 518 行处的文档与调用面）、`rules_loader/loader.load_project_config` 均改为委托 `_config_loader`；`rules_engine/rule_loader` 的 domain 规则子系统（`_find_active_domains`/`load_domain_rules`）不在本项范围；
3. **引擎路径的语义变更是预期结果**：`load_custom_rules` 此前仅拼接 `custom_rules`、其余键整体覆盖；收口后 `skip_patterns` 改为拼接、`severity_overrides` 改为字典更新。若某下游依赖「项目段整体替换全局段」的旧行为，属被本次裁定废止的语义，测试红灯应先核对是否锁定了旧分叉；
4. **解析层不动**：真源内仍走 `_load_yaml` 一条链（PyYAML 优先、手写回退），`_common.load_yaml` 的 fail-soft 形状保留在规则文档面；
5. **一次一条路径**：`_config_loader` 真源 → 三处薄委托 → 定向测试（`test_adg_coverage_extra_ops`、`test_rules_liveness`、`test_adg_cli_v2`、`test_property_chaos`）+ 全量质量门禁后推送。

## 后果

- ✅ 同一 `rules.yml` 经 CLI 与引擎两条链合并结果一致，分叉消除；
- ✅ 配置合并规则单源，新增配置段只需改 `_config_loader.merge_project_configs`；
- ⚠️ 引擎路径 `skip_patterns` 由「整体覆盖」变「拼接」、`severity_overrides` 由整体覆盖变增量更新——全局段的跳过模式将穿透到项目段，这是联合语义的明示取舍，若不可接受应另立裁定回退为替换语义；
- ⚠️ `_paths`（adg_cli）与 `_config_loader` 的依赖方向需保持单向：`core → _config_loader`、`rule_loader → _config_loader`，不得反向 import 以免成环；
- ⚠️ `app_config` 运行时设置面与本项无关，P1 第 6 项原记录中「`app_config` 为唯一运行时源」半句就此关闭（订正为：两个配置面各管其一，无双源）。
