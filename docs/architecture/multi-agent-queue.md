# 架构设计：基于 Todo 的异步多 Agent 队列

## 1. 背景与目标
解决 `multi-agent-orch` 并行任务导致的资源竞争、死锁及频繁的 `deadline has elapsed` 超时错误。
目标：将执行逻辑从“实时同步触发”转向“基于状态的任务队列”。

## 2. 核心架构
利用项目的 `todo` 系统作为持久化的任务状态机：
- **生产者**: `multi-agent-orch.py` (CLI 入口)
- **调度层**: `.jcode/scripts/scheduled_dispatch.py` (守护进程/Hook 执行器)
- **执行层**: `multi-agent-orch` (Swarm worker)

## 3. 任务数据结构 (Todo Item)
每个异步任务将以如下结构存入 `todo`：
```json
{
  "name": "orchestrator:uuid",
  "status": "pending",
  "metadata": {
    "mode": "waterfall|fanout",
    "request": "任务描述",
    "created_at": "timestamp",
    "priority": "normal"
  }
}
```

## 4. 执行流程
1. **CLI 调用**: `python .jcode/scripts/multi-agent-orch.py <mode> "<request>"`
   - 检查任务队列深度。
   - 调用 `todo add` 写入任务。
   - 立即返回，告知任务已进入队列。
2. **调度监控**:
   - `scheduled_dispatch.py` 定期扫描所有 `name` 以 `orchestrator:` 开头的 `todo` 项。
   - 锁定一个 `pending` 任务 -> `in_progress`。
3. **Worker 执行**:
   - 调用原有的 `demo.run_waterfall` 或 `demo.run_fan_out`。
   - 执行完成后更新 `todo` 为 `completed`。

## 5. 质量与安全控制
- **死锁防护**: 若某任务 `in_progress` 超时超过阈值，自动标记为 `failed` 并告警。
- **持久化**: 进程退出后，任务状态在 `todo` 文件中保持一致，无丢任务风险。
