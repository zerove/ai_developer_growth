# ADR-131: auto_fix 拆分（FIX_PATTERNS 字面量整段迁出、门面同一字典对象与三函数保全、`_auto_fix_*` 再导出面零触碰）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/rules_engine/auto_fix.py`（原 447 行，附带函数级存量 1 条）拆为门面与域子模块；门面保留 `FIX_PATTERNS`、`FAILED_WRITE_RULE_IDS`、`apply_fixes*` 三函数与既有 `_auto_fix_*` 再导出面。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时盘点（以拆分前 447 行版本为准）：头部自既有子模块再导出面（自 `_auto_fix_apply` 导入 `_apply_replacement`/`_apply_rule_to_content`/`_flag_only_fixes`，自 `_auto_fix_format` 导入 `_format_text`/`_summarize`/`format_fix_results`，自 `_auto_fix_language` 导入 `detect_language`，自 `_auto_fix_scan` 导入 `_resolve_file_lang`，自 `_auto_fix_verify` 导入 `_verify_syntax`）；常量面（`FAILED_WRITE_RULE_IDS` 一行，`FIX_PATTERNS` 字面量约 254 行，即 33~286 行整段字典字面量）；函数面（`load_fix_patterns`、`apply_fixes`、`_write_if_changed`、`apply_fixes_to_directory`）。

消费面核查（落盘前实测）：

- 替身面结论（本文件关键事实）：门面 `FIX_PATTERNS` 为同一字典对象——写盘验证测试以 `monkeypatch.setitem(auto_fix_module.FIX_PATTERNS["python"], ...)` 及直接赋值改写该字典内容并事后还原，验收测试亦直接改写 `FIX_PATTERNS["python"]["py-eval-exec"]["replacement"]`；拆分后门面导出的 `FIX_PATTERNS` 必须与子模块真源为同一对象（`is` 同一性），禁止门面复制或重新字面量化，改写须对 `load_fix_patterns`/`apply_fixes` 的真实读取路径生效；
- 门面函数面：`load_fix_patterns`/`apply_fixes`/`apply_fixes_to_directory` 经 `rules_engine/__init__` 再导出，`_hooks_runner_language` 与写盘验证测试直调之，签名与可达性逐字不变；`FAILED_WRITE_RULE_IDS` 为退出码真源（ADR-072 定义于生产方），消费方禁复制字面量；
- 既有 `_auto_fix_*` 再导出面零触碰（硬约束）：九个再导出符号的真源文件、内容与导入路径全部不变；
- 附带函数级存量 1 条随拆分处理；行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行，逐文件目标 ≤300 行；本文件 `structure` 存量随拆分删除。

窗口前提（本窗四拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。前五波 ADR-110~127 已收敛 20 文件、基线降至 46/32，本波为第二批清零的四文件之一。

## 决策

1. **门面留自动修复对外形态**：`auto_fix.py` 重写为门面，保留原 docstring 要旨，自子模块显式再导出 `FIX_PATTERNS`（同一字典对象）、`FAILED_WRITE_RULE_IDS`、`load_fix_patterns`、`apply_fixes`、`_write_if_changed`、`apply_fixes_to_directory` 及既有九个 `_auto_fix_*` 再导出符号，并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。既有导入面与函数签名逐字不变；
2. **FIX_PATTERNS 同一对象保全（本文件硬约束）**：约 254 行字面量整段逐字迁入子模块为唯一真源，门面以绑定同一对象的再导出面暴露之；`load_fix_patterns`/`apply_fixes` 读取须经该同一对象，禁止门面与子模块各存一份或深拷贝；
3. **既有 `_auto_fix_*` 再导出零触碰（本文件硬约束）**：九符号真源与导入路径不变，门面继续转发，不得复制其逻辑至新子模块；
4. **按域逐字迁入子模块**：模式字面量域（`FIX_PATTERNS` 整段）、应用域（`load_fix_patterns`/`apply_fixes`/`_write_if_changed`/`apply_fixes_to_directory`）按域逐字迁入子模块，函数体零改动，仅每子模块头文件按实测全局引用补齐导入；各域落点与最终行数以整合实测为准，本 ADR 不预断（登记未决项 U131-1）；
5. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；附带函数级存量 1 条处置以整合实测为准（登记未决项 U131-2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（含 `FIX_PATTERNS` 对象同一性）与定向测试证明。

## 后果

- ✅ 447 行单文件收敛为门面加域子模块，再导出面与既有 `_auto_fix_*` 子模块零改动；
- ⚠️ `FIX_PATTERNS` 若门面复制一份将致测试改写静默失效、修复路径读旧字典，须以 `is` 同一性复验（决策 2）；
- ⚠️ 字面量整段约 254 行迁出极易引入键序或转义漂移，须逐字搬移并集合核对语言与规则键全集；
- ⚠️ `FAILED_WRITE_RULE_IDS` 为跨模块退出码真源，误复制字面量即双真源漂移（ADR-072 明示），须单源定点。

## 相关决策

- ADR-072：失败写盘规则 ID 定义于生产方（`FAILED_WRITE_RULE_IDS` 真源先例）
- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 形态先例）
- ADR-102：300 行生效口径、基线不新增条目

## 验证

- 整合实测（行数）：门面 `auto_fix.py` 447→221 行 + 新子模块 `_auto_fix_patterns` 272 行，全部在 300 行上限内；`FIX_PATTERNS`（254 行字面量）与 `LANG_MAP` 整块迁移，门面 `is` 子模块对象 True，`load_fix_patterns('python') is FIX_PATTERNS['python']` True；`FAILED_WRITE_RULE_IDS` 与原 8 个再导出符号保留，零缺失；
- 替身面结论：字典同一性活体验确认（同上两处 `is` 均为 True）；`_write_if_changed` 抽 `_syntax_rejection` 后 54→41 行，函数级条目消失；
- 计划命令复跑：四文件族联合 `ruff check`/`ruff format --check`/`mypy`（16 文件）全绿、最大 272 行，联合定向 146 passed（`phase_runner_missing_path` + `regex_cache` + `redos_guard` + `auto_fix` ×3 + `basic_checks` ×2），另 `test_hooks_runner` 80 例含于三文件组 80 passed；
- 结构检查与基线对应关系：基线文件级 + 函数级 2 条删除，无新增；全波基线 46/32 → 41/29，所有文件条目删除 4、仅 `_phase_runner_commands` 新登记 1 文件 2 条（预存迁移显形）；
- 远程 CI 以推送后新 run 结果为准。

残余未决：无阻塞项。U131-1 各域子模块落点与最终行数以本节回填闭合；U131-2 附带函数级存量 1 条处置以本节回填闭合（抽 `_syntax_rejection` 后条目消失）；U131-3 `FIX_PATTERNS` 对象同一性经活体验确认；U131-4 行数与基线对应关系以本节回填闭合。U128~U131 全部关闭为非阻塞。
