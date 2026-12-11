# ADR-094: 路径锚定唯一实现，`_paths` 为真源、旧名保留转发

**状态**: 接受
**日期**: 2026-12-11
**影响范围**: `tools/scripts/_paths.py`（真源）、`tools/scripts/_common.py`、`tools/scripts/app_config.py`、`tools/scripts/_jcode_cli_discovery.py`、`tools/scripts/jcode_cli.py`（monkeypatch 面保留）

## 背景

优化方案 P1 第 4 项记录「路径锚定单源：`get_project_root` 四份（`_common`/`app_config`/`_jcode_cli_discovery`/`_paths`），收敛到 `_paths.py`，旧名保留转发」。2026-12-11 实测盘点确认四份仍在，但性质比记录更精确：

1. **三份独立推导**：`_common.get_project_root`（`Path(__file__).parent.parent.parent`，未 `resolve()`）；`app_config.get_project_root`（先读环境变量 `ADG_PROJECT_ROOT` 覆盖、无则 `Path(__file__).resolve().parent.parent.parent`）；`_paths` 的常量 `REPO_ROOT`/`repo_root()`（`resolve()` 后三级，模块导入时即求值）。三者当前实测同值，但 `_common` 未 `resolve()`，在符号链接路径下会与另两份字面不一致；
2. **`_jcode_cli_discovery.get_project_root` 并非第四份推导**，而是转发层：它优先取 `jcode_cli.get_project_root`（若被测试 monkeypatch 则用之，否则回退 `_common` 真名 `get_project_root`）。该 monkeypatch 面是既有测试契约，收口时必须保留其可达性，不能简单删除该函数；
3. **语义分叉只有一个**：仅 `app_config` 支持环境变量覆盖（`test_app_config_full` 五项测试依赖此行为做临时根注入）；`_common` 的 34 个文件导入面与 `_paths` 的文档路径面均无此需求。若把覆盖塞进唯一真源，会改变 `_common` 全部调用方的根（`run_command` 默认 cwd、规则目录回退链等），风险为全仓；
4. `.jcode/scripts/_common.py` 垫片从 `_common` 转发 `get_project_root`，属 do-not-touch 范围，转发链随 `_common` 改变而自动受益。

## 决策

1. **真源落 `_paths`**（按优化方案既定方向）：`_paths` 新增 `get_project_root()` 函数，返回 `REPO_ROOT`（导入时 `resolve()` 求值，与现有常量一致）；保留 `REPO_ROOT` 常量与 `repo_root()` 不变（文档路径面零改动）；
2. **旧名转发、签名保留**：`_common.get_project_root` 改为导入转发 `_paths.get_project_root`（`ruff` 可见的显式再导出形态），34 个文件导入面零改动；`resolve()` 差异修正：符号链接下 `_common` 根与 `_paths` 根字面一致；
3. **环境变量覆盖保留在 `app_config` 层**：`app_config.get_project_root` 改为「先查 `ADG_PROJECT_ROOT`，无则委托 `_paths.get_project_root()`」——推导单源、覆盖策略归配置模块（与 P1 第 6 项「`app_config` 为唯一运行时源」方向一致，本项仅收口推导、不动配置词汇）；
4. **`_jcode_cli_discovery` 转发层与 monkeypatch 面原样保留**：其回退目标由 `_common` 改指 `_paths`（结果同值），`jcode_cli.get_project_root` 若被 patch 仍优先——该面有既有测试依赖，不在本项移除；
5. **一次一条路径**：`_paths` 真源 → `_common`/`app_config` 转发 → 定向测试（`test_paths`、`test_app_config_full`、`test_common` 根相关项）+ 全量质量门禁后推送。

## 后果

- ✅ 根推导三处变一处，`resolve()` 口径统一，符号链接下不再字面分叉；
- ✅ `_common` 34 文件导入面与 `.jcode` 垫片零改动；
- ⚠️ `app_config` 的环境变量覆盖仍只对配置面生效、不是全仓覆盖——这是有意保留的分层（测试注入面不变）；若后续需要全仓根覆盖，应另立裁定而非默认扩散；
- ⚠️ `_paths` 新增函数使该模块由路径常量扩为根函数真源，与 P1 第 7 项 `_common` 拆分中 paths 区段的归宿一致（拆分时 `_common` 的转发自然消失）；
- ⚠️ `_jcode_cli_discovery` 的 monkeypatch 转发层继续存在，属已知保留面，非漏收口。
