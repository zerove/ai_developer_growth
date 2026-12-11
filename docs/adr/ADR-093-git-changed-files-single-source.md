# ADR-093: 增量变更文件获取唯一实现，`_common.git_changed_files` 为真源

**状态**: 接受
**日期**: 2026-12-11
**影响范围**: `tools/scripts/_common.py`（真源）、`tools/scripts/git_diff_incremental.py`、`tools/scripts/adg_cli/git.py`、`tools/scripts/hooks/incremental_checks.py`、`tools/scripts/hooks/basic_checks.py`、`tools/scripts/hooks/pre_push.py`、`tools/scripts/agents/_context_components.py`（`GitAnalyzer`）

## 背景

优化方案 P1 第 3 项记录「增量文件逻辑收口：三处 git diff 实现（超时 10/30s、过滤参数 ACM/ACMR、回退策略均不一致）合并为 `_common.git_changed_files` 一个权威实现」。2026-12-11 实测盘点确认分叉实际为**六处**，且比记录更精确：

1. **过滤集分叉**：`adg_cli/git` 用 `--diff-filter=ACM`（漏重命名 `R`，重命名后的新路径会被整条丢弃）；`hooks/incremental_checks`、`hooks/basic_checks`、`hooks/pre_push` 用 `ACMR`；`git_diff_incremental` 与 `agents/_context_components.GitAnalyzer` 无过滤（含删除 `D`），靠各自的 `exists()`/`is_file()` 后置过滤兜底；
2. **超时分叉**：`adg_cli/git` 一律 10s，其余五处 30s（`GitAnalyzer` 走 `run_command` 默认 300s），同一台慢盘上前者更易误判失败；
3. **失败回退分叉**：`git_diff_incremental` 失败后回退 `HEAD`；`incremental_checks` 依次试 `origin/main`/`origin/master`/`main`/`master` 且要求非空才停（中途用空结果会继续试下一 ref，语义微妙）；其余四处失败直接返回空列表/假值；
4. **契约分叉**：`basic_checks._changed_files` 返回 `(files, ok)` 三态（成功空列表 ≠ 失败），其余五处返回裸列表（失败与无变更不可区分）；路径口径亦不一致——`git_diff_incremental` 在 `repo_dir` 给定时拼成绝对路径并过滤存在性，`adg_cli/git` 丢弃 `cwd` 拼接（子目录调用时相对路径指错位置）、`incremental_checks`/`basic_checks` 返回相对 cwd 的路径、`GitAnalyzer` 返回字符串；
5. **附带能力分叉**：暂存文件（staged）有三份实现（`adg_cli/git._get_staged_files`、`incremental_checks.get_staged_files`、`git_diff_incremental.get_git_staged_files`），未跟踪文件（untracked）仅 `git_diff_incremental` 有 `ls-files` 实现，未暂存（unstaged）仅 `adg_cli/git` 有。`pre_push` 的未推送提交区间（`{oldest}^..HEAD`）与 `GitAnalyzer.get_diff`（全文 diff）为本实现之外的相邻能力，不在收口对象内。

## 决策

1. **唯一实现落 `_common`**：在 `tools/scripts/_common.py` 新增 `git_changed_files(...)`（放置于命令执行区段、紧随 `run_command`，避免 `_common` 继续膨胀职责时与 P1 第 7 项拆分冲突的顾虑在此明确：本次仅加一个函数，不做提前拆分）与配套 `git_staged_files`、`git_unstaged_files`、`git_untracked_files`；参数化 `ref`/`cwd`/`diff_filter`/`timeout`/`fallback_refs`/`require_existing`，默认 `diff_filter="ACMR"`（涵盖重命名新路径；删除项 `D` 由 `ACMR` 排除，与五处实现中「删除后不存在、不可校验」的共同事实一致）、默认超时 30s、默认不回退（保持「失败与无变更」由调用方的显式回退列表决定，回退顺序与非空停条件按既有 `incremental_checks` 行为在该处旧入口保留）；
2. **路径契约单一**：统一「相对路径按 `cwd` 拼接为 `Path`」——`cwd` 给定时结果为 `cwd / 相对路径`，未给定时为裸相对 `Path`（由调用方当前工作目录解释，与 `incremental_checks`/`basic_checks` 既有行为一致）；`require_existing=True` 时过滤不存在路径（供 `git_diff_incremental` 的校验路径使用）；已删除条目若因无过滤被纳入，`require_existing` 默认开启可挡。`GitAnalyzer.get_changed_files` 保留 `list[str]` 返回契约（内部拼 `str(Path)`），不改 `context-sync` 调用面；
3. **旧入口薄委托、公开名与签名保留**：`git_diff_incremental` 三函数、`adg_cli/git` 三函数、`incremental_checks` 两函数、`basic_checks._changed_files`（保留 `(files, ok)` 三态契约，内部以显式单次调用 + ok 判定实现）、`pre_push.get_changed_files_in_unpushed_commits`（仅委托底层 diff 的区间部分取数）、`GitAnalyzer.get_changed_files` 全部改为委托 `_common`；六个生产调用方（`adg_cli/check`、`smart_commit`、`hooks/__init__` 再导出、`_context_manager` 等）零改动；
4. **子进程调用统一**：全部经 `_common` 内 `subprocess.run` 直调（保留「超时即失败码/异常」语义供 `basic_checks` 的 ok 三态判定），不复用组合输出的 `run_command`（其 stdout+stderr 拼接会污染路径行解析）；
5. **一次一条路径分批落地**：`_common` 真源 → 三个含暂存/未跟踪的旧模块 → `hooks` 两处与 `GitAnalyzer`，每批独立提交落盘，定向测试 + 全量质量门禁后推送。

## 后果

- ✅ 过滤集/超时/回退/路径四维分叉收敛为一处真源，`adg_cli` 重命名文件漏检（`ACM`）修正为 `ACMR`；
- ✅ `adg_cli/git` 的 `cwd` 拼接缺失修正：子目录调用不再指错路径；
- ✅ 暂存/未暂存/未跟踪三类获取统一入口，后续新增调用方只引 `_common`；
- ⚠️ `git_diff_incremental` 的 `HEAD` 回退与 `incremental_checks` 的多 ref 回退保留在旧入口层（语义有既有测试锁定），真源默认不回退，两套回退仍并存于入口层，但底层取数已单源；
- ⚠️ 六份旧测试的 `patch("...subprocess.run")` 目标随委托层级变化需同步改到 `_common` 或入口转发点，属机械同步；
- ⚠️ `_common.py` 由 602 行增至约 700 行，与 P1 第 7 项「`_common` 拆分」叠加为拆分时的已知增量，拆分时该函数随命令执行区段一并迁出。
