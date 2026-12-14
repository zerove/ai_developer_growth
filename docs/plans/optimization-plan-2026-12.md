---
title: ai_developer_growth 优化方案（基于 2026-12-13 客观评估）
category: planning
tags: [optimization, quality-gates, ci, architecture]
difficulty: 中级
created: 2026-12-13
status: proposed
---

# 优化方案

> 依据 2026-12-13 对仓库的实测评估（结构、规模、doctor、测试子集、CI 配置）制定。
> 每项优化都给出：问题证据、改法、验收标准、风险。阶段按依赖排序，P0 不依赖前置项可立即执行。

## 0. 基线（实测，非文档自述）

| 维度 | 实测 |
|---|---|
| tracked Python | 1107 文件 / 约 167k 行（tools 70k、tests 66.5k、examples 24.7k、framework（ai-dev-framework）3.2k；其余目录约 3.0k） |
| 测试 | tests/ 320 个文件；`pytest --collect-only` 120s 超时未完成；子集 53 用例 63s 全过 |
| 大文件 | >300 行共 95 个；>500 行 4 个；tools/scripts 内 >300 行 0 个、>500 行 0 个（上限压至 300 行）；tools/ 全域 >300 行仅 1 个（tools/lsp/server.py 536 行） |
| CI | 40 个 workflow 文件，其中 22 个是 reusable job（`workflow_call`），真入口只有 ci.yml 等 5 个 push 触发文件；34 个文件无 push/PR 触发 |
| 门禁自检 | `hooks_runner doctor` 全绿（exit 0），pip-audit 未装为唯一降级项 |
| 覆盖阈值 | `[tool.adg] cov_min=80`、`branch_cov_min=75`，单一来源 |
| 提交 | 1141 次，近 90 天 571 次；单一作者占 89% |

> 数据刷新日期：2026-12-14（波八收尾提交 a32d7db 之后；ADR-136~141 完成后 tools 超限清零）。本次仅刷新 tracked Python 文件数/行数分目录统计、tests 文件数、大文件口径，其余基线维度沿用 2026-12-13 评估。刷新命令：`git ls-files '*.py' | wc -l`（文件数）、`git ls-files '*.py' | xargs wc -l`（总行数）、按 `tools/ tests/ examples/ ai-dev-framework/` 前缀分别复跑同口径；大文件：`git ls-files 'tools/scripts/*.py' 'tools/scripts/**/*.py' | sort -u | xargs wc -l | awk '$1>300'`（同样口径替换 >500 复核）。

## 1. P0：止血类（1 周内，低风险）

### 1.1 补齐 CHANGELOG 并接入门禁

> **处置状态（2026-12-13，已处置，待人工核对后提交）**：已按实测范围回补 `## [Unreleased 里程碑] 更新日志回补 (2026-12-13)`（位于 Unreleased 之后、`## [2.24.0]` 之前，共 133 条，覆盖 `v2.24.0..HEAD` 全量提交主题原文），并在 Unreleased 顶部加历史回补注记（ADR-077 原文未动）；`.github/workflows/docs-governance.yml` 的 Docs Governance Gates 已加最新 tag 与 `## [<ver>]` 对应检查（checkout 补 `fetch-depth: 0`/`fetch-tags: true`）。负向验证：真实最新 tag `v2.24.0` 通过（exit 0），伪版本 `9.99.9` 失败（exit 1）。注：本条回补口径为 v2.24.0 以来 133 个提交，与本节原文“571 次提交/停在 11-12”为计划编写时的旧口径不一致，已以当前实测为准，历史版本段落与全部 tag 的逐一对齐仍需人工核对。全部 41 个 tag 逐一对齐：仅 v2.5.0 历史 tag 无对应章节（既存缺口，非本轮引入），最新 tag 检查只守‘最新 tag 有章节’，历史缺口留待版本整理时回补。

- **证据**：CHANGELOG.md 停在 11-12，之后 571 次提交未同步；tag 已到 v2.9.x 与 changelog 对不上。
- **改法**：按 tag 区间回补 v2.10.0 以来条目（从 git log 生成初稿，人工核对）；CI 增加检查：新 tag 存在但 CHANGELOG 无对应版本段落时失败（docs-governance workflow 内加一步即可，不新开 workflow）。
- **验收**：`grep -c '^## \[' CHANGELOG.md` 与 `git tag` 数量偏差 ≤1；删除某版本段落做负向测试，docs-governance 失败。
- **风险**：回补范围大，建议用 `git log --since=<tag日期> --format='%s'` 生成清单后人工删噪，不要写自动生成脚本进门禁（生成器本身也要维护）。

### 1.2 本地环境补齐 pip-audit 一致性

- **证据**：doctor 显示 pip-audit 未安装，security 门禁降级跳过；CI 装了 pip-audit，本地与远端口径不一致（正是 ADR-057 的失效模式）。
- **改法**：把 `pip-audit` 加入 `requirements-dev.txt` 并本地安装，使 doctor 该项转绿；或在 doctor 中把它改成必需项与 CI 对齐。
- **验收**：`make doctor` 全项 ✅；故意装一个已知漏洞包版本，security 门禁能报出。
- **风险**：极低。`pip-audit` 需要联网查漏洞库，离线环境会失败，门禁脚本需区分“离线”与“有漏洞”两种退出。
- **处置状态（2026-12-13 已处置）**：`pip-audit>=2.7.0` 已追加至 `requirements-dev.txt`（第 19 行）与 `pyproject.toml` 的 `dev-core`、`dev` 两组（与 CI 的核心开发工具同组）；本地 `.venv` 已实装 `pip-audit 2.10.1`（`pip-audit --version` 退出码 0），doctor 该项转绿。security 门禁三态区分已落地（`tools/scripts/hooks/_basic_checks_config.py` 的 `run_security` + `_is_pip_audit_network_failure`）：未安装→降级跳过并标注「未安装」；离线/网络失败→标注「疑似离线」降级跳过；检出漏洞→失败。**语义变化明示**：此前离线失败会使 security 门禁整体失败，现离线同样降级跳过（不变红），以免无网环境全红；漏洞检出仍是失败，判别力不降。实测依据：pip-audit 2.10.1 源码只有退出码 0/1，漏洞（`Found N known vulnerabilities`）与网络失败（`Could not connect to ... vulnerability feed` / `your network may be blocking this service`，实测退出码同为 1）不能靠退出码区分，故按输出文本分流。

### 1.3 固定 pytest-timeout 的本地声明一致性

- **证据**：本机跑测试出现 `Unknown config option: timeout` 警告；pytest.ini 已设 `timeout=300` 且两处依赖都声明了 pytest-timeout，但本地环境未装（或装在另一 venv）。
- **改法**：本地用项目 venv 运行测试（Makefile 的 `$(PYTHON)` 已指向 .venv）；在 `make doctor` 中增加 pytest-timeout 存在性检查，避免再次静默降级。
- **验收**：`pytest tests/test_adg_cli_smoke.py -q` 无 Unknown config 警告；doctor 新增项输出 ✅。
- **风险**：低。注意不要把系统 mise 的 python3.12 与项目 .venv 混用（本次评估正踩了此坑）。
- **关闭标注（2026-12-13 已关闭）**：实测本地已装好，无需改代码。`requirements-dev.txt:18` 已有 `pytest-timeout==2.3.1`，`.venv/bin/python -c "import pytest_timeout"` 导入成功（退出码 0，模块位于 `.venv/lib/python3.11/site-packages/pytest_timeout.py`）；`pyproject.toml` 的 `dev-core`/`dev` 组亦已声明 `pytest-timeout>=2.1.0`。先前 `Unknown config option: timeout` 警告系误用系统 Python/另一 venv 所致，与本项无关，已按「用项目 .venv」口径消解。

## 2. P1：测试提速（2-3 周，最高 ROI）

### 2.1 根因

- tests/ 下 92 个文件使用 subprocess 起真实进程（真实-process e2e），每次调用冷启动解释器 + 导入整条 adg_cli 链。
- 实测：test_adg_cli_smoke.py（约 28 用例）+ test_adg_bootstrap_unit.py（25 用例，纯导入级）合计 63s，其中 smoke 占绝大部分；全量 collect 120s 超时主因是 320 个文件的导入期副作用（conftest 顶层导入 EnhancedTFIDF、`sys.path` 注入、两条 autouse fixture 每用例重定向缓存）。
- pytest.ini 已有 `slow`/`integration` marker，但未被实际分级使用，`make test-fast` 只是事后补丁。

### 2.2 改法：三层分级，默认快、门禁全

| 层 | 内容 | 执行时机 | 目标耗时 |
|---|---|---|---|
| L1 unit | 纯导入级单元测试（不起子进程） | 本地默认、`make test` | <60s |
| L2 smoke | 子进程型 CLI smoke，每文件保留但标记 `slow` | push 门禁（ci.yml） | 现状可接受（并行） |
| L3 integration | 真实仓库扫描类集成测试，标记 `integration` | nightly + release 前 | 不设上限 |

具体动作：

1. 给 92 个 subprocess 型文件统一加 `pytestmark = pytest.mark.slow`（脚本批量加，按文件头注释区分“真实进程 e2e”定位，只给真起进程的加）；单元文件保持无标记。
2. `make test` 默认 `-m "not slow"`，新增 `make test-full` 跑全部；ci.yml 的 jobs-tests 保持全量不变（门禁不降级）。
3. conftest 顶层导入延迟化：EnhancedTFIDF 改为 fixture 内导入或 `pytest.importorskip` 保护，避免 collect 期拉起全部依赖；两个 autouse fixture 保留（ADR-075 的污染防护不可退），但评估能否用 session 级 fixture 替代 per-test 的 tmp_path 重定向（monkeypatch 环境变量本身很便宜，大头是 rule_loader 的磁盘缓存重建，需实测再动）。
4. L1 禁止项写进 AGENTS.md：单元测试禁止 `subprocess.run([sys.executable, ...])`，e2e 一律进 L2。

### 2.3 验收

- `make test`（L1）本地 <60s 且全绿；
- `pytest tests/ -m slow --collect-only -q` 数量与 L2 清单一致（92 文件量级）；
- ci.yml 全量行为不变：随机抽 3 个 workflow 的 pytest 命令参数与改动前一致；
- 连续两次 `make test` 结果一致（无顺序依赖污染，验证 ADR-075 防护未被破坏）。

### 2.4 风险

- 批量加 marker 时误伤：给纯单元文件加 slow 会导致本地漏跑。用 `grep -l subprocess` 的清单人工过一遍再加，不要全量脚本一键执行。
- coverage 门禁（cov_min 80）在 L1 模式下必然不达标，`make test` 不得再“始终产出覆盖率报告”冒充全量：覆盖率只在 test-full 与 CI 计算，L1 运行时显式 `--no-cov` 并在输出里标注“覆盖率未测”。

## 3. P1：大文件存量清零（与 ADR-101~108 同节奏，4-6 周）

> 更正注记（2026-12-14 数据刷新）：tools/scripts 超限已清零（>300 行 0 个、>500 行 0 个，上限压至 300 行），本节后续仅适用于 examples/framework（ai-dev-framework）等非 tools 范围；下文 TOP 文件清单与「>300 行 130 个」等存量描述为 2026-12-13 评估口径，已过时，不再代表当前状态，保留仅作历史依据。tools/ 内唯一残留超限为 tools/lsp/server.py（536 行），不在 scripts 范围内，按本节规则另行处置。

### 3.1 现状与入口

- >300 行 130 个，但只有 17 个 >500 行；真正影响维护的是 TOP 高频文件：`tools/scripts/hooks_runner.py`（814)、`quality_gate.py`（662)、`_sc_sbom.py`（640)、`adg_cli/check.py`（635)、`dependency_graph.py`（581)、`rules_engine/dashboard.py`（572)、`tools/lsp/server.py`（536)。
- 近期 ADR-101~108 已在按此节奏拆分（auto_fix、supply_runner、_ast_walkers、rule_loader、quality_gate)，模式被验证可行：拆分 + 收敛门面 + 删基线条目。

### 3.2 执行规则（沿用已验证模式，写成清单）

每文件一个 PR：

1. 按职责域拆分（不按行数平均切），门面文件只保留转发与公共 API；
2. 被拆文件原路径保留，import 路径不变（外部调用方零改动）；
3. 拆完同步删除 `.jcode/baseline.json` 中对应条目（doctor 显示基线现有 46 文件 57 存量问题，逐项销账）；
4. 拆分 PR 只许移动代码，不许改行为；行为改动另开 PR（参考 ADR-104 的三域拆分口径）；
5. examples 的大文件（`ai-navigation/chat_interface.py` 931 行）单独处理：示例代码不拆，改在文件头注明“示例豁免：教学完整性优先”，并从 300 行门禁里显式排除（现在门禁对 examples 的口径未声明，导致 13 个超标示例一直挂账）。

### 3.3 验收

- `git ls-files '*.py' | xargs wc -l | awk '$1>300'` 中 tools/ 部分清零（examples 豁免项除外）；
- doctor 基线计数从 57 一路降到可接受阈值以下后，把基线警告升为失败（防回潮）；
- 每批拆分后 `make test`（L1）+ adg check 全绿。

### 3.4 风险

- 拆分动到规则引擎核心（rule_loader、dashboard）时，历史行为以现有测试为准，禁止顺手“优化”逻辑；
- 门面收敛时新旧两套导入路径的模块对象分裂问题（conftest 已记录的双模块实例坑），拆分后必须跑一次全量 collect 确认无重复模块警告。

## 4. P2：CI 配置面收敛（3-4 周，防配额静默死亡）

### 4.1 现状辨析（重要更正）

40 个 workflow 文件中，22 个是 reusable job（`workflow_call`，被 ci.yml 等调用，不单独烧配额）；真消耗 Actions 配额的是入口文件：ci.yml（22 job + nightly 全矩阵）、docs-governance、deploy-docs、community-case-pr、release 等 5 个 push/PR 触发入口。34 个“仅 workflow_dispatch”的数字里混了 reusable 文件，真孤儿入口约个位数（adg-governance、adg-quality-report、adg-scan、ai-native-sdlc、mutation-testing、quality-trends 等）。

### 4.2 改法

1. **孤儿入口三选一处置**：每个 workflow_dispatch-only 的入口文件必须在文件头声明去留：(a) 并入 ci.yml 的某个 job；(b) 降为 reusable 只被真实入口调用；(c) 删除。无声明者在下一轮清理中删除（先在 PR 里列清单跑一遍 check-run 记录，确认近 90 天无实际手动运行再删）。
   > **处置标注（2026-12-14 清单实测，本轮只备证不删）**：40 个 workflow 精确形态为 reusable（workflow_call）22 个、入口 18 个；其中仅 workflow_dispatch 的真手动入口 5 个（adg-governance、adg-quality-report、adg-scan、ai-native-sdlc、example-ci-template），其余被粗分误纳者实带 schedule/workflow_run/release 触发（advanced-governance、audit-to-pr、mutation-testing、quality-trends、scheduled-governance、slsa-provenance、supply-chain-review），均未被任何入口以 workflow_call 间接调用（grep `uses:` 全仓实测，无伪孤儿）。12 个入口文件头已加去留声明。近 90 天运行次数（gh api `actions/workflows/{id}/runs?created=>=2026-09-15`，仓库 zerove/ai_developer_growth）：adg-governance 0、adg-quality-report 0、adg-scan 1、ai-native-sdlc 0、example-ci-template 0（模板定位，保留手动）、advanced-governance 60、audit-to-pr 35、mutation-testing 39、quality-trends 477、scheduled-governance 19、slsa-provenance 22、supply-chain-review 4。结论：建议删除待证 2 项（adg-quality-report、adg-scan，后者含手动空转证据）、建议并入 ci 既有 reusable 调用 1 项（adg-governance，与 jobs-adg-governance 重复）、保留手动 2 项（ai-native-sdlc 产品决策待定、example-ci-template 模板），其余 7 项为真自动入口保留。引用存在性逐项实测：无硬缺失（supply-chain-review 的 dispositions/allowlist/baseline 缺失系文件内 `-f` 守卫的设计内可选路径；quality-trends 的 `.quality-trends/` 为运行时生成）。本轮未删任何文件，等维护者确认后另轮处置。ai-dev-framework 定位属 §5 产品决策，不在此标注范围。
2. **配额保险**：ci.yml 的 nightly 全矩阵与 `make ci-heartbeat` 告警互为冗余已成立（ADR-057），保留；另在 release.yml 前增加一步配额探针（轻量 API 查询），配额耗尽时本地镜像 `ci-local` 兜底，而不是直接失败。
3. **job 数上限**：ci.yml 当前 17 个 reusable 调用 + CI Summary。新增 job 必须说明与现有哪项合并，禁止继续往里堆。目标：日常 PR 门禁 job 数 ≤12，nightly 承接重型 job（mutation-testing、policy-as-code 等）。

### 4.3 验收

- `ls .github/workflows/*.yml | wc -l` 从 40 降至 ≤26，且每个剩余文件的触发方式在文件头可审计；
- 连续 7 天 ci-heartbeat 全绿（证明配额健康）；
- PR 场景 CI 总时长 < 现状（以 GitHub Actions 时间为准）。

### 4.4 风险

- reusable job 被多处调用（jobs-governance-audit 被 3 处引用）时合并要跑全调用图，逐文件确认 `uses:` 引用；
- workflow_dispatch 入口可能承载了真实排障用途，删除前先查 Actions 历史记录，不凭文件头下结论。

## 5. P2：examples 与框架定位收敛（长期，防范围继续膨胀）

### 5.1 现状

examples 8 个子项目共 25k 行，其中 ai-context-sync 一个占 11.6k 行（107 文件），已有完整测试体系，实质是独立产品而非示例；ai-dev-framework 仅 14 文件 3.2k 行，却对外宣称“可复制的治理框架”。定位倒挂：重的假装示例，轻的假装框架。

### 5.2 改法（需维护者决策，二选一）

- **方案 A（推荐）**：把 ai-context-sync 提升为顶级子项目（独立 README 版本号、独立发布节奏，不再叫 example）；examples 只留教学型小项目（ai-task-prioritizer、prompt-optimizer 这类 300 行级）；ai-dev-framework 要么补齐包结构与测试成为可安装包，要么把“通用治理标准”降级为文档表述，不再暗示可直接复用。
- **方案 B（保守）**：保持现状结构，只在各子项目 README 与根 README 中明确每个 examples 的维护状态（活跃/冻结）和与主仓的发布关系，并把 931 行的 chat_interface.py 等豁免项纳入 3.2 的显式豁免清单。

### 5.3 验收

- 根 README 的代码示例表与各子项目实际状态一致（文件/行数/测试数可对上）；
- ai-dev-framework 若保留“框架”定位：`pip install -e ai-dev-framework` 可独立安装且其测试全过；否则 README 改口径。

## 6. P2：多语言宣称与代码对齐

- **证据**：宣称规则引擎 26 语言，但 tracked 代码中 .rs/.go/.ts/.java 合计仅 6 个文件（多在 extensions/editors）；多语言能力存在于规则 YAML 与引擎逻辑（tools 内），无对应被测代码。
- **改法**：README 把表述精确化为“规则引擎内置 26 种语言规则包，其中 Python 为完整测试覆盖，其余语言为规则级覆盖”；或补各语言最小 fixture 测试进 L3。

## 7. 落地顺序与总验收

| 阶段 | 内容 | 周期 | 完成判据 |
|---|---|---|---|
| 第一周 | 1.1 CHANGELOG 回补 + 门禁；1.2 pip-audit；1.3 timeout 一致性 | 3-5 天 | doctor 全绿、CHANGELOG 与 tag 对齐 |
| 第二至四周 | 2.x 测试分级提速 | 2-3 周 | make test <60s，CI 全量不变 |
| 第四至十周 | 3.x 大文件拆分（tools TOP 清单） | 滚动 | tools >300 行清零，基线销账 |
| 第五至八周 | 4.x CI 收敛 | 3-4 周 | workflow ≤26，heartbeat 连续绿 |
| 长期 | 5.x examples 定位、6.x 多语言口径 | 决策后排期 | README 与实测一致 |

**总验收（六条全过才算完成）**：
1. `make doctor` 全项 ✅（含 pip-audit、pytest-timeout）；
2. `make test` <60s 全绿；CI 全量行为与基线一致；
3. CHANGELOG 与全部 tag 一一对应；
4. tools/ 无 >300 行文件（豁免清单有据可查）；
5. workflow 文件数 ≤26 且触发方式可审计；
6. README 全部数字（测试数、文档数、语言数、示例定位）与 `git ls-files` 实测偏差 <5%。

## 8. 不做的事

- 不重写测试套件（92 个子进程测试是真实 e2e 资产，分级而非删除）；
- 不拆 examples 大文件（教学完整性优先，改为显式豁免）；
- 不为了减 workflow 数量合并语义不同的门禁（26 的上限是文件数目标不是合并指令）；
- 不改覆盖率阈值（80/75 单一来源口径已是正确形态，问题在测试慢不在阈值）。
