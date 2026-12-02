"""CI 心跳结论构造。"""

from __future__ import annotations

from ._ci_heartbeat_models import HealthVerdict


def _no_job_verdict(run_id: int, status: str, conclusion: str, created: str, updated: str) -> HealthVerdict:
    return HealthVerdict(
        False,
        "CI 已失效：最近一次 run 产生 0 个 job",
        f"run #{run_id} 状态 {status}/{conclusion}，时间戳跨度 {created} → {updated}。"
        "若三者相同，说明 run 被立即拒绝（私有仓库配额耗尽或工作流无法解析）",
        run_id,
        created,
    )


def _no_steps_verdict(run_id: int, status: str, conclusion: str, total: int, created: str) -> HealthVerdict:
    """job 被创建但一步都没执行 → 门禁实际未运行（假绿灯，必须判失效）。"""
    return HealthVerdict(
        False,
        f"CI 已失效：{total} 个 job 一个步骤都没执行",
        f"run #{run_id} 状态 {status}/{conclusion}：job 被创建但 steps 为空，"
        "说明 run 在调度阶段即被拒绝（私有仓库 Actions 配额耗尽），门禁实际未运行",
        run_id,
        created,
    )


def _stale_verdict(run_id: int, total: int, age_hours: float, stale_hours: int, created: str) -> HealthVerdict:
    return HealthVerdict(
        False,
        f"CI 停滞：{age_hours:.0f} 小时没有新的 run（阈值 {stale_hours}h）",
        f"最近 run #{run_id}，产出 {total} 个 job",
        run_id,
        created,
    )


def _local_fallback() -> HealthVerdict:
    """无 token 时不静默失败，而是给出可执行的排查指引。"""
    return HealthVerdict(
        False,
        "未配置 GITHUB_TOKEN，无法探测远端 CI",
        "设置 GITHUB_TOKEN（需 repo 权限）后重试；"
        "或手动访问 https://github.com/zerove/ai_developer_growth/actions 查看",
    )
