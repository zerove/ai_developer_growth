"""adg_bootstrap 复制逻辑（ADR-133 拆分：逐字迁移）。"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from tools.scripts._adg_bootstrap_constants import CORE_JCODE_SCRIPTS as CORE_JCODE_SCRIPTS
from tools.scripts._adg_bootstrap_constants import EXTRA_JCODE_SCRIPTS as EXTRA_JCODE_SCRIPTS
from tools.scripts._adg_bootstrap_constants import FRAMEWORK_COMMON_DIRS as FRAMEWORK_COMMON_DIRS
from tools.scripts._adg_bootstrap_constants import PROJECT_ROOT as PROJECT_ROOT
from tools.scripts._adg_bootstrap_facade import _FACADE_SUBMODULES as _FACADE_SUBMODULES


def copy_jcode_scripts(target: Path, minimal: bool) -> int:
    """复制 .jcode/scripts 核心脚本。"""
    src_dir = PROJECT_ROOT / ".jcode" / "scripts"
    dst_dir = target / ".jcode" / "scripts"
    dst_dir.mkdir(parents=True, exist_ok=True)
    scripts = CORE_JCODE_SCRIPTS + ([] if minimal else EXTRA_JCODE_SCRIPTS)
    count = 0
    for name in scripts:
        src = src_dir / name
        if src.exists():
            shutil.copy2(src, dst_dir / name)
            count += 1
    # hooks_runner 的依赖
    for dep_name in ("auto_fix.py", "quality_gate.py"):
        dep_src = PROJECT_ROOT / "tools" / "scripts" / dep_name
        if not minimal and dep_src.exists():
            shutil.copy2(dep_src, dst_dir / f"_dep_{dep_name}")
            count += 1
    # 门面子模块真源见 _FACADE_SUBMODULES（含 ADR 溯源注释）
    for sub_name in _FACADE_SUBMODULES:
        sub_src = PROJECT_ROOT / "tools" / "scripts" / sub_name
        if not minimal and sub_src.exists():
            shutil.copy2(sub_src, dst_dir / sub_name)
            count += 1
    return count


def copy_tools_scripts(target: Path, minimal: bool) -> int:
    """复制 tools/scripts 运行时依赖（.jcode 脚本按约定从 <root>/tools/scripts 导入）。"""
    src_dir = PROJECT_ROOT / "tools" / "scripts"
    dst_dir = target / "tools" / "scripts"
    dst_dir.mkdir(parents=True, exist_ok=True)
    deps = [
        "_common.py",
        "_common_ast.py",
        "_common_commands.py",
        "_common_errors.py",
        "_common_hashing.py",
        "_common_languages.py",
        "_common_output.py",
        "_common_paths.py",
        "_common_rules.py",
        "_common_yaml.py",
        "_config_loader.py",
        "_paths.py",
        "language_registry.py",
        "app_config.py",
    ]
    if not minimal:
        deps += ["quality_gate.py", "auto_fix.py", *_FACADE_SUBMODULES]
    count = 0
    for name in deps:
        src = src_dir / name
        if src.exists():
            shutil.copy2(src, dst_dir / name)
            count += 1
    # adg_cli 的检查链依赖 rules_engine（语言无关规则引擎），完整移植
    re_src = PROJECT_ROOT / "tools" / "scripts" / "rules_engine"
    if not minimal and re_src.is_dir():
        shutil.copytree(
            re_src,
            dst_dir / "rules_engine",
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        count += len(list((dst_dir / "rules_engine").rglob("*.py")))
    # 包结构标记，保证 python -m tools.scripts.adg_cli 可用
    (target / "tools" / "__init__.py").touch(exist_ok=True)
    (dst_dir / "__init__.py").touch(exist_ok=True)
    return count


def adapt_hooks_config(target: Path, langs: list[str]) -> bool:
    """读取本仓库 hooks.json，按目标语言裁剪后写入。"""
    src = PROJECT_ROOT / ".jcode" / "hooks.json"
    if not src.exists():
        print("  ⚠️ 源 hooks.json 不存在，跳过")
        return False
    config = json.loads(src.read_text(encoding="utf-8"))
    primary_lang = langs[0]
    hooks = config.get("hooks", {})
    for trigger, entries in hooks.items():
        kept = []
        for entry in entries:
            cmd = entry.get("command", "")
            # 按主语言替换 --lang 参数；文档类检查对非 python 项目默认跳过
            if "--lang python" in cmd:
                entry["command"] = cmd.replace("--lang python", f"--lang {primary_lang}")
            kept.append(entry)
        hooks[trigger] = kept
    dst = target / ".jcode" / "hooks.json"
    dst.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    return True


def copy_framework_rules(target: Path, langs: list[str], minimal: bool) -> int:
    """复制 ai-dev-framework 公共规则与所选语言规则。"""
    fw = PROJECT_ROOT / "ai-dev-framework"
    if not fw.exists():
        print("  ⚠️ ai-dev-framework 不存在，跳过规则复制")
        return 0
    dst_fw = target / ".adg" / "framework"
    dst_fw.mkdir(parents=True, exist_ok=True)
    count = 0
    for d in FRAMEWORK_COMMON_DIRS:
        src = fw / d
        if src.is_dir():
            shutil.copytree(
                src,
                dst_fw / d,
                dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
            )
            count += 1
    if minimal:
        return count
    languages_dst = dst_fw / "languages"
    languages_dst.mkdir(exist_ok=True)
    for lang in langs:
        src = fw / "languages" / lang
        if src.is_dir():
            shutil.copytree(src, languages_dst / lang, dirs_exist_ok=True)
            count += 1
    return count


__all__ = [
    "_FACADE_SUBMODULES",
    "adapt_hooks_config",
    "copy_framework_rules",
    "copy_jcode_scripts",
    "copy_tools_scripts",
]
