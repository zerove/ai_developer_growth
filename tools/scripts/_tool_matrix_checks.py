"""AI Tool Matrix 检查域混入：模型/工具版本检查（方法体逐字搬移）。

消费须从门面 ``tools.scripts.update_ai_tool_matrix`` 导入组合类；
直接导入本混入将缺其他域方法。
本模块自持 ``logger``（``logging.getLogger(__name__)``），不依赖门面绑定。
"""

from __future__ import annotations

import json
import logging
import re
import subprocess
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from tools.scripts._tool_matrix_models import ModelInfo
from tools.scripts._tool_matrix_parse import SourceType, ToolInfo

logger = logging.getLogger(__name__)


class _ToolMatrixCheckMixin:
    """检查域混入：check_model_updates/_check_github_releases/_check_pypi/_check_cli_versions。（混入，方法体逐字搬移）。"""

    if TYPE_CHECKING:
        tools: dict[str, ToolInfo]
        models: dict[str, ModelInfo]
        cache: dict[str, Any]

        def _save_cache(self) -> None: ...

    async def check_model_updates(self) -> list[str]:
        """Check for model updates from various sources."""
        updates = []

        # Check GitHub releases for open source models
        for model_name, model in self.models.items():
            if model.provider.lower() in ["deepseek", "qwen"]:
                update = await self._check_github_releases(model_name, model.provider)
                if update:
                    updates.append(update)
                    model.latest_version = update
                    model.update_available = True

        # Check PyPI for Python-based tools
        for tool_name, tool in self.tools.items():
            if tool.source_type == SourceType.PYPI:
                update = await self._check_pypi(tool_name)
                if update:
                    updates.append(f"{tool_name}: {tool.current_version} -> {update}")
                    tool.latest_version = update
                    tool.update_available = True

        return updates

    async def _check_github_releases(self, model_name: str, provider: str) -> str | None:
        """Check GitHub for latest releases."""
        repo_map = {
            "deepseek": "deepseek-ai/DeepSeek-V3",
            "qwen": "QwenLM/Qwen2.5-Coder",
        }

        repo = repo_map.get(provider.lower())
        if not repo:
            return None

        try:
            cache_key = f"github_{repo}"
            cached = self.cache.get(cache_key)
            if cached and cached.get("checked_at"):
                checked = datetime.fromisoformat(cached["checked_at"])
                if datetime.now() - checked < timedelta(hours=24):
                    version: str | None = cached.get("latest_version")
                    return version

            # Use gh CLI if available
            result = subprocess.run(
                [
                    "gh",
                    "release",
                    "list",
                    "--repo",
                    repo,
                    "--limit",
                    "1",
                    "--json",
                    "tagName",
                ],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode == 0:
                releases = json.loads(result.stdout)
                if releases:
                    version = releases[0]["tagName"]
                    self.cache[cache_key] = {
                        "latest_version": version,
                        "checked_at": datetime.now().isoformat(),
                    }
                    self._save_cache()
                    return version
        except (
            subprocess.SubprocessError,
            json.JSONDecodeError,
            KeyError,
            IndexError,
            subprocess.TimeoutExpired,
        ) as e:
            logger.debug(f"Failed to check GitHub releases for {repo}: {e}")

        return None

    async def _check_pypi(self, package_name: str) -> str | None:
        """Check PyPI for latest version."""
        try:
            cache_key = f"pypi_{package_name}"
            cached = self.cache.get(cache_key)
            if cached and cached.get("checked_at"):
                checked = datetime.fromisoformat(cached["checked_at"])
                if datetime.now() - checked < timedelta(hours=24):
                    version: str | None = cached.get("latest_version")
                    return version

            result = subprocess.run(
                ["pip", "index", "versions", package_name],
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode == 0:
                # Parse output like "Available versions: 1.0.0, 1.0.1, 1.1.0"
                match = re.search(r"Available versions: (.+)", result.stdout)
                if match:
                    versions = [v.strip() for v in match.group(1).split(",")]
                    if versions:
                        latest = versions[-1]
                        self.cache[cache_key] = {
                            "latest_version": latest,
                            "checked_at": datetime.now().isoformat(),
                        }
                        self._save_cache()
                        return latest
        except (subprocess.SubprocessError, re.error, IndexError) as e:
            logger.debug(f"Failed to check PyPI for {package_name}: {e}")

        return None

    def _check_cli_versions(self) -> list[str]:
        """Check installed CLI tool versions."""
        updates: list[str] = []
        cli_tools = {
            "jcode": ["jcode", "--version"],
            "opencode": ["opencode", "--version"],
            "cursor": ["cursor", "--version"],
            "zed": ["zed", "--version"],
            "code": ["code", "--version"],
        }

        for name, cmd in cli_tools.items():
            try:
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
                if result.returncode == 0:
                    version = result.stdout.strip()
                    if name in self.tools:
                        self.tools[name].current_version = version
            except FileNotFoundError:
                pass
            except (subprocess.SubprocessError, OSError) as e:
                logger.debug(f"Failed to check {name}: {e}")

        return updates
