# ADR-143: 减部件优先的优化次序与快层双基线目标（停止行数驱动拆分，先收敛部件与信号）

**状态**: 接受
**日期**: 2026-12-15
**影响范围**: `tools/scripts/` 解析器与规则加载双栈、测试口径三处真源（Makefile / run_tests / pytest.ini）；验收口径为完整快层两种计时口径

## 背景

完整快层计时首次完整实测（2026-12-14/15，日志 `.venv/tmp_fastlayer_timing1.log`、`.venv/tmp_fastlayer_serial1.log`、`.venv/tmp_fastlayer_retest1.log`、`.venv/tmp_timing_nocov_serial.log`）：

- 官方并行口径（12 workers 含覆盖率）：5283 passed / 1 skipped，154.53s；
- 串行无并行口径：5283 passed / 1 skipped / 782 deselected，196.78s；
- 串行无覆盖率复测：210.90s，与带覆盖率口径差在测量噪声内——**覆盖率开销 ≈ 0，不是快层慢因；快层慢即总工作量大**（5284 例单机串行均摊约 37ms）。原“<60s”目标在该总工作量下物理不成立，必须先改口径再执行优化。

结构盘点（2026-12-15，含函数级剖析 `.venv/tmp_profile_opt_checker_workers.log`、`.venv/tmp_profile_fill_*.log`）：

- `_resolve_attr` 解析器 17 份手写实现、389 处调用，语义已漂移（最简版 `tools/scripts/_release_resolver.py:16-29` 29 行与完整版 `tools/scripts/_hooks_runner_resolver.py:56-79` 79 行认不认 `__main__` 已不一致）；每拆一文件即新增一份解析器，部件数单调增殖；
- 规则加载双栈并存：`tools/scripts/rules_loader/loader.py:18` 的 `_load_raw_rules`（lru 缓存）与 `tools/scripts/rules_engine/rule_loader.py` 的 `load_rules_for_language`（磁盘缓存+独占锁含 ADR-075 防护）；
- 测试口径三处漂移：`Makefile:85-86` 的 test-fast 裸跑只 `tests/`；`tools/scripts/hooks/_basic_checks_config.py:100-119` 的 run_tests 只传 `tests/`；`pytest.ini` 的 testpaths 含 `tests` 与 `ai-dev-framework/tests` 两路径——官方路径漏跑框架测试；
- 函数级热点：单用例内导入机械开销占大头（`importlib._find_and_load` 累计 1.118s/2.96s），`check_directory` 链与建库 `init_db` 1.777s 次之；`load_rules_for_language` 在 tests/ 73 处直调、无会话级共享（`tests/conftest.py:286` 仅一个会话级夹具）；
- 信号稀释：`tools/scripts` 中 `except Exception` 117 处（102 处带 noqa 压制）、`Any` 1093 处、noqa 全仓 578 处、`type: ignore` 127 处；隐含风险为静默降级（见 `tools/scripts/hooks/_basic_checks_config.py:24,41,57` 返默认值与 `:137` fail-closed 的正确范式对比）。

## 决策

1. **减部件优先于性能与功能**：先做解析器收敛为单一参数化模板、规则加载合一为单栈、测试口径三真源统一；部件数（Python 文件数、解析器份数、加载入口数）今后只降不升，净增长须单独说明。
2. **停行数驱动拆分**：300 行门禁是合规手段不是优化目标；拆分只增部件与解析拷贝。今后拆分触发条件为复杂度或调用关系证据，不以行数本身为由。
3. **快层双基线目标取代 <60s**：并行墙钟 154s → ≤120s、串行总工作量 197s → ≤170s 分阶段降幅，每档以同口径复测为准；五候选文件（自动修复、额外运维、供应链、生成修复、红测门）串行复测均秒级（0.64–7.59s）不动，覆盖率分离经 A/B 实测收益 ≈ 0 不做。
4. **性能手段按证据排序**（第二阶段）：规则模块级只读共享夹具、磁盘缓存按语言只读快照试点（守 ADR-075）、`check_directory` 的存储按 db_path 进程内复用、夹具内导入上移顶层、门面对齐 PEP 562 懒加载；每步先写可变性/失效回归测试再改。

## 后果

正面：

- ✅ 停止负反馈增殖：解析器不再随拆分膨胀；双栈合一消除选栈靠记忆；
- ✅ 目标诚实化：双基线使优化可验收、可归因，不再以改口径关账；
- ✅ 信号可信度回升：口径真源统一后漏跑框架测试被断言测试锁死。

负面：

- ⚠️ 解析器收敛触打桩面：须逐包冒烟验证等价，打桩面行为漂移会以全绿假阳性形式出现；
- ⚠️ 磁盘缓存快照直击 ADR-075 红线：只读快照设计须先行验收，写路径仍回复制。

## 相关决策

- ADR-075：规则磁盘缓存污染防护（快照试点必须守其隔离要求）；
- ADR-078：并行等价性契约（存储复用不得破坏 fork 语义）；
- ADR-092：规则加载可变性记录（共享夹具须深拷贝/只读视图）；
- ADR-103/110：门面解析与单源结论（本 ADR 在其上做份数收敛，不改调用面）；
- ADR-142：豁免与门禁口径（本 ADR 与其把最大文件留在豁免区的既成现实切割，部件数门禁为新增约束）。

## 验证

- 解析器份数：`rg -l 'def _resolve_attr' tools/scripts | wc -l` 由 17 → 1（薄包装形态以模块数计则另记）；
- 加载入口数：`rules_loader` 更新后全仓引用为零或保留最小范围有据；
- 时长：同口径复测并行 ≤120s、串行 ≤170s 且 5283+ 用例全绿（框架测试纳入后用例总数按 collect 口径另报）；
- 漂移：新增断言测试锁定 run_tests 路径与 pytest.ini testpaths 一致。
