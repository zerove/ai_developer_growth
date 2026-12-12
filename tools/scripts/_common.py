"""Shared utilities 转发壳（ADR-096）。真源分居七个 `_common_*` 模块。

保留 `import subprocess` 以兼容 `tools.scripts._common.subprocess.run`
patch 面（ADR-093 锁定）；91 处导入与 `.jcode` 垫片零改动。
"""

from __future__ import annotations

import subprocess  # noqa: F401  (patch 兼容面, 见上)

from tools.scripts._common_ast import (  # noqa: F401
    child_by_type as child_by_type,
)
from tools.scripts._common_ast import (
    find_first as find_first,
)
from tools.scripts._common_ast import (
    find_first_at_depth as find_first_at_depth,
)
from tools.scripts._common_ast import (
    node_text as node_text,
)
from tools.scripts._common_commands import (  # noqa: F401
    DEFAULT_COMMAND_TIMEOUT as DEFAULT_COMMAND_TIMEOUT,
)
from tools.scripts._common_commands import (
    _parse_git_name_lines as _parse_git_name_lines,
)
from tools.scripts._common_commands import (
    _run_git_name_only as _run_git_name_only,
)
from tools.scripts._common_commands import (
    git_changed_files as git_changed_files,
)
from tools.scripts._common_commands import (
    git_staged_files as git_staged_files,
)
from tools.scripts._common_commands import (
    git_unstaged_files as git_unstaged_files,
)
from tools.scripts._common_commands import (
    git_untracked_files as git_untracked_files,
)
from tools.scripts._common_commands import (
    run_command as run_command,
)
from tools.scripts._common_errors import handle_error as handle_error  # noqa: F401
from tools.scripts._common_errors import safe_import as safe_import
from tools.scripts._common_hashing import file_hash as file_hash  # noqa: F401
from tools.scripts._common_hashing import file_hash_full as file_hash_full
from tools.scripts._common_languages import (  # noqa: F401
    EXCLUDE_DIRS as EXCLUDE_DIRS,
)
from tools.scripts._common_languages import (
    EXTENSION_MAP as EXTENSION_MAP,
)
from tools.scripts._common_languages import (
    RULE_ID_PREFIXES as RULE_ID_PREFIXES,
)
from tools.scripts._common_languages import (
    SUPPORTED_EXTENSIONS as SUPPORTED_EXTENSIONS,
)
from tools.scripts._common_languages import (
    detect_language as detect_language,
)
from tools.scripts._common_languages import (
    detect_language_from_file as detect_language_from_file,
)
from tools.scripts._common_languages import (
    discover_languages as discover_languages,
)
from tools.scripts._common_languages import (
    rule_id_prefix as rule_id_prefix,
)
from tools.scripts._common_output import (  # noqa: F401
    _FAILURE_HEAD_LINES as _FAILURE_HEAD_LINES,
)
from tools.scripts._common_output import (
    _MAX_FAILURE_LINES as _MAX_FAILURE_LINES,
)
from tools.scripts._common_output import (
    filter_supported_files as filter_supported_files,
)
from tools.scripts._common_output import (
    print_check as print_check,
)
from tools.scripts._common_output import (
    print_section as print_section,
)
from tools.scripts._common_output import (
    walk_files as walk_files,
)
from tools.scripts._common_paths import (  # noqa: F401
    GOVERNANCE_DOCS as GOVERNANCE_DOCS,
)
from tools.scripts._common_paths import (
    framework_dir as framework_dir,
)
from tools.scripts._common_paths import (
    ruff_command as ruff_command,
)
from tools.scripts._common_paths import (
    rules_dir as rules_dir,
)
from tools.scripts._common_rules import (  # noqa: F401
    SeverityCountsMixin as SeverityCountsMixin,
)
from tools.scripts._common_rules import (
    load_cache as load_cache,
)
from tools.scripts._common_rules import (
    merge_anti_patterns as merge_anti_patterns,
)
from tools.scripts._common_rules import (
    save_cache as save_cache,
)
from tools.scripts._common_rules import (
    superseded_rule_ids as superseded_rule_ids,
)
from tools.scripts._common_yaml import load_yaml as load_yaml  # noqa: F401
from tools.scripts._common_yaml import save_yaml as save_yaml
from tools.scripts._paths import get_project_root as get_project_root  # noqa: F401
