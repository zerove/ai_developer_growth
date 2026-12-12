# ADR-107: _case_quality 巨型拆分（CaseStudyQualityAnalyzer 按域切混入、组合类留门面保 __module__）

**状态**: 接受
**日期**: 2026-12-12
**影响范围**: `tools/scripts/_case_quality.py`（714 行）拆为门面 + 六子模块（`_case_quality_models.py`/`_case_quality_core.py`/`_case_quality_authenticity.py`/`_case_quality_efficiency.py`/`_case_quality_insights.py`/`_case_quality_report.py`，各 18-241 行）：`QualityMetrics` 入 models 子模块，分析器 43 方法按加载/真实性/效率/洞察/反馈报告域切混入，组合类留门面；`analyze_case_quality.py` 与 `_case_report.py` 导入面零改动

## 背景

`_case_quality.py` 714 行。本 ADR 起草时 AST 复核：顶层仅 2 类——`QualityMetrics`（21-32 行，dataclass，9 字段、无方法）与 `CaseStudyQualityAnalyzer`（35-714 行，单类 680 行）。分析器含 3 个类属性模式表（`AUTHENTICITY_PATTERNS` 39-48 行、`VAGUE_PATTERNS` 51-55 行、`STRONG_PATTERNS` 58-63 行）与 43 方法（含 `__init__`），方法按域成簇：加载与入口（`__init__`/`_load_index`/`_load_moc`/`analyze_all`/`_should_skip_case`/`analyze_case`，65-157 行）、真实性分析（`_analyze_authenticity`，159-188 行）、效率表分析（`_analyze_efficiency` 至 `_validate_metric_consistency`，190-329 行）、洞察分析（`_analyze_insights` 至 `_is_specific_insight`，331-394 行）、完整性与交叉引用（`_analyze_completeness` 至 `_parse_wikilink_target`，396-487 行）、反馈与汇总（`_generate_feedback` 至 `_build_detailed`，489-676 行）、报告聚合（`generate_report`/`_aggregate_issues`/`_aggregate_strengths`，678-714 行）。模块依赖 `_case_study_common`（7 函数）与 `_paths.REPO_ROOT`（头部实测），`QualityMetrics` 仅被分析器与消费方以类型/构造引用。

拆分面核查（本 ADR 起草时 grep/AST 复核，与主会话初步实测一致）：

- 源码消费方两处：`tools/scripts/analyze_case_quality.py:13-14` 自门面导入并再导出 `CaseStudyQualityAnalyzer`/`QualityMetrics`（`__all__` 四符号：二类 + `main`/`format_report`，后两者来自 `_case_report`）；`tools/scripts/_case_report.py:7` 自门面导入 `CaseStudyQualityAnalyzer`；
- 测试无直引本文件：`tests/**/*.py` 检索 `_case_quality` 命中 0 文件；`test_analyze_case_quality.py:8-10` 自 `analyze_case_quality`（上游门面）导入二类，`test_jcode_cli_round2.py:104、115` patch `tools.scripts.analyze_case_quality.CaseStudyQualityAnalyzer`，`test_case_report.py:151` 以 `monkeypatch.setattr(mod, "CaseStudyQualityAnalyzer", cls)` 替换上游模块属性。即 patch 面落在上游门面，本文件无模块级 `patch.object` 绑定，原则上不需门面解析器（与 ADR-104 同判据），落盘复核仍须覆盖该面；
- 行数阈值口径以 ADR-102 纠偏为准：生效上限 300 行（`max_lines_per_file`），逐文件目标 ≤300 行、代码评审目标 ≤285 行（含头文件余量）。单类 680 行为本次唯一超限对象，按方法域切混入为唯一可行形态。

## 决策

1. **按域切混入，方法体逐字搬移**：`CaseStudyQualityAnalyzer` 按上述五簇域切为混入子模块（加载/入口、真实性与效率、洞察、完整性与交叉引用、反馈汇总与报告聚合的最终分界以落盘实测为准），方法体、docstring、模式表逐字不变，仅头文件按实测全局引用补齐导入；`QualityMetrics` 整类迁入独立子模块或留门面，须保证门面与上游再导出为同一类对象。模式表三属性单真源存于一处（子模块），不得在子模块复制；门面组合类继承可达（冒烟通过）；
2. **组合类在门面，保 `__module__`**：门面 `_case_quality.py` 定义组合类 `CaseStudyQualityAnalyzer`（继承各域混入），类定义落点在门面使 `__module__ == "tools.scripts._case_quality"` 与拆分前一致；`QualityMetrics` 迁入 models 子模块（`__module__` 为 `tools.scripts._case_quality_models`；该类仅作字段容器，无消费方依赖其全名文本，pickle 自洽往返——落盘冒烟确认）。依据 ADR-104 决策 4 反例形态：消费方经上游门面取类时不受影响；门面 `__all__ = ["QualityMetrics", "CaseStudyQualityAnalyzer"]`，门面与上游再导出 `is` 同一（冒烟通过）；
3. **`TYPE_CHECKING` 声明块**：混入间 `self.` 互调（入口域调各分析域、各分析域调汇总域）与共享属性（`case_studies_dir`/`index_content`/`moc_content`）以 `TYPE_CHECKING` 声明块声明（运行期无属性、不遮蔽真实实现），沿 ADR-101 决策 3 与 ADR-104 决策 4 形态；组合后 MRO 可达性由定向测试覆盖（`analyze_case` 全路径）；
4. **子模块直引缺方法风险登记**：直接自任一混入子模块导入者将缺其他域方法（同 ADR-104 后果条）。当前消费方只有门面与上游两处、均经门面取类，故不设防；新增消费须从门面导入，本条为登记项而非已消除风险；整合枚举 `tools/scripts` 内对各子模块直引为零（门面导入除外）；
5. **基线不新增、门面形态与迁移脚本**：新代码不进存量（沿 ADR-102 决策 2 口径），落盘后以 `baseline recompute` 复验一致（本波三拆统一复算：54 存量/43 文件，零新存量）；门面 `__all__ = ["QualityMetrics", "CaseStudyQualityAnalyzer"]` 声明再导出意图（沿 ADR-099/103 门面形态）；一次性迁移脚本执行后删除，逐字搬移等价性由方法集合核对与定向测试证明（沿 ADR-103 决策 5）。

## 后果

- ✅ 714 行单文件收敛为门面 + 六子模块（18-241 行），全部 ≤300 行生效阈值；上游 `analyze_case_quality.py` 与 `_case_report.py` 导入语句零改动；
- ⚠️ 组合类形态引入「子模块基名混入 + 门面组合类」双层结构（决策 4 登记）：子类化分析器或直引子模块的后续代码将缺方法，门面是唯一聚合点；
- ⚠️ 43 方法跨文件后漏迁一个方法到运行期调 `self.` 时才暴露，须以方法集合核对 + `analyze_case`/`analyze_all`/`generate_report` 三入口冒烟覆盖，数目对账（原 43 方法 + 3 类属性 = 子模块集合）为整合必备项；
- ⚠️ `QualityMetrics.__module__` 已变（models 子模块，决策 2）；分析器类 `__module__` 保全。后续若有按类全名拼路径的反射代码须经门面导入复核（当前无引用证据）。

## 相关决策

- ADR-104：_ast_walkers 拆分（按域切混入、组合类与 `__module__` 先例、子模块直引缺方法登记）
- ADR-103：supply_runner 拆分（门面 `__all__` 形态、逐字搬移与集合核对先例）
- ADR-102：auto_fix 二级拆分补遗（300 行生效口径、基线不新增条目）
- ADR-101：auto_fix 二级拆分（混入 `TYPE_CHECKING` 声明块先例）
- ADR-099：exception_manager 拆分（门面 `__all__` 形态）

## 验证

- 定向测试：主会话复跑 `test_analyze_case_quality.py` + `test_analyze_tracking_supplement.py` 40 passed，另 `test_case_report.py`/`test_jcode_cli.py`/`test_jcode_cli_round2.py`/`test_validate_case_study_extra.py` 批绿（本文件无直引、patch 面在上游门面，绿即该面保全证据）；
- 方法集合核对与冒烟：43 方法全齐（missing=[]）、三类属性可达；`CaseStudyQualityAnalyzer.__module__ == "tools.scripts._case_quality"`；上游再导出 `is` 同一；
- 子模块直引枚举：`tools/scripts` 内对各子模块直引为零（仅门面与子模块自身）；
- `ruff check` + `ruff format --check` 与 `mypy`（门面 + 六子模块主会话复验干净）、`ai_quality_gate.check_file` 五检查 7 文件全绿（主会话实测 `passed=True`、0 issues）、`baseline recompute` 一致（54 存量/43 文件，本波三拆统一复算），单文件行数全部 ≤300；
- 远程 CI：以推送后新 run 结果为准。
