"""质量基线加载/保存/校验（从 domain_checks 拆出，ADR-089）。"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

from tools.scripts._common import get_project_root

_DIGITS_RE = re.compile(r"\d+")
_WS_RE = re.compile(r"\s+")

# 文件行数排除（单源）：search-server 独立入口、vscode-adg 独立产物、examples/ 示例。
# 口径：仅跳过文件行数类，函数行数/安全/类型照常（函数超限是真实复杂度信号，不放行）。
_BASELINE_EXCLUDED_PATHS = ("scripts/search-server.py", "extensions/vscode-adg/**", "examples/**")
_FILE_LINE_KEY_PREFIXES = ("structure:文件超过", "complexity:File has")


def _is_file_line_excluded(filepath: Path | str) -> bool:
    """路径是否命中排除模式（相对直配、绝对按后缀匹配）。"""
    posix = str(filepath).replace("\\", "/")
    return any(fnmatch.fnmatch(posix, p) or fnmatch.fnmatch(posix, f"*/{p}") for p in _BASELINE_EXCLUDED_PATHS)


def _is_file_line_issue(issue: dict[str, Any]) -> bool:
    """问题是否为文件行数类（归一化键前缀匹配）。"""
    return _issue_key(issue).startswith(_FILE_LINE_KEY_PREFIXES)


def _filter_file_line_issues(filepath: Path | str, issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """排除路径仅删文件行数类问题，其余原样保留。"""
    return [i for i in issues if not _is_file_line_issue(i)] if _is_file_line_excluded(filepath) else issues


def _apply_file_line_exclusion(filepath: Path | str, result: dict[str, Any]) -> dict[str, Any]:
    """单文件结果应用排除（剔空恢复 passed）。"""
    issues = _filter_file_line_issues(filepath, result["issues"])
    if len(issues) == len(result["issues"]):
        return result
    new_r = {**result, "issues": issues}
    if not issues:
        new_r["passed"] = True
    return new_r


def _issue_key(issue: dict[str, Any]) -> str:
    """构造问题的稳定标识 (类型 + 消息)，容忍行号漂移。

    消息里的数字序列统一归一为 N。部分检查的 message 会嵌入具体数值
    (如 "函数超过 50 行 (实际 113 行)"), 若原样入 key, 每次改动函数长度都会
    让基线条目失配 —— 豁免随之失效, 该问题会被重新判为"新增"。实测这已
    造成过 pre-push 的 baseline recompute 失败。

    归一后同一文件内所有同类问题聚合计数, 对棘轮而言这才是正确语义:
    棘轮关心的是"存量问题总数", 而不是"是哪几个函数、多少行"。
    """
    message = _WS_RE.sub(" ", _DIGITS_RE.sub("N", str(issue.get("message", "")))).strip()
    return f"{issue.get('type', 'unknown')}:{message}"


def _count_issues(issues: list[dict[str, Any]]) -> dict[str, int]:
    """按稳定标识统计问题数量。"""
    counts: dict[str, int] = {}
    for issue in issues:
        key = _issue_key(issue)
        counts[key] = counts.get(key, 0) + 1
    return counts


def _is_ci_env() -> bool:
    """是否运行在 CI 环境（GitHub Actions 等会设置 CI=true）。"""
    return os.environ.get("CI", "").strip().lower() in {"1", "true", "yes"}


def _is_git_tracked(path: Path) -> bool:
    """路径是否被 git 跟踪；非仓库/目录不存在/无 git 时返回 False。"""
    parent = path.parent
    if not parent.exists():
        return False
    try:
        result = subprocess.run(
            ["git", "-C", str(parent), "ls-files", "--error-unmatch", "--", path.name],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def _should_skip_baseline_write(baseline_path: Path) -> bool:
    """是否应跳过基线写入。

    判据是「CI 且该基线被 git 跟踪」而非「处于 CI」：
    - CI 中改写**被跟踪**的基线会被 pre-commit 判为 "files were modified by
      this hook" → 与代码质量无关的假失败，故跳过（基线由显式
      `baseline recompute` 维护）；
    - 测试/临时目录里的基线未被跟踪，必须照常创建 —— 棘轮语义本身就是
      "首次运行创建基线"，在 CI 里跑单测同样要遵守。
    即：**只约束"改仓库文件"这一副作用，不改变检查语义**。
    """
    return _is_ci_env() and _is_git_tracked(baseline_path)


def _load_issue_baseline(baseline_path: Path) -> dict[str, dict[str, int]] | None:
    """加载问题计数基线；文件不存在或损坏时返回 None。"""
    if not baseline_path.exists():
        return None
    try:
        data = json.loads(baseline_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):  # noqa: BLE001 -- 加载基线 json 解析边界，损坏时返 None 视为无基线
        return None
    result: dict[str, dict[str, int]] = {}
    for fpath, issues in data.get("files", {}).items():
        if isinstance(issues, dict):
            # 双 schema 防御: quality-gate 基线 (schema A) 在同路径下存 dict 条目,
            # int(v) 遇 dict 会 TypeError 崩掉棘轮入口 (:359); 非 int/dict 以外的
            # 兼容旧格式仍走 int(v), dict 值一律跳过, 视为无基线。
            result[fpath] = {str(k): int(v) for k, v in issues.items() if not isinstance(v, dict)}
    # 排除路径的存量文件行数条目加载即剔除（主会话重算基线时正式删除），剔空整条删除
    for fpath in list(result):
        if _is_file_line_excluded(fpath):
            result[fpath] = {k: v for k, v in result[fpath].items() if not k.startswith(_FILE_LINE_KEY_PREFIXES)}
            if not result[fpath]:
                del result[fpath]
    return result


def _dump_baseline(baseline_path: Path, files: dict[str, dict[str, int]]) -> None:
    """稳定落盘基线：files 按路径排序、内层按 issue key 排序后序列化。

    排序保证同一语义基线在本地刷新与 CI 校验下逐字节一致，避免
    pre-commit 因文件重排误判为 modified（假失败）。
    """
    ordered = {fpath: {key: counts[key] for key in sorted(counts)} for fpath, counts in sorted(files.items())}
    payload = {"version": 1, "files": ordered}
    baseline_path.parent.mkdir(parents=True, exist_ok=True)
    baseline_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _save_issue_baseline(baseline_path: Path, all_results: list[tuple[Path, dict[str, Any]]]) -> None:
    """将当前全部问题写入基线（含存量，保证棘轮只减不增）。"""
    files: dict[str, dict[str, int]] = {}
    for filepath, r in all_results:
        counts = _count_issues(_filter_file_line_issues(filepath, r["issues"]))
        if counts:
            files[str(filepath)] = counts
    _dump_baseline(baseline_path, files)


def _merge_issue_baseline(
    baseline_path: Path,
    all_results: list[tuple[Path, dict[str, Any]]],
    existing_baseline: dict[str, dict[str, int]],
) -> None:
    """合并式刷新基线。

    局部运行（单文件/子目录）只更新本次检查到的文件，
    未检查文件保留原有计数，避免局部结果覆盖全量基线。
    """
    checked = {str(filepath) for filepath, _ in all_results}
    files: dict[str, dict[str, int]] = {}
    for fpath, counts in existing_baseline.items():
        if fpath not in checked:
            files[fpath] = dict(counts)
    for filepath, r in all_results:
        counts = _count_issues(_filter_file_line_issues(filepath, r["issues"]))
        if counts:
            files[str(filepath)] = counts
    _dump_baseline(baseline_path, files)


def validate_baseline_structure(baseline_path: Path) -> tuple[bool, str]:
    """校验基线文件结构合法性 (V2.21 P5-66 拆分: 抽 _load_baseline_json + _validate_baseline_metadata + _validate_baseline_files).

    防误编辑/篡改导致棘轮静默失效.
    合法格式: {"version": int, "files": {相对路径: {"type:message": 正整数}}}
    """
    data, err = _load_baseline_json(baseline_path)
    if err is not None:
        return False, err
    assert data is not None  # narrow type for mypy

    err = _validate_baseline_metadata(data)
    if err is not None:
        return False, err

    err = _validate_baseline_files(data["files"])
    if err is not None:
        return False, err

    files = data["files"]
    total = sum(sum(c.values()) for c in files.values())
    return True, f"基线合法: {len(files)} 个文件, {total} 个存量问题"


def _load_baseline_json(baseline_path: Path) -> tuple[dict[str, Any] | None, str | None]:
    """加载 + 解析 baseline JSON (模块级 helper).

    Args:
        baseline_path: 基线文件路径

    Returns:
        (data, None) 成功 或 (None, error_msg) 失败
    """
    if not baseline_path.exists():
        return None, f"基线文件不存在: {baseline_path}"
    try:
        return json.loads(baseline_path.read_text(encoding="utf-8")), None
    except (OSError, json.JSONDecodeError) as e:
        return None, f"基线文件不是合法 JSON: {e}"


def _validate_baseline_metadata(data: dict[str, Any]) -> str | None:
    """校验 version + files 顶层元数据 (模块级 helper).

    Args:
        data: baseline dict

    Returns:
        None 合法, 错误消息字符串 否则
    """
    if not isinstance(data, dict):
        return "顶层必须是对象"
    version = data.get("version")
    if not isinstance(version, int):
        return "缺少整数 version 字段"
    files = data.get("files")
    if not isinstance(files, dict):
        return "缺少 files 对象"
    return None


def _validate_baseline_files(files: dict[str, Any]) -> str | None:
    """校验 files 内每个条目 (模块级 helper).

    Args:
        files: baseline['files'] dict

    Returns:
        None 合法, 错误消息字符串 否则
    """
    for filepath, counts in files.items():
        if not isinstance(counts, dict) or not counts:
            return f"文件条目必须是非空对象: {filepath}"
        for key, count in counts.items():
            if not isinstance(key, str) or ":" not in key:
                return f"问题键必须是 'type:message' 格式: {key!r} ({filepath})"
            if not isinstance(count, int) or count < 1:
                return f"问题计数必须是正整数: {filepath} -> {key} = {count}"
    return None


def prune_stale_baseline_entries(baseline_path: Path) -> int:
    """清除指向已不存在文件的基线条目（全量刷新后调用）。

    返回删除的文件条目数。基线不存在或为空时返回 0。
    """
    try:
        data = json.loads(baseline_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return 0
    files = data.get("files", {})
    # 已不存在的条目、以及排除路径上仅含文件行数键的条目一并清理
    stale = [
        f
        for f, counts in files.items()
        if not Path(f).exists()
        or (
            _is_file_line_excluded(f)
            and isinstance(counts, dict)
            and counts
            and all(k.startswith(_FILE_LINE_KEY_PREFIXES) for k in counts)
        )
    ]
    if not stale:
        return 0
    for f in stale:
        del files[f]
    data["files"] = files
    _dump_baseline(baseline_path, files)
    return len(stale)


def _resolve_baseline_path() -> Path:
    """解析基线文件路径 (env 覆盖或默认位置)。"""
    env_baseline = os.environ.get("JCODE_QUALITY_BASELINE")
    if env_baseline:
        return Path(env_baseline)
    return get_project_root() / ".jcode" / "baseline.json"
