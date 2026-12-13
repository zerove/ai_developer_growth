# ADR-123: secret_scanner 拆分（三类加 scan_secrets 按模型/适配器/入口切分、既有 helpers 回引保全）

**状态**: 接受
**日期**: 2026-12-13
**影响范围**: `tools/scripts/secret_scanner.py`（原 434 行，三类加函数：`SecretFinding`/`SecretScanResult`/`SecretScanner`/`scan_secrets`）拆为门面与域子模块；门面保留三类与函数对外形态，既有 `tools/scripts/_secret_scanner_helpers.py`（85 行）零触碰；`SecretScanner` 三工具适配器方法按域迁入子模块。子模块最终行数与逐文件归属以整合落盘实测回填，本 ADR 只定边界与保全口径

## 背景

本 ADR 起草时 AST 复核（以拆分前 434 行版本为准）：三类一函数——`SecretFinding`（32 行，方法 `to_sarif`）；`SecretScanResult`（73 行，方法 `has_critical`/`has_high`/`to_sarif`/`to_json`）；`SecretScanner`（117 行，方法 `__init__`、`_run_gitleaks`/`_build_gitleaks_cmd`/`_write_allowlist_file`/`_parse_gitleaks_output`/`_build_gitleaks_finding`、`_run_trufflehog`/`_build_trufflehog_cmd`/`_parse_trufflehog_finding`、`_run_detect_secrets`、`scan`、`_build_scan_types` 共 12 方法）；模块函数 `scan_secrets`（401 行）。`SecretScanner.scan` 按工具分发三适配器，`scan_secrets` 为门面对外入口函数。

消费面核查（落盘前实测）：

- `hooks_runner` 门面：`tools/scripts/hooks_runner.py:160` 自门面 `from tools.scripts.secret_scanner import SecretScanResult, scan_secrets`（中段导入，86/136 行 `_FORWARDED_GROUPS` 登记同名），其 `_hooks_runner_secret` 子模块（`_hooks_runner_secret.py:12`）导入 `SecretScanResult` 并经门面解析调用 `scan_secrets`（57 行，保 `test_hooks_runner_round2.py` 对门面 `scan_secrets` 的 `patch.object` 替换面）——本文件拆分不得改动 `hooks_runner` 侧任何导入与解析形态；
- `_hooks_runner_secret` 与门面两处 from 导入：`hooks_runner.py:160`（`SecretScanResult`、`scan_secrets`）与 `_hooks_runner_secret.py:12`（`SecretScanResult`）两处自本门面导入，拆分后导入路径与符号同一性逐字保全；另 `tools/scripts/hooks/basic_checks.py:14` 自门面导入 `scan_secrets`（379 行调用），测试以字符串 patch `tools.scripts.hooks.basic_checks.scan_secrets` 锁定该绑定（`test_hooks_runner.py:126/138`），该绑定指向 `basic_checks` 命名空间，不受本文件拆分影响，整合时顺带复核；
- 既有 helpers 回引保全：`tools/scripts/_secret_scanner_helpers.py:9` 在 `TYPE_CHECKING` 块内 `from tools.scripts.secret_scanner import SecretFinding, SecretScanner` 回引本门面类型（`_deduplicate_findings` 等函数签名引用二类）。拆分后该回引路径必须仍可达且类型同一；helpers 文件本身零触碰；
- 测试直引面：`tests/test_secret_scanner_unit.py:7` 导入 `SecretFinding`/`SecretScanResult` 锁定序列化与判定；`tests/test_secret_scanner_round2.py:20` 导入三类加 `scan_secrets` 覆盖三工具适配器与入口；`tests/test_hooks_runner_contracts.py:17` 导入 `SecretScanResult` 构造替身返回；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），逐文件目标 ≤300 行；本文件基线 1 条 `structure` 存量随拆分删除，新代码不进存量。

窗口前提（本窗四拆统一援引）：生效上限 300 行；各文件 `structure` 基线 1 条随拆分删除且禁新增存量；patch 面通则沿 ADR-103/110 门面解析（被替换名一律经门面当前属性解析，不得直引子模块全局）；逐字搬移等价性以符号集合核对加定向测试证明（沿 ADR-103 决策 5）。

## 决策

1. **门面留三类与入口形态**：`secret_scanner.py` 重写为门面，保留原 docstring 要旨，自子模块显式再导出 `SecretFinding`/`SecretScanResult`/`SecretScanner`/`scan_secrets` 并以 `__all__` 声明再导出意图（不用 `noqa` 豁免 F401，同 ADR-099/103/110 门面形态）。四符号字段、方法签名与三工具分发语义逐字不变；`hooks_runner` 门面侧与 `_hooks_runner_secret` 的两处 from 导入、`basic_checks` 导入零改动；
2. **三工具适配器按域迁子模块、helpers 零触碰**：模型域（`SecretFinding`/`SecretScanResult`）、适配器域（gitleaks 簇、trufflehog 簇、detect-secrets 簇加 `scan`/`_build_scan_types` 分发）、入口域（`scan_secrets`）按域逐字迁入子模块，方法体零改动，仅每子模块头文件按实测全局引用补齐导入。既有 `_secret_scanner_helpers.py` 零触碰，其 `TYPE_CHECKING` 回引（第 9 行自门面导入 `SecretFinding`/`SecretScanner`）路径与类型同一性在整合时复核回填，本 ADR 不改其 import 块；
3. **类同一性保全**：三类经门面再导出后必须与子模块真源为同一类对象（`is` 同一），保 `hooks_runner`、`_hooks_runner_secret`、`basic_checks` 及 helpers `TYPE_CHECKING` 回引下类型判断与构造路径不变；若 `SecretScanner` 整类迁子模块，门面再导出须保证 `SecretScanner(tools=[...])` 构造与三适配器分发经门面属性可达，落点以整合实测为准（登记未决项 U123-1）；
4. **基线与迁移脚本**：删除本文件 1 条 `structure` 条目，子模块新增存量为零（沿 ADR-102 决策 2）；一次性迁移脚本执行后删除，逐字搬移等价性由符号集合核对（原三类加 `scan_secrets` 及 `SecretScanner` 12 方法等于门面与子模块集合）与定向测试证明。

## 后果

- ✅ 434 行单文件收敛为门面加域子模块，三处源码消费面导入路径逐字不变，既有 helpers 零改动；
- ⚠️ helpers `TYPE_CHECKING` 回引指门面：若三类真源迁移后门面再导出同一性破损，类型检查将先行报错，须以 `mypy` 复验覆盖该回引（决策 2/3）；
- ⚠️ `scan` 三工具分发若适配器分属多子模块，方法解析路径变长，须以 round2 三工具用例复验分发语义未变；
- ⚠️ `_hooks_runner_secret` 经门面解析 `scan_secrets` 的替换面在 `hooks_runner` 侧，整合须连带复跑 hooks_runner 定向文件确认未被连带破坏。

## 相关决策

- ADR-110：hooks_runner 拆分（门面中段导入与 `_resolve` 解析先例，本文件为其 secret-scan 域上游）
- ADR-103：supply_runner 拆分（门面解析真源、逐字搬移与集合核对先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-047：`_secret_scanner_helpers` 纯辅助抽出背景（helpers docstring 援引）

## 验证

- 整合复验（2026-12-13，协调者独立复跑）：门面 64 行（`SecretScanner` 组合类留门面保 `__module__`）、`_secret_scanner_finding.py` 50 行（`SecretFinding` 整类）、`_secret_scanner_result.py` 57 行（`SecretScanResult` 整类）、`_secret_scanner_tools.py` 242 行（三工具运行混入 10 法）、`_secret_scanner_scanner.py` 136 行（核心混入加 `scan_secrets`）、`_secret_scanner_resolver.py` 34 行，全部 ≤300 行；既有 `_secret_scanner_helpers.py`（85 行）零触碰、`hooks_runner` 与 `_hooks_runner_secret` 消费面 diff 为空。方法体逐字搬移，仅跨类构造五处改经门面解析器读门面当前属性。
- 类同一性：门面三类与 `scan_secrets` 与子模块真源逐一 ``is`` 同一（实测 True）；`SecretScanner.__module__` 为门面、`SecretFinding`/`SecretScanResult` 真源在子模块但经门面再导出同一对象；helpers `TYPE_CHECKING` 回引经 `mypy` 无报错。patch 面枚举：无门面属性字符串替身；既有替身为 ``patch.object(subprocess, "run")``（整模块属性、子模块直引同一对象）与实例方法替身（经 ``self.`` 天然到达），均保留成立。原文件无 ``main``、无 ``--help`` 路径（既有空跑形态未变），以导入冒烟替代。
- 定向测试：`test_secret_scanner_unit.py`、`test_secret_scanner_round2.py` 与 `test_hooks_runner_contracts.py` 合计 39 passed。过程修正留痕：曾因 ``cast(SecretScanner, ...)`` 运行时求值致 10 例失败，已改字符串前向引用修复，复跑全绿。
- 基线：本文件 1 条 `structure` 存量已随拆分删除，子模块零新增存量。
- 远程 CI 以推送后新 run 结果为准。

未决项登记（整合后更新）：U123-1 类落点为门面组合类、三工具分发经 round2 复验（关）；U123-2 helpers 回引同一性与 ``mypy`` 复核通过（关）；U123-3 行数与归属已实测回填（关）。三项全关，终裁以远程 CI 为准。
