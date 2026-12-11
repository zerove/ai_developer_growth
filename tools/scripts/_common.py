"""Shared utilities 转发壳（ADR-096）。真源分居七个 `_common_*` 模块。

保留 `import subprocess` 以兼容 `tools.scripts._common.subprocess.run`
patch 面（ADR-093 锁定）；91 处导入与 `.jcode` 垫片零改动。
"""

from __future__ import annotations

import subprocess  # noqa: F401  (patch 兼容面, 见上)

from tools.scripts._common_ast import (  # noqa: F401
    child_by_type,
    find_first,
    find_first_at_depth,
    node_text,
)
from tools.scripts._common_commands import (  # noqa: F401
    DEFAULT_COMMAND_TIMEOUT,
    _parse_git_name_lines,
    _run_git_name_only,
    git_changed_files,
    git_staged_files,
    git_unstaged_files,
    git_untracked_files,
    run_command,
)
from tools.scripts._common_errors import handle_error, safe_import  # noqa: F401
from tools.scripts._common_hashing import file_hash, file_hash_full  # noqa: F401
from tools.scripts._common_languages import (  # noqa: F401
    EXCLUDE_DIRS,
    EXTENSION_MAP,
    RULE_ID_PREFIXES,
    SUPPORTED_EXTENSIONS,
    detect_language,
    detect_language_from_file,
    discover_languages,
    rule_id_prefix,
)
from tools.scripts._common_output import (  # noqa: F401
    _FAILURE_HEAD_LINES,
    _MAX_FAILURE_LINES,
    filter_supported_files,
    print_check,
    print_section,
    walk_files,
)
from tools.scripts._common_paths import (  # noqa: F401
    GOVERNANCE_DOCS,
    framework_dir,
    ruff_command,
    rules_dir,
)
from tools.scripts._common_rules import (  # noqa: F401
    SeverityCountsMixin,
    load_cache,
    merge_anti_patterns,
    save_cache,
    superseded_rule_ids,
)
from tools.scripts._common_yaml import load_yaml, save_yaml  # noqa: F401
from tools.scripts._paths import get_project_root  # noqa: F401
