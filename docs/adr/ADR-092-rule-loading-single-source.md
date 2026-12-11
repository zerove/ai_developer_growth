# ADR-092: 规则加载唯一实现，引擎为真源、合并语义单源、文件级语言探测单源

**状态**: 接受
**日期**: 2026-12-11
**影响范围**: `tools/scripts/rules_engine/rule_loader.py`（真源）、`tools/scripts/rules_engine/_checker_rules.py`、`tools/scripts/rules_engine/validators/pipeline.py` 与 `_pipeline_rule_merge.py`、`tools/scripts/rules_loader/loader.py`、`tools/scripts/adg_cli/rules.py`、`tools/scripts/_common.py`（语言探测真源）、`rules_engine/_auto_fix_language.py`、`_checker_markers.py`、`_ast_walkers.py`、`performance.py`、`ai_rules_generator.py`、`adg_cli/detect.py`

## 背景

优化方案 P1 第 2 项记录「`load_rules` 类入口 4 处、`_merge_rules` 语义分叉、语言探测 5-7 处」。2026-12-11 实测盘点（AST 定义扫描 + 导入面 + 语义探针）确认分叉仍在，但比记录更精确：

1. **加载入口**：`rules_engine/rule_loader.load_rules` 为最完整实现（内存+磁盘缓存、语言 YAML → 生成规则 → universal 三级回退、common 合并、ReDoS 闸门删除）。`rules_loader/loader.load_rules` 已委托引擎并在注释自承旧实现「C 语言拿到 0 条通用规则（引擎侧 28 条）」。但 `validators/pipeline.load_rules` 仍是独立实现：自有缓存、缺文件时返回 2 条 embedded 规则且**跳过 common 合并**（实测 `c`/不存在语言：pipeline 2 条 vs 引擎 28 条）；`adg_cli/rules.load_rules_for_language` 又一份独立实现（无缓存/无生成规则/无 universal 回退/无闸门删除），且其结果被 `cmd_check._load_and_merge_rules` 就地追加自定义规则，依赖「每次新鲜载入」的可变性；
2. **自定义规则加载**：三份 `load_custom_rules` 行为不同——引擎读三来源（`~/.config/adg/rules.yml`、`.adg/rules.yml`、`.ai-rules/*.yml`）并恒返回 canonical 形状；legacy `rules_loader` 与 pipeline 只读 `.ai-rules/`，且 legacy 无目录时返回 `{}` 而非 canonical 空形状；
3. **合并语义**：三份 `_merge_rules` 分叉——引擎/pipeline 只合并 `anti_patterns`（整条替换）+ `naming`/`thresholds`（dict 更新）；legacy 额外合并 `naming_conventions`/`complexity` 两个 list 类目，且同 ID 时用 `update()` 原地改基线条目（保留基线独有字段、污染入参），与引擎的整条替换语义冲突（实测：同 ID 条目三份结果不一致）；
4. **文件级语言探测**：`_common.detect_language`（52 扩展名映射）为真源，pipeline 已别名该函数但仍自带 42 条子集 `EXTENSION_MAP` 并对外导出；`_checker_markers._detect_language`（返回 `"unknown"` 契约）、`_auto_fix_language.detect_language`（14 条子集）、`_ast_walkers`/`performance` 类方法、 `ai_rules_generator.detect_language_from_files` 内嵌映射各自为政，子集间还不一致（如 `.h` 在 checker 记为 `c`、在 _common 记为 `cpp`；`.c` 在 auto_fix 记为 `c`、_common 记为 `cpp`）。项目级探测（`adg_cli/detect`、`detect_language.py`、语言注册表枚举映射）性质不同，不在本项范围。

## 决策

1. **加载唯一实现为 `rules_engine/rule_loader`**：pipeline `load_rules`、legacy `load_custom_rules`/`load_rules`、`adg_cli.rules.load_rules_for_language` 改薄委托引擎（公开名与签名保留，调用方零改动；pipeline 的 `_RULE_CACHE` 别名到引擎缓存对象，`_rules_hash`/`_load_common_rules`/`_get_embedded_rules` 保留同名委托供既有测试导入面）。adg_cli 委托时复制规则列表与条目 dict，防止 `_load_and_merge_rules` 的追加/严重度覆盖污染引擎缓存。`ai-dev-framework` 独立包的 `scan.py` 自带加载与映射（其可独立分发、不可依赖仓内 `tools.scripts`），明确排除在本项外，后续包边界统一时再议；
2. **合并语义唯一实现**：引擎 `_merge_rules` 扩为超集——除既有 `anti_patterns`/`naming`/`thresholds` 外，`naming_conventions`/`complexity` 若为 list 则按与 `anti_patterns` 相同的「severity_override 仅改严重度、否则整条替换、新 ID 追加」语义合并；`naming` 若为 list 同理走 list 合并、dict 则 dict 更新。分叉裁定：**整条替换胜过 legacy 的 `update()` 原地合并**（与引擎既有契约、测试断言及不可变入参原则一致；legacy 的字段保留行为废弃）。pipeline 的 `_pipeline_rule_merge` 与 legacy 的 `_merge_rules` 改委托引擎本函数，`_merge_common_rules` 同理单源；
3. **文件级语言探测唯一函数**：`_common.detect_language` 为真源。pipeline `EXTENSION_MAP` 改别名 _common 映射；`_auto_fix_language`、`_checker_markers`（保留 `"unknown"` 返回契约，内部适配）、`_ast_walkers`/`performance` 类方法、`ai_rules_generator.detect_language_from_files`、`adg_cli/detect._detect_language_from_file` 全部委托该函数。行为变化：`.h`/`.c` 统一记为 `cpp`（与 _common 及注册表一致），此前被子集映射漏检的扩展名（`.pyi`/`.fs`/`.vb` 等）开始命中探测。`rule_generator` 的语言-扩展名数据表（生成规则的目标语言登记，含 `c`/`toml`/`md` 等非检查语言）定位为数据而非检查探测，保留；
4. **一次一条路径分批落地**：语言探测 → 合并语义 → 加载入口，每批独立提交、独立门禁（定向测试 + 全量质量门禁）。

## 后果

- ✅ pipeline 与 adg_cli 路径获得与引擎一致的回退链（生成规则/universal/common），「C 语言只有 2 条规则」类分叉根除；
- ✅ `_merge_rules` 三份变一份，整条替换语义全仓统一，入参不再被原地污染；
- ✅ 文件级探测一处真源，新增扩展名只改 `_common` 一处；
- ⚠️ `load_custom_rules` 委托引擎后，pipeline/legacy 路径将额外读到全局与 `.adg/rules.yml` 来源（引擎既有行为），测试按新语义同步；
- ⚠️ checker 对 `.c`/`.h` 文件的规则集由 `c` 回退变为 `cpp` 规则，属修正而非回归，定向测试需同步预期；
- ⚠️ adg_cli 委托增加拷贝成本（每语言每调用一次列表+条目复制），量级为规则条数（百级），可忽略。
