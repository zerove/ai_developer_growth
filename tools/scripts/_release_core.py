#!/usr/bin/env python3
"""release 核心域真源（ADR-137）：命令执行、版本、Git 历史与变更日志（不含 CLI 分发）。"""

from __future__ import annotations

import re
import subprocess
from datetime import datetime
from pathlib import Path

from tools.scripts._release_resolver import _resolve_attr
from tools.scripts._release_semver import parse_version

# ──────────────────────────────────────────────────────────
# 常量与配置
# ──────────────────────────────────────────────────────────

REPO_ROOT = Path(__file__).parent.parent.parent
CHANGELOG_PATH = REPO_ROOT / "CHANGELOG.md"
PYPROJECT_PATH = REPO_ROOT / "pyproject.toml"
VERSION_FILE = REPO_ROOT / "VERSION"

# 传统提交类型映射
COMMIT_TYPES = {
    "feat": "✨ 新功能",
    "fix": "🐛 修复",
    "refactor": "♻️ 重构",
    "perf": "⚡ 性能优化",
    "docs": "📝 文档",
    "test": "✅ 测试",
    "build": "🔧 构建",
    "ci": "🤖 CI",
    "chore": "🧹 维护",
    "revert": "⏪ 回滚",
    "security": "🔒 安全",
    "deps": "📦 依赖更新",
}

# 版本类型
VERSION_TYPES = ["major", "minor", "patch"]


def run_cmd(cmd: list[str], cwd: Path | None = None, capture: bool = True) -> tuple[int, str]:
    """运行命令，返回 (退出码, 输出)"""
    try:
        result = subprocess.run(
            cmd,
            cwd=cwd or REPO_ROOT,
            capture_output=capture,
            text=True,
            check=False,
            timeout=300,
        )
        return result.returncode, (result.stdout + result.stderr).strip()
    except (subprocess.SubprocessError, OSError) as e:  # noqa: BLE001 -- 发布命令子进程边界，失败转 (1, str(e))
        return 1, str(e)


def get_current_version() -> str:
    """获取当前版本"""
    # 优先读取 VERSION 文件
    if _resolve_attr("VERSION_FILE").exists():
        return _resolve_attr("VERSION_FILE").read_text().strip()
    # 回退到 pyproject.toml
    if _resolve_attr("PYPROJECT_PATH").exists():
        content = _resolve_attr("PYPROJECT_PATH").read_text()
        match = re.search(r'version\s*=\s*"([^"]+)"', content)
        if match:
            return match.group(1)
    # 回退到 Git 标签
    code, output = _resolve_attr("run_cmd")(["git", "describe", "--tags", "--abbrev=0"])
    if code == 0 and output:
        return output.lstrip("v")
    return "0.0.0"


def bump_version(version: str, bump_type: str) -> str:
    """版本号递增"""
    major, minor, patch = parse_version(version)
    if bump_type == "major":
        major += 1
        minor = 0
        patch = 0
    elif bump_type == "minor":
        minor += 1
        patch = 0
    elif bump_type == "patch":
        patch += 1
    else:
        raise ValueError(f"未知版本类型: {bump_type}")
    return f"{major}.{minor}.{patch}"


def get_git_log(since_tag: str | None = None) -> list[dict[str, str]]:
    """获取 Git 提交历史"""
    cmd = ["git", "log", "--pretty=format:%H|%s|%an|%ad", "--date=short"]
    if since_tag:
        cmd.append(f"{since_tag}..HEAD")
    code, output = _resolve_attr("run_cmd")(cmd)
    if code != 0:
        return []

    commits = []
    for line in output.split("\n"):
        if not line:
            continue
        parts = line.split("|", 3)
        if len(parts) == 4:
            commits.append(
                {
                    "hash": parts[0][:8],
                    "subject": parts[1],
                    "author": parts[2],
                    "date": parts[3],
                }
            )
    return commits


def parse_conventional_commit(subject: str) -> tuple[str | None, str]:
    """解析约定式提交"""
    match = re.match(r"^(\w+)(?:\([^)]+\))?!?:\s*(.+)$", subject)
    if match:
        return match.group(1).lower(), match.group(2)
    return None, subject


def group_commits_by_type(
    commits: list[dict[str, str]],
) -> dict[str, list[dict[str, str]]]:
    """按提交类型分组"""
    groups: dict[str, list[dict[str, str]]] = {k: [] for k in COMMIT_TYPES}
    groups["其他"] = []

    for commit in commits:
        ctype, desc = parse_conventional_commit(commit["subject"])
        if ctype and ctype in COMMIT_TYPES:
            commit["type"] = ctype
            commit["description"] = desc
            groups[ctype].append(commit)
        else:
            commit["type"] = "其他"
            commit["description"] = commit["subject"]
            groups["其他"].append(commit)

    # 移除空分组
    return {k: v for k, v in groups.items() if v}


def generate_changelog_entry(version: str, commits: list[dict[str, str]]) -> str:
    """生成 CHANGELOG 条目"""
    groups = group_commits_by_type(commits)
    date = datetime.now().strftime("%Y-%m-%d")

    lines = [f"## [{version}] - {date}", ""]

    for ctype, items in groups.items():
        label = COMMIT_TYPES.get(ctype, ctype)
        lines.append(f"### {label}")
        for item in items:
            lines.append(
                f"- {item['description']} ([{item['hash']}](https://github.com/{{repo}}/commit/{item['hash']}))"
            )
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def update_changelog(version: str, entry: str) -> None:
    """更新 CHANGELOG.md"""
    if _resolve_attr("CHANGELOG_PATH").exists():
        content = _resolve_attr("CHANGELOG_PATH").read_text(encoding="utf-8")
    else:
        content = "# 更新日志\n\n本项目遵循 [语义化版本](https://semver.org/lang/zh-CN/) 和 [约定式提交](https://www.conventionalcommits.org/zh-hans/v1.0.0/)。\n\n"

    # 在第一个版本条目前插入
    lines = content.split("\n")
    insert_idx = 0
    for i, line in enumerate(lines):
        if line.startswith("## ["):
            insert_idx = i
            break
    else:
        insert_idx = len(lines)

    lines.insert(insert_idx, entry.rstrip())
    _resolve_attr("CHANGELOG_PATH").write_text("\n".join(lines) + "\n", encoding="utf-8")


def update_version_files(version: str) -> None:
    """更新版本文件"""
    # VERSION 文件
    _resolve_attr("VERSION_FILE").write_text(f"{version}\n")

    # pyproject.toml
    if _resolve_attr("PYPROJECT_PATH").exists():
        content = _resolve_attr("PYPROJECT_PATH").read_text()
        content = re.sub(r'version\s*=\s*"[^"]+"', f'version = "{version}"', content)
        _resolve_attr("PYPROJECT_PATH").write_text(content)


def create_git_tag(version: str, message: str = "") -> tuple[int, str]:
    """创建 Git 标签"""
    tag = f"v{version}"
    if not message:
        message = f"Release {tag}"
    code, output = _resolve_attr("run_cmd")(["git", "tag", "-a", tag, "-m", message])
    return code, output


def push_git_tag(tag: str) -> tuple[int, str]:
    """推送 Git 标签"""
    return _resolve_attr("run_cmd")(["git", "push", "origin", tag])


def get_last_tag() -> str | None:
    """获取最近的版本标签"""
    code, output = _resolve_attr("run_cmd")(["git", "describe", "--tags", "--abbrev=0", "--match=v*"])
    if code == 0 and output:
        return output
    return None
