# ADR-099: exception_manager 按类拆分（四真源模块 + 门面保留）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `tools/scripts/exception_manager.py`（822 行）拆为 `_exception_approval.py`、`_exception_expiration.py`、`_exception_gitops.py`、`_exception_enhanced.py` 四个真源模块；门面保留全部公开导出；删除 `.jcode/baseline.json` 中本文件超限条目

## 背景

优化方案 P2 第 2 项「巨型文件续拆」要求 `exception_manager.py`（818 行，实测 822 行）、`auto_fix.py`（957 行）、`supply_runner.py`（1443 行，实测 1442 行）按 ADR-089 模式逐文件拆分。2026-12-12 swarm 三车道测绘结论：`exception_manager` 难度最低——数据模型层已拆至 `_exception_models.py`（90 行）、`__all__` 现成（10 符号）、生产导入方仅 `hooks/misc_runner.py` 一处、类边界干净。本项先行拆分它，`auto_fix` 与 `supply_runner` 的拆分设计已由并行车道备妥（见后续提交）。

实测结构（拆分前）：

1. 四个类按行段连续排布：`ApprovalWorkflow`（L56-189，134 行）、`ExpirationManager`（L192-386，195 行）、`GitOpsSync`（389-524，136 行）、`EnhancedExceptionManager`（527-790，264 行），加工厂函数 `create_enhanced_manager`（793-822，30 行）；
2. 跨类耦合仅组合式：`EnhancedExceptionManager.__init__` 组合 `ApprovalWorkflow` / `ExpirationManager` 并共享 `self._requests` 字典给审批流（L539-544），`create_enhanced_manager` 构造 `GitOpsSync` 后注入——无继承、无模块级可变状态（仅 `logger`）；
3. 测试 patch 面：`tests/test_exception_manager_round2.py` patch `tools.scripts.exception_manager.threading.Thread` 与 `.subprocess.run` 两处（及全局 `subprocess.run`），门面必须保留 `threading` / `subprocess` 模块引用，`import subprocess` 在门面不可删除。

## 决策

1. **按类纯搬运拆分**：四类各成一真源文件（`_exception_approval` 150 行、`_exception_expiration` 209 行、`_exception_gitops` 151 行、`_exception_enhanced` 286 行，含文件头），函数体 AST 行段逐字搬运，不改任何行为语义；
2. **门面保留全部语义**：`exception_manager.py` 收缩为 84 行门面——保留模块 docstring、模型层显式 re-export（`_exception_models` 五符号 `X as X` 形式）、四类 re-export、`__all__` 原样（10 符号）、`logger`、工厂函数 `create_enhanced_manager` 原样留门面。子模块用相对导入在门面统一解析，子模块不反向导入门面，无循环；
3. **patch 面保留**：门面保留 `import subprocess`、`import threading` 并加 `# noqa: F401 -- 门面 patch 面（…），保留模块引用` 理由注释；逻辑导入（`json`/`uuid`/`asdict`/`datetime`/`Any`）随类迁入各子模块，不再于门面重复；
4. **删基线条目**：门面 84 行已低于 500 行上限，删除 `.jcode/baseline.json` 中 `tools/scripts/exception_manager.py` 的 `structure:文件超过 N 行` 条目（棘轮只紧不松，ADR-088）；
5. **一次一条路径**：本 ADR 只覆盖 `exception_manager` 一条拆分路径；`auto_fix`（先 Provider 子模块、后编排器二级拆，两提交）与 `supply_runner`（7 段 7 子模块、663 行中段三切，门面全量 59 符号保留）各有后续独立提交与 ADR 记录。

## 后果

- ✅ `exception_manager` 从 822 行降至 84 行门面，最大子模块 286 行，全部低于行数上限；基线条目 -1；
- ✅ 导入方零改动：`hooks/misc_runner.py` 与三份测试文件的 `from tools.scripts.exception_manager import …` 路径不变，patch 面（`threading.Thread` / `subprocess.run`）经门面模块引用保留；
- ⚠️ `EnhancedExceptionManager` 与 `ApprovalWorkflow` 共享 `_requests` 字典的隐式契约（L544 `self.approval._requests = self._requests`）原样保留在组合层——搬运不改语义，此共享关系仍是跨模块的隐式耦合，后续若改为显式注入须另立单独立项；
- ⚠️ 子模块各自 `logging.getLogger(__name__)`，logger 名由 `tools.scripts.exception_manager` 变为子模块名；现有测试未断言 logger 名，门禁全绿为准；
- ⚠️ `_exception_models` 与四新子模块命名同族（`_exception_*` 前缀），后续 `auto_fix` 拆分将用 `_auto_fix_*`、supply 用 `supply_*` 子模块，不混用前缀。

## 相关决策

- ADR-089：巨型文件拆分模式（拆子模块 + 门面保留语义 + 删基线条目）
- ADR-088：行数阈值棘轮（单源于 `rules_engine.max_lines_per_file`）
- ADR-096：`_common.py` 按职责拆分先例（门面 `X as X` 再导出、patch 面保留）

## 验证

- 定向测试：`tests/test_exception_manager.py`（20）、`test_exception_manager_round2.py`（26）、`test_misc_runner_round2.py`（32）共 78 passed；
- `ruff check` + `ruff format --check`（门面与四子模块）：All checks passed；
- `mypy tools/scripts/exception_manager.py`（strict）：Success，no issues；
- 远程 CI：以推送后 `ci.yml` 结果为准。
