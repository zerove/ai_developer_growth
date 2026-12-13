"""Language and framework detection for ADG CLI（门面）。

真源按域迁至同目录子模块：``_detect_language``（语言探测）、
``_detect_frameworks``（框架探测）、``_detect_yaml``（YAML 规则解析），
``_detect_resolver`` 为门面解析器。本门面显式再导出原全部顶层可达名
（含原导入名），保住 ``from tools.scripts.adg_cli.detect import ...``
与门面属性替换面；子模块互调经门面解析（ADR-103 解析器模式）。
"""

from __future__ import annotations

import json as json
from collections import Counter as Counter
from pathlib import Path as Path
from typing import Any as Any

from tools.scripts._common import EXTENSION_MAP as EXTENSION_MAP
from tools.scripts._common import detect_language as _common_detect_language
from tools.scripts.adg_cli._detect_frameworks import (
    FRAMEWORK_SIGNATURES as FRAMEWORK_SIGNATURES,
)
from tools.scripts.adg_cli._detect_frameworks import (
    _detect_framework as _detect_framework,
)
from tools.scripts.adg_cli._detect_frameworks import (
    _detect_framework_from_cargo_toml as _detect_framework_from_cargo_toml,
)
from tools.scripts.adg_cli._detect_frameworks import (
    _detect_framework_from_django as _detect_framework_from_django,
)
from tools.scripts.adg_cli._detect_frameworks import (
    _detect_framework_from_go_mod as _detect_framework_from_go_mod,
)
from tools.scripts.adg_cli._detect_frameworks import (
    _detect_framework_from_java_build as _detect_framework_from_java_build,
)
from tools.scripts.adg_cli._detect_frameworks import (
    _detect_framework_from_package_json as _detect_framework_from_package_json,
)
from tools.scripts.adg_cli._detect_frameworks import (
    _detect_framework_from_python_reqs as _detect_framework_from_python_reqs,
)
from tools.scripts.adg_cli._detect_language import (
    CONFIG_MARKERS as CONFIG_MARKERS,
)
from tools.scripts.adg_cli._detect_language import (
    _check_config_markers as _check_config_markers,
)
from tools.scripts.adg_cli._detect_language import (
    _count_extension_languages as _count_extension_languages,
)
from tools.scripts.adg_cli._detect_language import (
    _detect_language_from_file as _detect_language_from_file,
)
from tools.scripts.adg_cli._detect_language import (
    _detect_language_impl as _detect_language_impl,
)
from tools.scripts.adg_cli._detect_language import (
    detect_language as detect_language,
)
from tools.scripts.adg_cli._detect_yaml import _RULE_SECTIONS as _RULE_SECTIONS
from tools.scripts.adg_cli._detect_yaml import _apply_rule_field as _apply_rule_field
from tools.scripts.adg_cli._detect_yaml import _finalize_rule as _finalize_rule
from tools.scripts.adg_cli._detect_yaml import (
    _handle_kv_section_line as _handle_kv_section_line,
)
from tools.scripts.adg_cli._detect_yaml import (
    _handle_skip_patterns_line as _handle_skip_patterns_line,
)
from tools.scripts.adg_cli._detect_yaml import _load_yaml as _load_yaml
from tools.scripts.adg_cli._detect_yaml import _process_line as _process_line
from tools.scripts.adg_cli._detect_yaml import (
    _process_section_content as _process_section_content,
)
from tools.scripts.adg_cli._detect_yaml import (
    _process_top_level_key as _process_top_level_key,
)
from tools.scripts.adg_cli._detect_yaml import _simple_yaml_parse as _simple_yaml_parse
from tools.scripts.adg_cli._paths import MAX_FILES as MAX_FILES
from tools.scripts.adg_cli._paths import is_skipped_dir as is_skipped_dir

__all__ = [
    "CONFIG_MARKERS",
    "Counter",
    "EXTENSION_MAP",
    "FRAMEWORK_SIGNATURES",
    "MAX_FILES",
    "Path",
    "Any",
    "_RULE_SECTIONS",
    "_apply_rule_field",
    "_check_config_markers",
    "_common_detect_language",
    "_count_extension_languages",
    "_detect_framework",
    "_detect_framework_from_cargo_toml",
    "_detect_framework_from_django",
    "_detect_framework_from_go_mod",
    "_detect_framework_from_java_build",
    "_detect_framework_from_package_json",
    "_detect_framework_from_python_reqs",
    "_detect_language_from_file",
    "_detect_language_impl",
    "_finalize_rule",
    "_handle_kv_section_line",
    "_handle_skip_patterns_line",
    "_load_yaml",
    "_process_line",
    "_process_section_content",
    "_process_top_level_key",
    "_simple_yaml_parse",
    "detect_language",
    "is_skipped_dir",
    "json",
]
