---
title: 架构决策记录 (ADR) 索引
description: > 本文件汇总所有架构决策记录，按时间倒序排列。
category: 治理层
tags: ['REST']
difficulty: 基础
reading_time: 10 分钟
updated: 2026-11-21
---

# 架构决策记录 (ADR) 索引

> 本文件汇总所有架构决策记录，按时间倒序排列。

> ⚠️ **历史编号说明**：ADR-001 ~ ADR-004 及变体 001b/002b 已于 2026-11 恢复（重命名归档文件后回归），
> ADR-005/007/008/009 为保留编号（无记录，未复用）；ADR-006 为历史空号（已删除未复用），ADR-040 为 2026-10-02 追补。
> 下方表格覆盖当前磁盘上存在的全部 `ADR-*.md`，从 ADR-001 开始。

---

## ADR 列表

<!-- BEGIN GENERATED ADR INDEX -->

| ID | 标题 | 状态 | 日期 |
|----|------|------|------|
| [[ADR-143-component-convergence|ADR-143]] | 减部件优先的优化次序与快层双基线目标（停止行数驱动拆分，先收敛部件与信号） | ✅ 已接受 | 2026-12-15 |
| [[ADR-142-examples-exemption|ADR-142]] | examples/ 维持在册并显式豁免文件行数门禁（仅豁免文件行数，函数级/安全/类型照查） | ✅ 已接受 | 2026-12-14 |
| [[ADR-141-checker-split|ADR-141]] | checker 拆分（仅 4 函数、`check_directory` 102 行为最长、既有八子模块零触碰、rules_engine 再导出消费面保全） | ✅ 已接受 | 2026-12-13 |
| [[ADR-140-rule-author-split|ADR-140]] | rule_author 拆分（8 函数含 main 按命令/规则详情/入口切分、字符串 patch 29 处以 _rules_dir 为主） | ✅ 已接受 | 2026-12-13 |
| [[ADR-139-rule-registry-split|ADR-139]] | rule_registry 拆分（16 函数含 main 按注册表存储/磁盘缓存/命令切分、替身面 3 处、附带基线函数级 1 条） | ✅ 已接受 | 2026-12-13 |
| [[ADR-138-audit-to-pr-split|ADR-138]] | audit_to_pr 拆分（21 函数按审计执行/行解析/报告格式化/GitHub PR/工作流编排切分、字符串 patch 20 处精确打门面） | ✅ 已接受 | 2026-12-13 |
| [[ADR-137-release-split|ADR-137]] | release 拆分（17 函数含 main 按版本/提交解析/变更日志/命令/入口切分、cmd_version 替身面经门面保全） | ✅ 已接受 | 2026-12-13 |
| [[ADR-136-arch-dependency-graph-split|ADR-136]] | arch/dependency_graph 拆分（3 类 17 定义按模型/图构建/导入解析/分析切分、无字符串 patch 面、经 .arch 导入保全） | ✅ 已接受 | 2026-12-13 |
| [[ADR-135-cmd-check-split|ADR-135]] | cmd_check 拆分（16 函数按域分居含入口 cmd_check、字符串 patch 11 处打门面两加载函数） | ✅ 已接受 | 2026-12-13 |
| [[ADR-134-runner-parsers-split|ADR-134]] | runner_parsers 拆分（13 个 parser 组装函数按域分居、转发惰性映射消费面保全、契约测试直引 _add_dep_graph_parsers） | ✅ 已接受 | 2026-12-13 |
| [[ADR-133-adg-bootstrap-split|ADR-133]] | adg_bootstrap 拆分（15 函数按域分居含 main 双路入口、脚本直跑与模块导入双路保全、无 patch 面） | ✅ 已接受 | 2026-12-13 |
| [[ADR-132-store-split|ADR-132]] | store 拆分（CheckStore 类 16 方法按域分居、8 顶层函数保全、patch 面打门面 CheckStore） | ✅ 已接受 | 2026-12-13 |
| [[ADR-131-auto-fix-split|ADR-131]] | auto_fix 拆分（FIX_PATTERNS 字面量整段迁出、门面同一字典对象与三函数保全、`_auto_fix_*` 再导出面零触碰） | ✅ 已接受 | 2026-12-13 |
| [[ADR-130-basic-checks-split|ADR-130]] | basic_checks 拆分（静态/测试/安全三域按域切分、字符串 patch 73 处门面解析面保全） | ✅ 已接受 | 2026-12-13 |
| [[ADR-129-regex-cache-split|ADR-129]] | regex_cache 拆分（危险模式三簇按域切分、仅 logger 一处 monkeypatch 面、`_resolve_guard` 按 ADR-100 读门面属性） | ✅ 已接受 | 2026-12-13 |
| [[ADR-128-phase-runner-split|ADR-128]] | phase_runner 拆分（别名解析与阶段表按域切分、无字符串 patch 面、钩子门面消费面保全） | ✅ 已接受 | 2026-12-13 |
| [[ADR-127-semantic-checker-split|ADR-127]] | semantic_checker 拆分（四类按图/结果/检查器切分、既有 import_checks 零触碰、public_api 消费面保全） | ✅ 已接受 | 2026-12-13 |
| [[ADR-126-performance-split|ADR-126]] | performance 拆分（四类按模型/缓存/优化器切分、FileCache 类属性替换面待核、perf_benchmark 仅注释提及） | ✅ 已接受 | 2026-12-13 |
| [[ADR-125-sync-issues-split|ADR-125]] | sync_issues 拆分（三类二十余方法含 main 按域切分、既有三子模块零触碰、TYPE_CHECKING 回引保全） | ✅ 已接受 | 2026-12-13 |
| [[ADR-124-misc-runner-split|ADR-124]] | misc_runner 拆分（24 函数无类按 exception/dep-graph 两簇加独立 handler 切分、forwarded 映射键保全） | ✅ 已接受 | 2026-12-13 |
| [[ADR-123-secret-scanner-split|ADR-123]] | secret_scanner 拆分（三类加 scan_secrets 按模型/适配器/入口切分、既有 helpers 回引保全） | ✅ 已接受 | 2026-12-13 |
| [[ADR-122-docker-build-split|ADR-122]] | docker_build 拆分（19 函数按配置/执行/流程三域切分、run_cmd 字符串 patch 经门面解析） | ✅ 已接受 | 2026-12-13 |
| [[ADR-121-config-loader-split|ADR-121]] | config loader 拆分（21 函数无类按解析/转换/装载三域切分、既有合并子模块零触碰、patch 面待枚举） | ✅ 已接受 | 2026-12-13 |
| [[ADR-120-ast-fixer-split|ADR-120]] | ast_fixer 拆分（FixResult/FixReport 与 ASTFixer 留门面、策略域迁子模块、类属性替换面保全） | ✅ 已接受 | 2026-12-13 |
| [[ADR-119-validate-case-study-split|ADR-119]] | validate_case_study 拆分（单类按校验域切混入、双形态导入回退保全、_validate_case_study_scan 既有依赖零触碰） | ✅ 已接受 | 2026-12-13 |
| [[ADR-118-adg-cli-detect-split|ADR-118]] | adg_cli/detect 拆分（20 函数按检测域切分、_load_yaml 硬契约门面保全、detect_language 替身经门面解析） | ✅ 已接受 | 2026-12-13 |
| [[ADR-117-update-ai-tool-matrix-split|ADR-117]] | update_ai_tool_matrix 拆分（ToolMatrixUpdater 按域切混入、路径常量替身经门面解析、_tool_matrix_cli 既有依赖保全） | ✅ 已接受 | 2026-12-13 |
| [[ADR-116-chaos-runner-split|ADR-116]] | chaos_experiment_runner 拆分（单类按实验域切混入、config/client/time 整模块替身经门面解析） | ✅ 已接受 | 2026-12-13 |
| [[ADR-115-validators-cli-split|ADR-115]] | validators/cli 拆分（build_parser 整函数迁子模块、引用形态不变、main 输出语义保全） | ✅ 已接受 | 2026-12-12 |
| [[ADR-114-dashboard-split|ADR-114]] | dashboard 拆分（路由注册域迁子模块、门面留 create_app/main 与 patch 到达面） | ✅ 已接受 | 2026-12-12 |
| [[ADR-113-sc-sbom-split|ADR-113]] | _sc_sbom 拆分（SBOMGenerator 按方法域切混入、组合类留门面保 __module__ 与类调用形态） | ✅ 已接受 | 2026-12-12 |
| [[ADR-112-dependency-graph-split|ADR-112]] | dependency_graph 拆分（DependencyGraph 按方法域切混入、组合类留门面保全名、四小类迁 models） | ✅ 已接受 | 2026-12-12 |
| [[ADR-111-adg-cli-check-split|ADR-111]] | adg_cli/check 拆分（收集/逐文件/并行三域切分、并行异常语义保全、guard 登记迁移） | ✅ 已接受 | 2026-12-12 |
| [[ADR-110-hooks-runner-split|ADR-110]] | hooks_runner 拆分（注册表与别名留门面、处理器域迁子模块、patch 面经门面解析） | ✅ 已接受 | 2026-12-12 |
| [[ADR-109-update-stats-tracked-count|ADR-109]] | update_stats 文档计数改 tracked 口径（消除本地/CI 统计漂移假绿） | ✅ 已接受 | 2026-12-12 |
| [[ADR-108-quality-gate-split|ADR-108]] | quality_gate 巨型拆分（按类分域子模块、门面 __all__ 保全、Engine 贴限与 patch 面复核留痕） | ✅ 已接受 | 2026-12-12 |
| [[ADR-107-case-quality-split|ADR-107]] | _case_quality 巨型拆分（CaseStudyQualityAnalyzer 按域切混入、组合类留门面保 __module__） | ✅ 已接受 | 2026-12-12 |
| [[ADR-106-rule-loader-split|ADR-106]] | rule_loader 巨型拆分（危险模式校验/缓存/加载/合并四分、门面保 patch 面与可变状态单真源） | ✅ 已接受 | 2026-12-12 |
| [[ADR-105-ai-quality-gate-split|ADR-105]] | ai_quality_gate 巨型拆分（五检查/收集/输出/核心四分、门面保留 main 与 MAX_FILE_LINES 转发） | ✅ 已接受 | 2026-12-12 |
| [[ADR-104-ast-walkers-split|ADR-104]] | _ast_walkers 巨型拆分（三类 walkers 按域迁入子模块、门面再导出保 ast_parser 导入面） | ✅ 已接受 | 2026-12-12 |
| [[ADR-103-supply-runner-split|ADR-103]] | supply_runner 巨型拆分（1442 行九域切分、门面保全 patch 面、基线条目删除） | ✅ 已接受 | 2026-12-12 |
| [[ADR-102-auto-fix-split-addendum|ADR-102]] | auto_fix 二级拆分补遗（核心混入拆至 300 行内、Any 守卫死代码清理，基线条目保持删除） | ✅ 已接受 | 2026-12-12 |
| [[ADR-101-auto-fix-split-step2|ADR-101]] | auto_fix 二级拆分（编排器 core/strategies 混入 + 门面收缩至 127 行，删基线条目） | ✅ 已接受 | 2026-12-12 |
| [[ADR-100-auto-fix-split-step1|ADR-100]] | auto_fix 一级拆分（模型/Provider 四真源模块 + 门面保留，编排器留门面待二级拆） | ✅ 已接受 | 2026-12-12 |
| [[ADR-099-exception-manager-split|ADR-099]] | exception_manager 按类拆分（四真源模块 + 门面保留） | ✅ 已接受 | 2026-12-12 |
| [[ADR-098-python-error-handling-spec|ADR-098]] | Python 错误处理规范（宽捕获收窄、失败留痕与降级可见） | ✅ 已接受 | 2026-12-12 |
| [[ADR-097-broad-except-narrowing|ADR-097]] | 宽捕获收窄与 `BLE001`/`SIM`/`S110`/`S112` 分批入禁 | ✅ 已接受 | 2026-12-12 |
| [[ADR-096-common-split|ADR-096]] | `_common.py` 按区段拆分，七个真源模块 + 转发壳 | ✅ 已接受 | 2026-12-11 |
| [[ADR-095-config-loader-single-source|ADR-095]] | 配置加载单源，`_config_loader` 联合合并为真源 | ✅ 已接受 | 2026-12-11 |
| [[ADR-094-path-root-single-source|ADR-094]] | 路径锚定唯一实现，`_paths` 为真源、旧名保留转发 | ✅ 已接受 | 2026-12-11 |
| [[ADR-093-git-changed-files-single-source|ADR-093]] | 增量变更文件获取唯一实现，`_common.git_changed_files` 为真源 | ✅ 已接受 | 2026-12-11 |
| [[ADR-092-rule-loading-single-source|ADR-092]] | 规则加载唯一实现，引擎为真源、合并语义单源、文件级语言探测单源 | ✅ 已接受 | 2026-12-11 |
| [[ADR-091-gate-entry-single-source|ADR-091]] | 门禁入口单源化，编排唯一、判定降为被调用库、阈值与基线各一处真源 | ✅ 已接受 | 2026-12-11 |
| [[ADR-090-jcode-scripts-into-package|ADR-090]] | `.jcode/scripts` 游离层迁入包内，入口保留转发壳 | ✅ 已接受 | 2026-12-11 |
| [[ADR-089-split-domain-checks|ADR-089]] | 拆分 hooks/domain_checks.py 以落实单文件 300 行限制 | ✅ 已接受 | 2026-12-01 |
| [[ADR-088-file-length-ratchet|ADR-088]] | 单文件 300 行限制以棘轮方式接入 quality-gate | ✅ 已接受 | 2026-12-01 |
| [[ADR-087-governance-hardening-and-atomic-agent-queue|ADR-087]] | 治理加固、统计单一来源与多 Agent 队列原子持久化 | ✅ 已接受 | 2026-11-30 |
| [[ADR-086-adr-number-reserved-ranges|ADR-086]] | ADR 编号保留段 | ✅ 已接受 | 2026-11-21 |
| [[ADR-085-archive-not-in-moc|ADR-085]] | 归档层不纳入 MOC 导航 | ✅ 已接受 | 2026-11-21 |
| [[ADR-084-config-toml-resilience|ADR-084]] | pyproject.toml 配置加载的链式调用容错 | ✅ 已接受 | 2026-08-27 |
| [[ADR-083-sys-path-shadowing|ADR-083]] | 防范 sys.path 顺序导致的模块遮蔽 | ❌ 已废弃 | 2026-08-27 |
| [[ADR-082-adg-check-uses-checkstore-cache|ADR-082]] | adg check 引入 CheckStore 文件级增量缓存 | ✅ 已接受 | 2026-11-12 |
| [[ADR-081-auto-fix-must-only-change-reported-occurrence|ADR-081]] | 自动修复必须只改上报的那一处命中 | ✅ 已接受 | 2026-11-12 |
| [[ADR-080-canonical-rule-id-prefix|ADR-080]] | 规则 ID 前缀必须来自共享规范映射，不得由语言名截断推导 | ✅ 已接受 | 2026-10-28 |
| [[ADR-079-scripts-must-bootstrap-repo-root|ADR-079]] | 可直接执行的脚本必须自行引导仓库根到 sys.path | ✅ 已接受 | 2026-10-10 |
| [[ADR-078-check-failure-must-be-error-issue|ADR-078]] | worker 崩溃必须变成 error 级 Issue，不得静默剔除文件 | ✅ 已接受 | 2026-10-05 |
| [[ADR-077-dry-run-must-not-mean-early-exit|ADR-077]] | "不写盘"与"提前退出"是两个语义，不得复用同一个布尔 | ✅ 已接受 | 2026-10-05 |
| [[ADR-076-parallel-worker-none-observable|ADR-076]] | worker 返回 None 与抛异常同等不可见，并行路径必须一并留痕 | ✅ 已接受 | 2026-10-04 |
| [[ADR-075-rules-disk-cache-cross-process-lock|ADR-075]] | 规则磁盘缓存必须跨进程加锁并原子写 | ✅ 已接受 | 2026-10-04 |
| [[ADR-074-worker-failure-must-be-observable|ADR-074]] | worker 失败不得静默丢结果，必须留下可追溯痕迹 | ✅ 已接受 | 2026-10-03 |
| [[ADR-073-test-isolation-cross-process-locks|ADR-073]] | 测试改写受控仓库文件必须跨进程互斥，且优先做到不碰工作区 | ✅ 已接受 | 2026-10-03 |
| [[ADR-072-auto-fix-verify-syntax-before-write|ADR-072]] | auto-fix 写盘前必须校验语法，且拒绝时不得声称已修复 | ✅ 已接受 | 2026-10-03 |
| [[ADR-071-directory-exit-code-on-rejection|ADR-071]] | 目录模式存在文件被拒时必须以非零退出 | ✅ 已接受 | 2026-10-03 |
| [[ADR-070-verify-syntax-before-writing|ADR-070]] | 写盘前必须校验修复结果的语法 | ✅ 已接受 | 2026-10-03 |
| [[ADR-069-auto-fix-must-not-break-syntax|ADR-069]] | 自动修复不得产出无法解析的代码 | ✅ 已接受 | 2026-10-03 |
| [[ADR-068-ast-fix-must-separate-found-from-applied|ADR-068]] | ast-fix 报告必须区分"发现"与"已应用" | ✅ 已接受 | 2026-10-03 |
| [[ADR-067-auto-safe-means-semantically-safe|ADR-067]] | auto_safe 只授予语义安全的改写 | ✅ 已接受 | 2026-10-03 |
| [[ADR-066-ast-fixer-must-persist-fixes|ADR-066]] | ASTFixer 报告的修复必须真正落盘 | ✅ 已接受 | 2026-10-03 |
| [[ADR-065-missing-path-must-fail|ADR-065]] | 路径不存在必须显式失败，禁止空集合假绿灯 | ✅ 已接受 | 2026-10-03 |
| [[ADR-064-semantic-degradation-must-be-visible|ADR-064]] | 语义检查降级必须可见，禁止 fail-open | ✅ 已接受 | 2026-10-03 |
| [[ADR-063-tree-sitter-per-language-import|ADR-063]] | tree-sitter 导入必须按语言粒度容错 | ✅ 已接受 | 2026-10-02 |
| [[ADR-062-fail-open-detector-validates-executability|ADR-062]] | fail-open 检测器必须校验"可执行性"，而非匹配错误关键词 | ✅ 已接受 | 2026-10-02 |
| [[ADR-061-context-header-outside-rolling-window|ADR-061]] | CONTEXT.md 固定头部必须独立于滚动窗口，且校验不得 fail-open | ✅ 已接受 | 2026-10-02 |
| [[ADR-060-adr-generator-non-interactive|ADR-060]] | adr_generator 必须能在非交互环境工作 | ✅ 已接受 | 2026-10-01 |
| [[ADR-059-security-patterns-dual-implementation|ADR-059]] | 安全模式两套实现并存是刻意设计，不做合并 | ✅ 已接受 | 2026-10-01 |
| [[ADR-058-context-sync-dual-implementation|ADR-058]] | context-sync 双实现并存是刻意设计，不做合并 | ✅ 已接受 | 2026-10-01 |
| [[ADR-057-ci-heartbeat-outside-ci|ADR-057]] | CI 静默失效根因确认 + 心跳检测器必须跑在 CI 之外 | ✅ 已接受 | 2026-09-29 |
| [[ADR-056-phase-36-complexity-gate|ADR-056]] | Phase 36 cc 门禁落地 + 18 个 ≥10cc 函数全量拆分 | ✅ 已接受 | 2026-09-17 |
| [[ADR-055-phase-35-file-split|ADR-055]] | Phase 35 大文件 facade 拆分（6 文件 <850 行） | ✅ 已接受 | 2026-09-15 |
| [[ADR-054-phase-34-dedup-common|ADR-054]] | Phase 34 跨文件重复函数抽取至 _common.py | ✅ 已接受 | 2026-09-15 |
| [[ADR-053-phase-33b13-check-directory-skipped|ADR-053]] | Phase 33b-13 check_directory 不再静默过滤 skipped 文件 | ✅ 已接受 | 2026-09-05 |
| [[ADR-052-phase-33b12-skipped-report-fix|ADR-052]] | Phase 33b-12 report_generator skipped 文件契约修复 | ✅ 已接受 | 2026-09-05 |
| [[ADR-051-phase-33b10-total-lines-fix|ADR-051]] | Phase 33b-10 ComplexityMetrics.total_lines 真实填充 | ✅ 已接受 | 2026-09-05 |
| [[ADR-050-phase-33b9-ast-parser-monster-e2e|ADR-050]] | Phase 33b-9 ast_parser monster.py 端到端契约验证 | ✅ 已接受 | 2026-09-05 |
| [[ADR-049-phase-33b8-ast-parser-multilang-iterative|ADR-049]] | Phase 33b-8 ast_parser 多语言 walk 与 complexity 迭代化扩展 | ✅ 已接受 | 2026-09-05 |
| [[ADR-048-phase-33b7-ast-parser-recursion-safety|ADR-048]] | Phase 33b-7 ast_parser 深度 AST 安全 (消除 RecursionError) | ✅ 已接受 | 2026-09-05 |
| [[ADR-047-phase-33b6-secret-scanner-scanned-files|ADR-047]] | Phase 33b-6 secret_scanner scanned_files 字段修复 | ✅ 已接受 | 2026-09-05 |
| [[ADR-046-phase-33b5-ast-parser-import-fix|ADR-046]] | Phase 33b-5 ast_parser import 解析 bug 修复 | ✅ 已接受 | 2026-09-05 |
| [[ADR-045-phase-33b3-4-semantic-rules-integration|ADR-045]] | Phase 33 子任务 33b-3/4 semantic_rules 集成测试 | ✅ 已接受 | 2026-09-05 |
| [[ADR-044-phase-33b2-semantic-rules-eval|ADR-044]] | Phase 33 子任务 33b-2 semantic_rules rule eval 补测 | ✅ 已接受 | 2026-09-05 |
| [[ADR-043-phase-33b1-semantic-rules-pure|ADR-043]] | Phase 33 子任务 33b-1 semantic_rules 纯函数覆盖 | ✅ 已接受 | 2026-09-05 |
| [[ADR-042-phase-33a4-ast-parser-lru-snapshot|ADR-042]] | Phase 33 子任务 33a-4 ASTParser LRU/snapshot 补测 | ✅ 已接受 | 2026-09-04 |
| [[ADR-041-phase-33a3-semantic-checker-public-api|ADR-041]] | Phase 33 子任务 33a-3 semantic_checker 公开 API 集成补测 | ✅ 已接受 | 2026-09-04 |
| [[ADR-040-phase-33a2-semantic-checker-private|ADR-040]] | Phase 33 子任务 33a-2 semantic_checker 私有方法覆盖 | ✅ 已接受 | 2026-09-03 |
| [[ADR-039-phase-33a1-semantic-checker-pure|ADR-039]] | Phase 33 子任务 33a-1 semantic_checker 纯函数覆盖 | ✅ 已接受 | 2026-09-03 |
| [[ADR-038-optimization-scan|ADR-038]] | 项目可优化内容分析 (全面扫描) | ✅ 已接受 | 2026-09-03 |
| [[ADR-037-setup-cfg-removal|ADR-037]] | setup.cfg 与 pyproject.toml mutmut 配置冲突修复 | ✅ 已接受 | 2026-09-03 |
| [[ADR-036-phase-33-planning|ADR-036]] | Phase 33 启动规划 - semantic_checker/semantic_rules 补测 | ✅ 已接受 | 2026-09-03 |
| [[ADR-035-public-api-actual-mapping|ADR-035]] | Phase 32 子任务 2e 实际公开 API 调研 | ✅ 已接受 | 2026-09-03 |
| [[ADR-034-yaml-merge-test-and-shared-ref|ADR-034]] | Phase 32 子任务 2d yaml/merge 覆盖 + 真实发现 | ✅ 已接受 | 2026-09-02 |
| [[ADR-033-rules-hash-mock-design|ADR-033]] | Phase 32 子任务 2c rules_hash mock 设计 | ✅ 已接受 | 2026-09-02 |
| [[ADR-032-disk-cache-mock-design|ADR-032]] | Phase 32 子任务 2b disk_cache mock 设计决策 | ✅ 已接受 | 2026-09-02 |
| [[ADR-031-test-permission-root-skip|ADR-031]] | test_rule_loader_file_hash 权限测试 root 跳过决策 | ✅ 已接受 | 2026-09-02 |
| [[ADR-030-phase-32-subtask-decomposition|ADR-030]] | Phase 32 启动 - rule_loader.py 补测子任务分解 | ✅ 已接受 | 2026-09-02 |
| [[ADR-029-phase-32-rule-loader-plan|ADR-029]] | Phase 32 rule_loader.py 覆盖率补测规划 | ✅ 已接受 | 2026-09-02 |
| [[ADR-028-regex-cache-test-and-bugfix|ADR-028]] | regex_cache iter_cached 修复 + 覆盖率补测 | ✅ 已接受 | 2026-09-02 |
| [[ADR-027-phase-30-rules-yml-first-intercept|ADR-027]] | Phase 30 双层防护主动拦截 .adg/rules.yml 污染事件 | ✅ 已接受 | 2026-09-02 |
| [[ADR-026-phase-30-hooks-json-integrity|ADR-026]] | Phase 30 .jcode/hooks.json fail-open 检测脚本 | ✅ 已接受 | 2026-09-01 |
| [[ADR-025-phase-30-rules-yml-on-merge|ADR-025]] | Phase 30 .adg/rules.yml 完整性 on_merge 双层防护 | ✅ 已接受 | 2026-09-01 |
| [[ADR-024-phase-29-mutmut-baseline|ADR-024]] | Phase 29 mutmut 突变测试基线 + 配置修正 | ✅ 已接受 | 2026-09-01 |
| [[ADR-023-phase-29-py-file-leak-misclassification|ADR-023]] | Phase 29 py-file-leak 误报识别 | ✅ 已接受 | 2026-09-01 |
| [[ADR-022-phase-28-empty-except-and-rules-recovery|ADR-022]] | Phase 28 空 except 治理原则 + .adg/rules.yml 恢复 | — | — |
| [[ADR-021-py-n-plus-one-profile-verdict|ADR-021]] | Phase 27 py-n-plus-one profile 验证结论 | — | — |
| [[ADR-020-phase-26-close-and-phase-27-handoff|ADR-020]] | Phase 26 收口与 Phase 27 移交 | — | — |
| [[ADR-019-phase-26-typo-cleanup|ADR-019]] | Phase 26 adg 误报再清理 | — | — |
| [[ADR-018-adg-rules-batch-downgrade|ADR-018]] | adg 规则批量降级总结 | — | — |
| [[ADR-017-py-log-print-downgrade|ADR-017]] | py-log-print 误报降级为 info | — | — |
| [[ADR-016-close-pending-adrs|ADR-016]] | 关闭 4 个长期未决 ADR (005/007/008/011) | 已通过 (2026-08-29) | — |
| [[ADR-015-pytest-xdist-race-condition|ADR-015]] | pytest-xdist race condition 接受现状 | ✅ 已接受 | — |
| [[ADR-014-checker-directory-complexity-refactor|ADR-014]] | 拆分 `check_directory` 复杂度炸弹 | ✅ 已接受 | — |
| [[ADR-013-pytest-xdist-coverage-known-issue|ADR-013]] | 覆盖率报告"假 0%" 现象 | ✏️ 已修订 | — |
| [[ADR-012-vector-rag-not-core|ADR-012]] | 向量 RAG 不作为 ai_developer_growth 检索核心 | ✅ 已接受 | — |
| [[ADR-011-phase18-ai-native-dialogue-community-cleanup|ADR-011]] | Phase 18 - 对话界面、社区案例清理、AI-Native 生态完善 | 已拆分关闭 (2026-08-29) | — |
| [[ADR-010-community-growth-infrastructure|ADR-010]] | P2 社区增长基础设施 | ✅ 已通过 | — |
| [[ADR-004-agent-collaboration-model|ADR-004]] | 多 Agent 协作模型与编排模式 | 已通过 | 2026-07-18 |
| [[ADR-003-quality-gate-system|ADR-003]] | 四道质量门禁系统设计 | 已通过 | 2026-07-18 |
| [[ADR-002-knowledge-first-restructure|ADR-002]] | 知识优先重构——项目定位重定向 | 已通过 | 2026-07-18 |
| [[ADR-002b-refactor-validate-language-rules|ADR-002b]] | 重构 validate_language_rules.py 模块化 | 已通过 | 2026-07-23 |
| [[ADR-001-enhanced-git-analyzer|ADR-001]] | 增强 Git 变更解析的鲁棒性 | 已通过 | — |
| [[ADR-001b-language-rules-engine-architecture|ADR-001b]] | 语言规则引擎架构设计 | 已通过 | 2026-07-23 |

<!-- END GENERATED ADR INDEX -->

---

## ADR 模板

新建 ADR 请复制以下模板，保存为 `docs/adr/ADR-{ID}-{title}.md`：

```markdown
# ADR-{ID}: {标题}

## 状态
{草稿 | 已通过 | 已废弃 | 已取代}

## 上下文
{描述问题背景和约束条件}

## 决策
{描述选择的方案和理由}

## 影响
{描述决策带来的正面和负面影响}

## 相关 ADR
- {如有依赖或取代关系，列出相关 ADR}
```

---

## 编号规则

- 格式: `ADR-{三位数字}-{简短标题}`
- 递增编号: ADR-001, ADR-002, ...
- 标题使用 kebab-case: `ADR-002-add-caching-layer`

---

## 创建流程

1. 识别需要记录的架构决策
2. 复制上方模板
3. 填写四部分内容
4. 提交 PR，等待评审
5. 合并后更新本索引

---

*本索引随新增 ADR 时更新。最后更新: 2026-12-12*
