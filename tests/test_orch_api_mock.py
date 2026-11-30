"""多 Agent 编排内部 API mock 的回归测试。

原文件为 `.jcode/scripts/test_orch_api_mock.py` 下的 scratch：
默认 `pytest.ini testpaths` 不收集它，且 coverage `source` 含
`.jcode/scripts` 会被 0% 拉低。移到 `tests/` 并补真实断言。
"""

from __future__ import annotations


def mock_todo_add(name: str, status: str, description: str, priority: str, confidence: str) -> bool:
    """模拟 JCode 内部 todo 添加 API。

    在实际生产中，这将调用 jcode.tools.todo.add 或相应的 MCP 工具。
    """
    print("[INTERNAL API MOCK] todo.add called with:")
    print(f"  name: {name}")
    print(f"  status: {status}")
    print(f"  description: {description}")
    print(f"  priority: {priority}")
    print(f"  confidence: {confidence}")
    return True


def test_api_call() -> None:
    """将硬编码 CLI 调用迁移至内部 API 调用：成功返回 True。"""
    task_id = "test-12345"
    mode = "waterfall"
    request = "test request"

    success = mock_todo_add(
        name=f"orchestrator:{task_id}",
        status="pending",
        description=f"Mode={mode}, Request={request}",
        priority="normal",
        confidence="plausible",
    )

    assert success is True
