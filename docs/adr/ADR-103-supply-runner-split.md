# ADR-103: supply_runner 巨型拆分（1442 行九域切分、门面保全 patch 面、基线条目删除）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `tools/scripts/hooks/supply_runner.py`（1442 → 191 行）拆为 9 个域子模块与 1 个解析器真源：`_supply_fix.py`（131 行）、`_supply_scan.py`（183 行）、`_supply_formats.py`（193 行）、`_supply_license.py`（204 行）、`_supply_ledger.py`（174 行）、`_supply_dispositions.py`（133 行）、`_supply_ledger_outputs.py`（200 行）、`_supply_handlers.py`（101 行）、`_supply_verify.py`（209 行）、`_supply_resolver.py`（29 行）；`.jcode/baseline.json` 删除 `supply_runner.py` 的 structure 条目（60 存量/49 文件 → 59 存量/48 文件）

## 背景

`supply_runner.py` 1442 行、59 个顶层函数，是 P2#2 巨型文件序列中仅次于已拆的 `auto_fix`（ADR-100/101/102）的目标。结构上天然按命令域分族：自动修复、漏洞扫描、分发、格式序列化（SARIF/SPDX/CycloneDX）、许可证归因、合规与复核台账、处置状态合并、处理器、验证与新鲜度。

拆分的真正难点不在搬运而在 patch 面。五个定向测试文件（full/round2/license_review/license_review_flow/compliance_policy）以 `from tools.scripts.hooks import supply_runner as sr` 绑定门面模块，并经 `patch.object(sr, ...)` / `monkeypatch.setattr(sr, ...)` 替换门面属性：`SupplyChainScanner` 类替换 15 处，函数替换分布于 `_handle_supply_chain_scan/_sbom/_compliance`、`_output_scan_result`、`_output_compliance`、`_load_license_policy`、`_resolve_licenses`、`_compute_review_ledger_diff`、`_verify_packages`、`_write_review_ledger`、`_write_review_checklist`、`_finalize_review_outputs`、`_collect_check_results`、`_build_fix_orchestrator` 等。子模块化之后这些调用点若引用子模块自身全局，测试替换将静默失效（与 ADR-100 的 `guard_pattern`、ADR-101 的 `subprocess` 同类陷阱）。

另查明行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），500 行口径（`max_file_length`）从未接线，本次逐文件目标 ≤300 行、代码评审目标 ≤285 行（含头文件余量）。

## 决策

1. **九域加解析器切分**：按 AST 段落逐字搬移 59 函数与模块常量 `_REVIEW_DISPOSITION_FIELDS`；处置加载与合并（`_load_review_dispositions`、`_is_due_overdue`、`_review_sla_flags`、`_apply/disposition` 系列与 `_merge_review_dispositions`）独立为 `_supply_dispositions`，台账/清单构建与输出留在 `_supply_ledger_outputs`，后者单向依赖前者，无循环。迁移中仅两类改动：每模块头文件按实测全局引用补齐导入（删除 13 处未用导入、补 2 处缺失导入如 `_supply_license` 的 `argparse`、`_supply_handlers` 的 `Any`）；patch 面调用点改为经门面解析（见决策 2）。函数级 AST 集合核对：原 59 函数与子模块集合完全一致（额外符号仅解析器 `_resolve_attr`），无跨模块重名；
2. **patch 面经门面解析**：新增真源 `_supply_resolver._resolve_attr(name)`，按名读取 `sys.modules["tools.scripts.hooks.supply_runner"]` 的当前属性；门面未加载时回退调用方模块全局，避免循环导入期失败。需要解析的调用点共 24 处（AST 实测：扫描域 10、处理器域 5、验证域 3、自动修复域 2、格式域 2、台账输出域 2）：三处处理器分发（scan/sbom/compliance 分发）与 freshness/verify 两处分发、`_handle_auto_fix` 的两处构造点、扫描与合规两条主路径的 `SupplyChainScanner(license_policy=...)` 与 `_load_license_policy`/`_resolve_licenses`/`_compute_review_ledger_diff`/`_output_scan_result`/`_output_compliance`、验证域两处与格式域两处无参 `SupplyChainScanner()`、`_handle_supply_chain_verify` 的 `_verify_packages`、台账输出域两处写出调用。关键教训：初版仅在扫描/合规主路径使用解析，验证域与格式域的无参构造仍引用子模块全局，导致 7 项测试失败（`total_packages` 为 0、SBOM name 为空——真实扫描器在 tmp_path 上跑空），改为门面解析后全绿。解析器本身以 `inspect` 帧回退替代运行时全局查找，不构成子模块对门面的 import 依赖；
3. **门面保全**：`supply_runner.py` 重写为 191 行门面，保留原 docstring 并追加 ADR-103 说明、`logger` 定义与供应商符号的原样导入（`SupplyChainScanner`、`SBOM`、`Dependency`、`LicensePolicy`、`ScanResult`、`Severity`、`SignatureVerifier`、`Vulnerability`、`PyPIMetadataClient as PyPIMetadataClient`，以及 `AutoFixOrchestrator`、`FixResult`、`FixSafetyLevel`、`FixStrategy`、`CheckResult`）。59 函数与 `_REVIEW_DISPOSITION_FIELDS` 按域从子模块再导出，`__all__` 共 80 符号（59 函数 + 常量 + 供应商/类型符号 + `logger`），导入后直接绑定门面命名空间而非懒加载 `__getattr__`——保证 `patch.object(sr, ...)` 替换与恢复的真实对象语义；`hooks_runner.py` 转发的 30 符号全部在门面命名空间可达。不用 `noqa` 豁免 F401（`__all__` 即声明意图，同 ADR-099/100 门面形态）；
4. **基线条目删除**：基线中 `supply_runner.py` 的 structure 条目（文件超行）源于 1442 行旧体量，门面 191 行已不触发；删除后以 `baseline recompute` 验证一致：基线 59 存量/48 文件 = 当前实际 59/48。子模块未新增任何存量：11 文件经 `ai_quality_gate.check_file` 五检查全净（结构、类型含 `Any` 字面量、命名、安全、复杂度），无条目登记。新代码不进存量，沿 ADR-102 决策 2 口径；
5. **一次性迁移脚本不入库**：AST 切分脚本（`.jcode/scratch_split_supply.py`）执行后删除；因其自身触发一行结构存量（353 行），保留它会污染基线且无复用价值。逐字搬移的等价性由函数集合核对、精确子串计数断言（24 处替换每处断言计数）与 145 项定向测试三方证明。

## 后果

- ✅ 1442 行单文件收敛为门面 191 行 + 10 子模块（单文件最高 209 行），全部 ≤300 行生效阈值；`hooks_runner` 的 30 符号转发零改动；
- ✅ 定向测试 145 项全过（五 supply 套件 + CI 契约测试）；patch 面经门面解析，测试替换语义与拆分前一致；
- ✅ `baseline recompute` 一致（59 存量/48 文件），既有 structure 存量消除一条；
- ✅ mypy 11 文件、ruff check/format 全净；
- ⚠️ `_resolve_attr` 以字符串名解析引入动态性：拼写错误到运行期才暴露。24 处调用点均以测试覆盖（145 项中含分发、构造、输出全路径），且解析失败抛 `AttributeError` 而非静默回退假对象；
- ⚠️ 门面保留的供应商符号导入（类与类型）为 patch 面而非门面自身使用，靠 `__all__` 声明意图；后续若新增 supplier 符号须同步门面导入与 `__all__`，否则子模块解析将回退到子模块全局而非门面替换对象。

## 相关决策

- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-101：auto_fix 二级拆分（门面保全与 patch 面解析前例）
- ADR-100：auto_fix 一级拆分（`_resolve_guard` 门面解析先例）
- ADR-099：exception_manager 拆分（门面 `__all__` 形态）

## 验证

- 定向测试：`test_supply_runner_full` + `test_supply_runner_round2` + `test_supply_license_review` + `test_supply_license_review_flow` + `test_supply_chain_compliance_policy` + `test_ci_mutation_workflow_contract` 共 145 passed（拆分初版曾 7 failed，根因为验证域与格式域扫描器构造未走门面解析，修复后全绿）；
- `baseline recompute`：基线存量 59（48 文件）= 当前实际 59（48 文件），一致；
- `mypy`（门面 + 10 子模块，共 11 文件）：Success；
- `ruff check` + `ruff format --check`（11 文件）：All checks passed；`ai_quality_gate.check_file` 五检查 11 文件均 `passed: True`、零 issues；
- 函数集合核对：原文件 59 函数 = 子模块函数集合（加 `_resolve_attr` 真源），无遗漏、无跨模块重复；门面 30 转发符号全可达，`__all__` 80 符号，`_REVIEW_DISPOSITION_FIELDS` 值不变；
- 过程证据：验证域与格式域无参 `SupplyChainScanner()` 未解析致 7 红（空扫描结果），补门面解析后全绿——patch 面清单须以测试文件实测枚举为准，不得按主路径推断；
- 远程 CI：以推送后新 run 结果为准。
