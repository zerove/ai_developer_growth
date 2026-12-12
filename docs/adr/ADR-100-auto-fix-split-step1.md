# ADR-100: auto_fix 一级拆分（模型/Provider 四真源模块 + 门面保留，编排器留门面待二级拆）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `tools/scripts/auto_fix.py`（957 行）一级拆分：模型层、`FixProvider` 基类、正则/工具 Provider 分别迁入 `_auto_fix_models.py`（98 行）、`_auto_fix_provider_base.py`（83 行）、`_auto_fix_regex.py`（236 行）、`_auto_fix_tools.py`（226 行）四个真源模块；`AutoFixOrchestrator` 与工厂函数暂留门面（451 行），二级拆分与基线条目删除另行提交

## 背景

优化方案 P2 第 2 项「巨型文件续拆」按 ADR-089 模式逐文件拆分。`exception_manager` 已于 ADR-099 拆毕；`auto_fix.py` 957 行的拆分由 swarm 设计车道备妥：两提交路线——（1）模型与 Provider 子模块化、编排器留门面；（2）编排器二级拆分（core + batch/interactive 混入）并删除基线超限条目。本 ADR 只覆盖第（1）步。

实测结构（拆分前，957 行，14 个顶层类/函数）：

1. 数据模型层：`FixStrategy` / `FixSafetyLevel` 枚举与 `FixAction` / `FixResult` / `FixPlan` 三个 dataclass（纯容器，`FixPlan` 带 `filter_by_safety`）；
2. Provider 层：`FixProvider` 抽象基类、`RegexFixProvider`（正则修复，内部经 `regex_cache.guard_pattern` 守卫、含 `apply_rules` 批量路径）、`ToolBasedFixProvider` 及其三子类 `Ruff/Isort/AutoFlakeFixProvider`（外部工具调用，函数内 `import subprocess` 为既有写法）；
3. 编排层：`AutoFixOrchestrator`（约 330 行，含单文件/目录分发、干跑与批量逻辑）、工厂 `create_default_orchestrator`、`run_auto_fix` 入口；
4. 现行测试契约：`tests/test_redos_guard_autofix.py` 以 `monkeypatch.setattr(tools.scripts.auto_fix, "guard_pattern", …)` 替换门面守卫并断言被咨询；`tests/test_p1_2_auto_fix_dispatch.py`、`test_auto_fix_orchestrator.py`、`test_auto_fix_regex_contract.py` 与 `test_supply_runner_full.py` 的 AutoFix 处理器共同覆盖分发与编排行为。

关键约束（实测纠正设计假设）：模块级 `__getattr__` 只拦截读取，Python 不存在模块级 `__setattr__` 钩子——门面 `af.guard_pattern = fake` 走普通模块 setattr 写 `globals`，不会写回 `regex_cache.guard_pattern`。故守卫解析面须改为调用时经门面属性动态查询，而非依赖转发属性的「写回」。

## 决策

1. **模型层独立先行**：枚举与三 dataclass 逐字搬入 `_auto_fix_models.py`（98 行），含 `FixPlan.created_at` 的既有实现、`filter_by_safety` 原样；只依赖标准库，不依赖任何 Provider。`@dataclass` 装饰器为行为载荷（无此装饰器时 `FixAction(...)` 关键字构造全数失败、40 项分发测试红），拆分校验必须经构造冒烟而非仅 lint；
2. **Provider 基类与实现分文件**：`FixProvider` 入 `_auto_fix_provider_base.py`（83 行）；`RegexFixProvider` 入 `_auto_fix_regex.py`（236 行），`ToolBasedFixProvider` 与三工具子类入 `_auto_fix_tools.py`（226 行）。工具类函数内 `import subprocess` 的既有写法保留（模块级导入会触发 F811 重定义告警且无行为收益）。拆分过程允许 lint 驱动的最小修正（未用导入删除、`Any` 导入补齐、守卫解析助手签名标注），不改任何行为语义；
3. **守卫经门面属性动态解析**：`_auto_fix_regex.py` 新增 `_resolve_guard()` 解析助手，调用时 `getattr(门面, "guard_pattern", regex_cache.guard_pattern)` 解析当前守卫 callable，各调用点以标准形态 `guard_pattern(pattern, context)` 执行——门面属性被测试替换即替换守卫行为，未替换时经门面 `__getattr__` 直读 `regex_cache.guard_pattern`。标准形态是机械不变量的要求：结构测试按 AST 调用名计数（`test_redos_structural_coverage`），别名助手 `_guard(...)` 曾使计数归零（远程 CI run 48961373021 实测拦截），故解析与执行分离、执行点保留标准名。门面以模块级 `__getattr__`（返回类型标注为守卫 callable 签名）+ `__dir__` 暴露 `guard_pattern`，`__all__` 不含该名（与拆分前一致）。拒绝「模块类子类重写 `__setattr__`」方案：替换 `sys.modules[__name__].__class__` 是全局副作用，风险远大于动态查询；
4. **门面保留全部公开语义**：`auto_fix.py` 收缩至 451 行——`__all__` 原样（14 符号）、模型与 Provider 四组符号 `X as X` 形式再导出、`AutoFixOrchestrator` / `create_default_orchestrator` / `run_auto_fix` 原样留门面待二级拆、`logging`/`subprocess`/`datetime` 等编排层依赖保留。子模块不反向导入门面（`_auto_fix_regex._resolve_guard` 的函数内导入是唯一例外：运行时经 `sys.modules` 命中的门面模块，与模块加载期循环无关）；
5. **守卫库存清单随真源迁移**：`tests/test_redos_structural_coverage.py` 的 `GUARDED_MODULES` 按「守卫调用点所在文件」计数（AST 枚举 `guard_pattern` 调用、行号比较无未接线点）。一级拆分后两处守卫调用点全在 `_auto_fix_regex.py`、门面零调用点，故将清单条目由 `auto_fix.py: 2` 迁移为 `_auto_fix_regex.py: 2`（含注释说明迁移理由）——机械不变量本身不变（计数下限、行号在先断言原样），只是登记位置跟随真源。远程 CI run 48961373021 实测此迁移必要性：未迁移时 3.12 与治理审计双双红（2 failed / 6048 passed），迁移后随修复提交复验；
6. **基线条目暂留**：门面 451 行虽已低于 500 行上限，但按设计车道两提交路线，编排器二级拆分完成后门面进一步收缩至约 100 行时再删 `.jcode/baseline.json` 中 `tools/scripts/auto_fix.py` 条目，一次收棘轮一步。第（2）步独立提交与 ADR 记录。

## 后果

- ✅ `auto_fix.py` 957 → 451 行，四个数据/Provider 真源模块最大 236 行，全部低于行数上限；一级拆分后门面剩余结构单一（编排器 + 工厂 + 转发钩子），二级拆分边界清晰；
- ✅ 导入方零改动：`hooks_runner` 转发符号、`supply_runner` 的延迟导入与五份测试对 `tools.scripts.auto_fix.*` 的引用路径不变；`python tools/scripts/auto_fix.py` 直跑冒烟通过（`_bootstrap` 双路引导不变）；
- ✅ 守卫替换契约经实测验证：门面属性替换后 `_resolve_guard` 解析到的假实现确被各调用点咨询（`facade override consulted: True`），删除门面属性后 `regex_cache.guard_pattern` 原样（未被改写——从「写回污染」变为「查询面替换」，回滚更干净）；
- ⚠️ `__getattr__` 返回类型标注 `Callable[[str, str], bool]` 在当前 mypy（2.3.0）下对跨模块属性访问触发 known issue（`Callable?` 不可调用 + `INTERNAL ERROR`），`_resolve_guard` 以 `getattr` 动态查询规避静态解析面——属工具链回避而非语义妥协，运行期行为与静态标注一致；
- ⚠️ 编排器仍在门面（451 行），本步不宣称文件达标；基线条目删除、门面二次收缩在第二步提交完成前，第五门禁人审时须以两提交合看。

## 相关决策

- ADR-089：巨型文件拆分模式（真源子模块 + 门面保留语义 + 删基线条目）
- ADR-088：行数阈值棘轮（单源于 `rules_engine.max_lines_per_file`）
- ADR-096：`_common.py` 拆分先例（门面再导出与 patch 面保留）
- ADR-099：`exception_manager` 拆分（同批 P2#2 前序路径）

## 验证

- 定向测试：`tests/test_auto_fix_orchestrator.py` + `test_auto_fix_regex_contract.py` + `test_redos_guard_autofix.py` + `test_p1_2_auto_fix_dispatch.py` 共 64 passed；`tests/test_supply_runner_full.py` 33 passed；
- `ruff check` + `ruff format --check`（门面与四子模块）：All checks passed；
- `mypy`（五文件）：Success，no issues found；
- 直跑冒烟：`python tools/scripts/auto_fix.py` rc=0；`__all__` 14 符号全部可达（缺失列表为空）；
- 远程 CI：首推 run 48961373021 两红（结构库存未随真源迁移 + README 统计未同步），修复提交后以新 run 结果为准。
