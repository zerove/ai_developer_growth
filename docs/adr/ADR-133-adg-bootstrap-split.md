# ADR-133: adg_bootstrap 拆分（15 函数按域分居含 main 双路入口、脚本直跑与模块导入双路保全、无 patch 面）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/adg_bootstrap.py`（原 429 行）拆为门面与域子模块；门面保留 `main` 双路入口、15 个函数对外形态与可直跑脚本形态。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时盘点（以拆分前 429 行版本为准）：函数面（`detect_target_languages`、`_detect_by_extensions`、`copy_jcode_scripts`、`copy_tools_scripts`、`adapt_hooks_config`、`copy_framework_rules`、`write_precommit`、`inject_agents_md`、`write_adg_exclude`、`validate_target`、`resolve_languages`、`copy_adg_cli`、`write_requirements`、`print_next_steps`、`main`，共 15 个函数）；常量面（`CORE_JCODE_SCRIPTS`、`EXTRA_JCODE_SCRIPTS`、`FRAMEWORK_COMMON_DIRS`、`SUPPORTED_LANGUAGES`）；既有再导出面（自 `_adg_bootstrap_cli` 导入 `parse_args`，自 `_adg_bootstrap_detect` 导入 `_detect_by_markers`）。

消费面核查（落盘前实测）：

- 替身面结论（本文件关键事实）：无 patch 面——测试（`tests/test_adg_bootstrap.py`、`tests/test_adg_bootstrap_unit.py`）对本模块为直调导入面，无字符串 patch 替换门面符号；拆分风险不在替身到达性，而在入口双路保全（见下）；
- 双路入口结论（本文件另一关键事实）：`main` 存在双路入口——脚本直跑（`python tools/scripts/adg_bootstrap.py <target>`，经 `if __name__ == "__main__": sys.exit(main())`）与模块导入直调（测试与消费方 `from tools.scripts.adg_bootstrap import main` 等）两路须同时可用；门面须继续可直跑且 `main` 签名与退出码语义逐字不变，直跑路径不得因拆分改为仅模块形态；
- 域划分（以拆分前函数面为准）：语言探测域（`detect_target_languages`/`_detect_by_extensions`）、脚本与规则复制域（`copy_jcode_scripts`/`copy_tools_scripts`/`copy_framework_rules`/`copy_adg_cli`）、目标写入域（`adapt_hooks_config`/`write_precommit`/`inject_agents_md`/`write_adg_exclude`/`write_requirements`）、入参编排域（`validate_target`/`resolve_languages`/`print_next_steps`/`main`）；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行，逐文件目标 ≤300 行；本文件 `structure` 存量随拆分删除。

窗口前提（本窗四拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析（本文件无 patch 面，通则空适用）；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。此前六波 ADR-110~131 已收敛 24 文件，本波为第三批清零的四文件之一。

## 决策

1. **门面留引导器对外形态与双路入口**：`adg_bootstrap.py` 重写为门面，保留原 docstring 要旨（用法说明）、shebang 与 `if __name__ == "__main__"` 直跑守卫，并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。脚本直跑与模块导入两路入口逐字不变，`main` 返回退出码语义不变；
2. **既有再导出面零触碰（本文件硬约束）**：`parse_args`（源 `_adg_bootstrap_cli`）与 `_detect_by_markers`（源 `_adg_bootstrap_detect`）的真源文件、内容与导入路径全部不变，门面继续转发，不得复制其逻辑至新子模块（沿 ADR-131 决策 3 先例）；
3. **按域逐字迁入子模块**：语言探测域、复制域、目标写入域、入参编排域按域逐字迁入子模块，函数体零改动，仅每子模块头文件按实测全局引用补齐导入；`main` 编排顺序（探测→复制→适配→写入→收尾输出）逐字保全；各域落点与最终行数以整合实测为准，本 ADR 不预断（登记未决项 U133-1）；
4. **基线与迁移脚本**：删除本文件 `structure` 存量、子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对与定向测试证明，直跑与导入双路须各验一次（登记未决项 U133-2）。

## 后果

- ✅ 429 行单文件收敛为门面加域子模块，引导器消费面与直跑形态零改动；
- ⚠️ 拆分若丢失 `__main__` 守卫或 shebang 将致脚本直跑路径失效而导入路径无感，须双路各验（决策 1、4）；
- ⚠️ `main` 编排顺序调整将致目标写入副作用次序漂移（如 hooks 适配须在脚本复制之后），须逐字保全编排体；
- ⚠️ 常量面（脚本清单与语言清单）误复制即双真源漂移，须单源定点。

## 相关决策

- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-110：hooks_runner 拆分（门面 `__all__` 形态先例）
- ADR-131：auto_fix 拆分（既有再导出面零触碰先例）
- ADR-102：300 行生效口径、基线不新增条目

## 验证

- 整合实测（行数）：门面 `adg_bootstrap.py` 429→137 行 + `_adg_bootstrap_constants` 42 + `_adg_bootstrap_detect_ext` 54 + `_adg_bootstrap_facade` 25 + `_adg_bootstrap_copy` 148 + `_adg_bootstrap_write` 128，全部在 300 行上限内；原 24 顶层符号全在门面 `__all__` 且可达，缺失 0；
- 双路入口：直跑 `python tools/scripts/adg_bootstrap.py --help` 与 `python -m tools.scripts.adg_bootstrap --help` 均 rc=0；
- 替身面结论：无字符串 patch 面（仅 `sys.argv` monkeypatch）；全族零 `os.system(`/`eval(` 字面量行，与 ADR-131 对照无需 `.adg/rules.yml` 排除变更；
- 计划命令复跑：四文件族联合 `ruff check`/`ruff format --check`/`mypy`（22 文件）全绿、最大 172 行；定向 unit 25 passed + e2e 10 passed；
- 结构检查与基线对应关系：基线结构文件条目 1 条删除，无新增；全波基线 41/29 → 37/25，四文件条目全删、零新增；
- 远程 CI 以推送后新 run 结果为准。

残余未决：无阻塞项。U133-1 各域子模块落点与最终行数以本节回填闭合；U133-2 双路入口以本节回填闭合；U133-3 无替身面以本节回填闭合；U133-4 行数与基线对应关系以本节回填闭合。U132~U135 全部关闭为非阻塞。
