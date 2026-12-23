---
title: GitHub Workflows 清单与分级
description: workflow 分级、维护规则与本地兜底路径。
category: DevOps
tags: [CI, workflow, 治理]
difficulty: 入门
updated: 2026-12-22
---

# GitHub Workflows 清单与分级

> 目的：控制 workflow 膨胀，明确“真门禁 / 可复用 job / 定时任务 / 手动入口”。
> 背景：私有仓库 Actions 配额耗尽会导致门禁静默失效（见 ADR-057），因此 workflow 数量越多，越需要分级与本地兜底。

## 1. 分级原则

| 级别 | 含义 | 处理原则 |
|------|------|----------|
| **必需门禁** | PR/Push 必须通过的检查 | 保持精简、稳定、可本地复现 |
| **可复用 job** | 被入口 workflow `uses:` 的组件 | 不单独当产品入口，避免孤儿 |
| **定时/自动审计** | schedule/workflow_run 驱动的巡检 | 允许失败告警，但不能替代本地/事件门禁 |
| **手动入口** | workflow_dispatch 为主 | 保留明确用途说明，定期检查是否仍有价值 |
| **候选下线** | 无触发价值/重复/长期无人使用 | 先标记观察期，再删除 |

本地兜底（远端失效时）：`make ci-local`、`make ci-local-fast`、`make doctor`、`make ci-heartbeat`。

## 2. 当前清单（2026-12-21）

| Workflow | 分级 | 触发器 | 说明 |
|----------|------|--------|------|
| `adg-governance.yml` | 手动入口 | workflow_dispatch | ADG 治理手动入口 |
| `advanced-governance.yml` | 手动入口 | workflow_dispatch | 高级治理编排（复用 jobs-*，schedule 已移除） |
| `ai-native-sdlc.yml` | 手动入口 | workflow_dispatch | AI-Native 全流程手动验证 |
| `audit-to-pr.yml` | 自动/手动入口 | workflow_dispatch, workflow_run | 审计结果转 PR/跟踪（冗余 schedule 已移除） |
| `ci.yml` | 必需门禁（主入口） | workflow_dispatch, push, pull_request | 主 CI 门禁入口（nightly schedule 已移除，见 ADR-057/本地镜像） |
| `community-case-pr.yml` | 事件入口 | pull_request | 社区案例 PR 检查 |
| `deploy-docs.yml` | 事件入口 | workflow_dispatch, push | 文档部署 |
| `docs-governance.yml` | 必需门禁（文档） | workflow_dispatch, push, pull_request | 文档/统计/链接/案例门禁 |
| `example-ci-template.yml` | 手动入口（模板） | workflow_dispatch | 示例模板，非仓库门禁 |
| `jobs-adg-governance.yml` | 可复用 job | workflow_call | 供治理入口复用 |
| `jobs-agent-validation.yml` | 可复用 job | workflow_call | 供治理入口复用 |
| `jobs-combine-coverage.yml` | 可复用 job | workflow_call | 供 CI 复用 |
| `jobs-dependency-graph.yml` | 可复用 job | workflow_call | 供治理/供应链复用 |
| `jobs-dependency-review.yml` | 可复用 job | workflow_call | 供治理/供应链复用 |
| `jobs-docs.yml` | 可复用 job | workflow_call | 供 docs-governance 复用 |
| `jobs-doctor-gate.yml` | 可复用 job | workflow_call | 供 CI/治理复用 |
| `jobs-example-tests.yml` | 可复用 job | workflow_call | 供 CI 复用 |
| `jobs-exception-manager.yml` | 可复用 job | workflow_call | 供治理复用 |
| `jobs-governance-audit.yml` | 可复用 job | workflow_call | 供治理复用 |
| `jobs-license-scan.yml` | 可复用 job | workflow_call | 供治理/供应链复用 |
| `jobs-lint.yml` | 可复用 job | workflow_call | 供 CI 复用 |
| `jobs-policy-as-code.yml` | 可复用 job | workflow_call | 供治理复用 |
| `jobs-pre-commit.yml` | 可复用 job | workflow_call | 供 CI 复用 |
| `jobs-quality-gates.yml` | 可复用 job | workflow_call | 供 CI/治理复用 |
| `jobs-sbom.yml` | 可复用 job | workflow_call | 供供应链复用 |
| `jobs-secret-scan.yml` | 可复用 job | workflow_call | 供治理/安全复用 |
| `jobs-security.yml` | 可复用 job | workflow_call | 供 CI/治理复用 |
| `jobs-setup.yml` | 可复用 job | workflow_call | 供 CI 复用 |
| `jobs-supply-chain.yml` | 可复用 job | workflow_call | 供供应链复用 |
| `jobs-tests.yml` | 可复用 job | workflow_call | 供 CI 复用 |
| `jobs-type-check.yml` | 可复用 job | workflow_call | 供 CI 复用 |
| `language-rules.yml` | 事件入口 | push, pull_request | 语言规则检查 |
| `mutation-testing.yml` | 手动入口 | workflow_dispatch | 变异测试（重型，schedule 已移除） |
| `quality-trends.yml` | 定时/自动入口 | workflow_dispatch, workflow_run | 质量趋势采集 |
| `release.yml` | 事件入口 | workflow_dispatch, push | 发布流程 |
| `scheduled-governance.yml` | 定时/自动入口 | workflow_dispatch, schedule | 定时治理审计 |
| `slsa-provenance.yml` | 手动入口 | workflow_dispatch | SLSA 溯源 |
| `supply-chain-review.yml` | 手动入口 | workflow_dispatch | 供应链审查（schedule 已移除） |

## 3. 维护规则

- 新增 workflow 必须在本表登记分级与用途。
- `jobs-*.yml` 必须有明确调用方；无调用方的可复用 job 进入观察期。
- 定时任务不得作为唯一门禁（ADR-057）：必须有本地/事件触发兜底。
- “模板/手动入口”需在文件头部写明用途，避免被误当成必需门禁。
- 每季度审计一次：看 90 天运行记录、失败率、重复覆盖面；无价值再下线。
- `scheduled-governance.yml` 是当前**唯一保留 cron** 的入口（按“定时治理审计”语义保留）；已降频为月度（每月 1 号 UTC 10:00），并保留 `workflow_dispatch` 手动触发。

## 4. 本地门禁耗时趋势（可选）

- 记录：`make ci-local-core TREND=.quality-trends/local_ci_mirror.jsonl`（或 `make ci-local-fast TREND=...`）
- 汇总：`make ci-local-trend LAST=10 TOP=5`
- 产物：`.quality-trends/local_ci_mirror.jsonl`（本地 JSONL，含 `ts/sha/summary/durations`；已被 `.gitignore` 忽略）

> 评估备注（2026-12-23）：`on_commit` 的 `context-sync` 已配置为 `sync --check`（无副作用）；`sync --check` 实测不改写 `CONTEXT.md`。若仍出现 `CONTEXT.md` 未暂存漂移，优先排查是否有显式执行了非 `--check` 的同步命令或外部工具写入。

## 5. 减法候选（观察，非本次删除）

- `adg-governance.yml` / `advanced-governance.yml` / `scheduled-governance.yml`：治理入口较多，需继续观察与 `ci.yml`+本地 `ci-local` 的覆盖重叠度；保留语义但避免新增并行入口。
- `quality-trends.yml` / `mutation-testing.yml`：重型/观测类，维持手动或低频触发，不作为 PR 必需门禁。
- `scheduled-governance.yml` 的 `weekly-scan` 仅保留手动触发（定时 cron 已降为月度）；后续可评估是否并入 monthly/report 流程。
- doctor-gate：`macos-latest` runner 取消曾出现（`51221619735`），最新 run（`51222345199`）未复现；已加 `timeout-minutes`，继续观察。

## 6. 治理入口对照（减法前置）

| Workflow | 触发器 | 主要用途/产物 | 与本地/CI 重叠 | 处置建议 |
|---|---|---|---|---|
| `adg-governance.yml` | `workflow_dispatch` | 薄壳，调用 `jobs-adg-governance.yml`（tools/scripts 治理检查） | 与 `ci.yml` 中 ADG governance job 重叠 | 保留手动入口；不新增逻辑，避免与 reusable 漂移 |
| `advanced-governance.yml` | `workflow_dispatch` | 编排 exception/supply-chain/dependency-graph/policy-as-code 等重型治理 | 与 `supply-chain-review.yml`/`quality-trends.yml` 部分重叠；本地有 `ci-local`/hooks 子命令 | 保留手动；下次按子能力确认是否可并入单一手动入口 |
| `scheduled-governance.yml` | 月度 cron + `workflow_dispatch` | 定时治理审计（full/weekly/monthly），并作为 audit-to-pr 上游 | 与 `ci.yml`/`make check-quality` 有检查重叠，但承担“定时审计”语义 | 保留唯一 cron（月度）；保持 `make ci-local`/`make ci-heartbeat` 为本地兜底 |
| `ai-native-sdlc.yml` | `workflow_dispatch` | 全量 pytest + semantic-graph + 架构漂移 + 遥测 + master workflow | 与 `ci.yml`/`make check`/workflow 命令重叠较大 | 保留手动验证入口；不作为 PR 必需门禁 |

> 结论：当前无可安全删除的治理入口；先保持“入口少增、逻辑下沉到 reusable/本地命令、触发器可审计”。
