#!/usr/bin/env python3
"""Rule Registry 门面（ADR-139），真源见 _rule_registry_storage/_cmds/_cli 子模块。"""

from __future__ import annotations

import argparse as argparse
import json as json
import shutil as shutil
import sys
from datetime import datetime as datetime
from datetime import timezone as timezone
from pathlib import Path as Path
from typing import Any as Any

import yaml as yaml

try:
    from tools.scripts import _bootstrap
except ModuleNotFoundError:
    import _bootstrap  # type: ignore[no-redef]  # noqa: F401

from tools.scripts._common import file_hash as file_hash  # noqa: E402
from tools.scripts._common import handle_error as handle_error  # noqa: E402
from tools.scripts._rule_registry_cli import main as main
from tools.scripts._rule_registry_cmds import cmd_info as cmd_info
from tools.scripts._rule_registry_cmds import cmd_init as cmd_init
from tools.scripts._rule_registry_cmds import cmd_install as cmd_install
from tools.scripts._rule_registry_cmds import cmd_list as cmd_list
from tools.scripts._rule_registry_cmds import cmd_publish as cmd_publish
from tools.scripts._rule_registry_cmds import cmd_remove as cmd_remove
from tools.scripts._rule_registry_cmds import cmd_search as cmd_search
from tools.scripts._rule_registry_storage import _load_disk_cache as _load_disk_cache
from tools.scripts._rule_registry_storage import _load_registry as _load_registry
from tools.scripts._rule_registry_storage import _packs_dir as _packs_dir
from tools.scripts._rule_registry_storage import _registry_dir as _registry_dir
from tools.scripts._rule_registry_storage import _registry_file as _registry_file
from tools.scripts._rule_registry_storage import _save_disk_cache as _save_disk_cache
from tools.scripts._rule_registry_storage import _save_registry as _save_registry
from tools.scripts._rule_registry_storage import init_registry as init_registry

__all__ = [
    "_load_registry",
    "_save_registry",
    "cmd_info",
    "cmd_init",
    "cmd_install",
    "cmd_list",
    "cmd_publish",
    "cmd_remove",
    "cmd_search",
    "init_registry",
    "main",
]


if __name__ == "__main__":
    sys.exit(main())
