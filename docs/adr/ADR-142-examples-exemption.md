# ADR-142: examples/ 维持在册并显式豁免文件行数门禁（仅豁免文件行数，函数级/安全/类型照查）

**状态**: 接受
**日期**: 2026-12-14
**影响范围**: `examples/`（277 个 tracked 文件）；门禁排除单源 `tools/scripts/hooks/baseline.py` 的 `_BASELINE_EXCLUDED_PATHS`；`ai-dev-framework/` 在册产品子包暂登豁免

## 背景

质量门禁对文件行数设 300 行上限（`max_lines_per_file`），`examples/` 下有 13 个超限文件。处置存量超限有三条路径：拆分、外迁、登记豁免。

实测（2026-12-14，同一工作树）：

- `git ls-files examples/` 共 277 个 tracked 文件；
- 13 个超限文件集中于三个子项目：`ai-context-sync`（6 个）、`ai-navigation`（6 个）、`capability-radar`（1 个），均已在文件头加「示例豁免」声明（提交 c9d162a，各加 1 行推测文档说明，逻辑零改动）；
- CI `jobs-example-tests.yml` 的 Example Tests 矩阵以默认 8 个示例目录（ai-context-sync、multi-agent-orch、self-correction-loop、ai-task-prioritizer、capability-radar、prompt-optimizer、ai-navigation、ai-navigation-web）并行跑测试，另有 Validate Examples job 校验示例项目结构。示例是在册交付物而非游离草稿；
- 门禁侧 `bf9a1b0` 已引入文件行数排除三项路径（search-server 独立入口、vscode-adg 独立产物、examples/ 示例目录），`_BASELINE_EXCLUDED_PATHS` 为单源，排除实现 `_filter_file_line_issues` 只剔除文件行数类问题。

否决的替代方案：

- **拆分 13 文件**：示例交付的价值是单文件可读、可照抄演示；拆分会打散演示完整性，且 13 个文件跨三个子项目，工作量与示例保真度损失不成比例；
- **外迁（移出仓库或单独仓库）**：示例与 CI 矩阵、文档引用深度耦合，外迁会断引用链并增加使用摩擦，而门禁文件行数项本就可以用路径排除精确处置，无须动本体。

## 决策

1. **维持在册**：`examples/` 保留在主仓库 tracked 范围，不拆分、不外迁，继续受 CI 示例矩阵测试（8 个默认目录）与结构校验覆盖。
2. **豁免口径（窄豁免）**：`examples/**` 与 `ai-dev-framework/**` 列入 `_BASELINE_EXCLUDED_PATHS`（`tools/scripts/hooks/baseline.py` 单源），仅跳过文件行数类判定（`structure:文件超过` / `complexity:File has`）；函数行数、安全扫描、类型检查照常执行——函数行数超限是真实复杂度信号，不放行。
3. **声明落盘位置**：13 个超限示例文件各加一行「示例豁免：文件行数门禁不适用，函数行数仍受检」声明（已落盘，提交 c9d162a）；声明与门禁排除口径对应可追溯，读文件即可知豁免边界。
4. **ai-dev-framework 暂登与撤销条件**：定性为在册产品子包（非示例），暂登记文件行数豁免；下轮拆分 4 个超限文件（project_config.py 319 行、redos.py 336 行、scan.py 417 行、sdlc_audit.py 428 行，2026-12-14 实测）后，撤销该路径豁免并纳入 gate。
   > 履行注记（2026-12-14，提交 4f2ac1f、199846f、2c3b100、ff3db86）：4 文件已拆分至 300 行内（门面最高 `scan.py` 294 行），`ai-dev-framework/**` 已从 `_BASELINE_EXCLUDED_PATHS` 撤销并纳入文件行数门禁；框架测试 41 项全绿。
5. **新建封顶规则**：`examples/` 或 `ai-dev-framework/` 新增超 300 行文件，须逐个登记（路径加声明或登记排除）或拆分，并单独说明理由；禁止以目录级豁免为由静默扩张豁免存量。

## 后果

正面：

- ✅ 门禁仍检函数级：窄豁免只去掉长度噪声，函数超限、安全、类型问题在示例中仍会被拦截，示例代码质量下限不降；
- ✅ 声明可核验：13 份文件头声明与 `_BASELINE_EXCLUDED_PATHS` 单源双向对应，豁免范围有据可查，不靠口头约定；
- ✅ 示例可读性保全：演示文件不被拆分破坏阅读流，CI 矩阵覆盖不因外迁而断裂；
- ✅ framework 豁免有日落条件：已登记具体 4 文件与行数，拆分完成后撤销入 gate，不会无限豁免。

负面：

- ⚠️ 豁免扩大的风险：目录级排除天然兜底新文件，若不执行封顶规则（决策 5），示例目录会静默堆积超限文件，豁免存量失控；
- ⚠️ 封顶约束成本：新建长示例须逐个说明或拆分，起步摩擦略增；但这正是避免豁免泛滥的代价，属有意设计；
- ⚠️ 函数级豁免误认风险：新贡献者可能误读声明以为示例完全免检，靠声明文本（明示「函数行数仍受检」）与本 ADR 缓释。

## 相关决策

- ADR-109：tracked 口径决策（本 ADR 的 277 tracked 实测沿用其口径）；
- 提交 bf9a1b0：文件行数门禁排除三项路径（`_BASELINE_EXCLUDED_PATHS` 单源由来）；
- 提交 c9d162a：13 示例加「示例豁免」声明（本 ADR 决策 3 的落盘提交）。

## 验证

- `_BASELINE_EXCLUDED_PATHS` 单源：`tools/scripts/hooks/baseline.py` 决策时含 `examples/**` 与 `ai-dev-framework/**`（后者已按履行注记撤销），且 `_filter_file_line_issues` 仅剔文件行数类、函数行数类保留（读 baseline.py 豁免段可核验）；
- 13 文件声明计数：`git ls-files examples/ | xargs grep -l 示例豁免 | wc -l` 得 13；
- framework 4 文件行数：`wc -l` 实测 project_config.py 319、redos.py 336、scan.py 417、sdlc_audit.py 428（决策时实测；拆分后门面分别为 202、203、294、110 行，子模块均 ≤295 行）；
- tracked 总数：`git ls-files examples/ | wc -l` 得 277；
- CI 侧：`jobs-example-tests.yml` 默认矩阵 8 目录_example 字段可核验（`fromJson(inputs.examples)` 默认值）。
