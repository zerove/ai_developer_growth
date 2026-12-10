#!/usr/bin/env bash
# pre-commit 本地钩子的解释器解析脚本（2026-12-10）。
#
# 背景: .pre-commit-config.yaml 的本地钩子（language: system）原用裸 `python`，
# 在本机它解析到 mise 的 3.15（无项目依赖 loguru 等），hooks_runner 导入即崩，
# 门禁被迫绕过。直接写死 `.venv/bin/python` 又会在 CI 挂掉：CI 作业
# （jobs-pre-commit.yml）用 setup-python + `pip install -e .[...]` 把依赖装进
# 系统 python，仓库里没有 .venv 文件（被 gitignore）。
#
# 口径: 存在 `.venv/bin/python`（已 `uv sync` 的开发机）时用它；否则回退
# PATH 的 `python`（CI 或未建 venv 的场景）。回退不保证依赖齐全——
# 在无 venv 机器上首次提交前请先 `uv sync`。
#
# 用法: bash tools/scripts/hooks/precommit_python.sh <python args...>
set -euo pipefail

if [ -x ".venv/bin/python" ]; then
    exec .venv/bin/python "$@"
fi

exec python "$@"
