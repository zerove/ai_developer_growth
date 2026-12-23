---
title: 权威源地图（Source of Truth）
description: 口径/流程/目录边界的唯一权威源与变更检查清单。
category: 指南
tags: [治理, 文档, 规范]
difficulty: 入门
updated: 2026-12-23
---

# 权威源地图（Source of Truth）

> 目的：减少口径漂移。**同一事实只在一个地方维护**，其他文档只链接不复述。

## 1. 权威源总表

| 信息类型 | 唯一权威源 | 其他位置应怎么做 |
|----------|------------|------------------|
| 门禁命令/阈值（覆盖率、测试基线、超时等） | `CONSTRAINTS.md`、`pyproject.toml`、`pytest.ini` | 只引用，不复制数字；冲突时回改到权威源 |
| Agent 定义与索引 | `AGENTS.md` | 不在其他文档重复 Agent 列表 |
| JCode 工作流配置（语言规则/hooks/开发流程） | `.jcode/AGENTS.md` | `AGENTS.md` 仅保留指针 |
| 项目现状快照 | `CONTEXT.md` | 固定头部人工维护；`## 更新记录:` 由 context-sync 追加 |
| 治理标准（5 步闭环/4 道门禁） | `GOVERNANCE.md` | 其他文档链接到对应章节 |
| 领域术语 | `UBIQUITOUS_LANGUAGE.md` | 不新造同义词 |
| 架构决策 | `docs/adr/ADR-*.md` + `ADR.md` 索引 | 决策变更写 ADR，不只写聊天记录 |
| 项目统计（文档数/案例数/ADR 数/测试数） | `tools/scripts/update_stats.py`（`make stats-check`） | README/文档中的统计以脚本校验为准；测试数口径为 `pytest --collect-only` |
| 测试函数基线（只增不减） | `CONSTRAINTS.md`（`def test_` 计数基线） | 与 `pytest --collect-only` 不是同一指标，勿混用 |
| CI/workflow 分级 | `docs/devops/workflow-inventory.md` | 新增 workflow 需登记分级；定时任务不得作为唯一门禁（ADR-057） |
| 类型检查器版本（mypy） | `pyproject.toml` + `.github/workflows/jobs-type-check.yml` + `.github/workflows/example-ci-template.yml` | 固定同一主版本区间（当前 `>=2.5,<3.0`），避免本地/CI 漂移 |

## 2. 目录边界

| 目录 | 定位 | 约束 |
|------|------|------|
| `tools/scripts/` | 可复用/可打包的生产工具链（`adg`、hooks、rules_engine、审计脚本） | 对外行为变更需测试与文档 |
| `.jcode/scripts/` | 仓库内 skill/hook 入口（薄包装） | 只做参数适配/转发，不复制业务逻辑 |
| `docs/` | 知识库与治理文档 | 统计数字避免手工硬编码 |
| `examples/` | 参考实现/演示（非生产代码） | 见 `examples/README.md` 准入规则 |
| `tests/` | 测试资产 | 基线只增不减（见 `CONSTRAINTS.md`） |

## 3. 变更检查清单

- [ ] 改了门禁阈值：只改 `pyproject.toml`/`pytest.ini` 的权威位置，并同步 `CONSTRAINTS.md`
- [ ] 改了统计数字：运行 `make stats-check SKIP_GATE=1`（或 `python -m tools.scripts.update_stats --check --skip-quality-gate`）
- [ ] 改了工作流：同步 `.jcode/AGENTS.md`（如影响流程）并记录 ADR（如为架构决策）
- [ ] 改了 Agent：同步 `AGENTS.md` 索引
- [ ] 改了文档结构：必要时更新 `docs/MOC.md`/索引并通过 docs 门禁
