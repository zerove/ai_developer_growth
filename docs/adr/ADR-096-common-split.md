# ADR-096: `_common.py` 按区段拆分，七个真源模块 + 转发壳

**状态**: 接受
**日期**: 2026-12-11
**影响范围**: `tools/scripts/_common.py`（瘦身为转发壳）、`tools/scripts/_common_*.py`（七个新建真源模块；`_paths`/`_config_loader` 已存在不迁）

## 背景

优化方案 P1 第 7 项记录「`_common.py` 拆分（约 602 行 → 按区段迁出 `paths`/`commands`/`rules` 三个真源模块；迁移规则：先建真源 → 旧名转发 → 91 处导入可同时迁移或保留转发）」。2026-12-11 实测：文件现 726 行（ADR-093 新增 git 函数后增长），区段结构为：

1. 路径区（`ruff_command`/`rules_dir`/`framework_dir`，`get_project_root` 已于 ADR-094 转发 `_paths`）；
2. 语言发现区（`discover_languages`/`EXTENSION_MAP`/`detect_language`/`rule_id_prefix`）；
3. 命令执行区（`run_command` + ADR-093 的 `_parse_git_name_lines`/`_run_git_name_only`/`git_changed_files`/`git_staged_files`/`git_unstaged_files`/`git_untracked_files`）；
4. 哈希区（`file_hash`/`file_hash_full`）；
5. 错误处理区（`handle_error`/`safe_import`）；
6. YAML 区（`load_yaml`/`save_yaml`）；
7. 输出区（`print_check`/`print_section`）；
8. 文件过滤区（`filter_supported_files`/`walk_files`）；
9. AST 辅助区（`child_by_type`/`find_first`/`find_first_at_depth`/`node_text`）；
10. 规则合并区（`merge_anti_patterns`/`superseded_rule_ids`）；
11. 缓存区（`load_cache`/`save_cache`）；
12. 尾区（`SeverityCountsMixin`）。

兼容面实测：91 个文件导入 `_common`；测试大量 patch `tools.scripts._common.subprocess.run`（ADR-093 已确立为锁定面）。拆分须保持这两面零改动。

## 决策

1. **按区段迁出七个真源模块**：`_common_paths`（区 1 余项）、`_common_languages`（区 2）、`_common_commands`（区 3，含 ADR-093 git 函数）、`_common_hashing`（区 4）、`_common_errors`（区 5）、`_common_yaml`（区 6）、`_common_output`（区 7+8）、`_common_ast`（区 9）、`_common_rules`（区 10）、`_common_cache`（区 11+12）——区段多者合并为相邻职责模块，实际为 10→7 的合并取舍在实现提交中说明；路径区不含 `get_project_root`（已在 `_paths`）；
2. **`_common.py` 瘦身为转发壳**：全部旧名显式再导出（含 `_TreeNode` 的 `TYPE_CHECKING` 导入保留原处），91 处导入面与 `.jcode/scripts/_common.py` 垫片零改动；壳内保留 `import subprocess` 一行，`_common.subprocess.run` patch 面不变（真源模块各自 `import subprocess`，patch `_common.subprocess.run` 仍命中同一 `subprocess` 模块对象）；
3. **依赖方向单向**：真源模块只依赖标准库与 `_paths`，不得反向 import `_common`（避免成环）；区内互调用（如 `rules_dir` 用 `get_project_root`）在真源模块内显式导入 `_paths`；
4. **一次一条路径**：建七模块（实测同值）→ `_common` 改壳 → 定向测试（`test_common`/`test_common_git`/patch 面相关文件）+ 全量质量门禁后推送。

## 后果

- ✅ 单文件 726 行降为转发壳 + 七个职责单一的真源模块，后续增量（如 ADR-093 git 区）有明确归宿；
- ✅ 91 处导入与 `subprocess` patch 面零改动，`.jcode` 垫片受益于壳的再导出；
- ⚠️ 转发壳必须手工维护再导出清单，新增 `_common` 公开名须同步加行——此为有意保留的单点清单，而非自动 `import *`（后者会掩盖未声明依赖）；
- ⚠️ 迁移为纯搬运，禁止顺手改逻辑：任一区段行为变化须另立裁定。
