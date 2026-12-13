"""框架探测域（detect.py 拆分）：从项目配置推断框架。

由门面 detect.py 再导出全部符号；``_detect_framework`` 为转发分发器，
子探测（``_detect_framework_from_*``）经门面解析，保替身面。
"""

from __future__ import annotations

import json
from pathlib import Path

from tools.scripts.adg_cli._detect_resolver import _facade

FRAMEWORK_SIGNATURES: dict[str, list[str]] = {
    # JavaScript/TypeScript frameworks (order matters for detection)
    "nextjs": ["next", "nextjs"],
    "react": ["react", "react-dom"],
    "vue": ["vue", "nuxt"],
    "angular": ["@angular/core"],
    "express": ["express"],
    "nestjs": ["@nestjs/core"],
    # Python frameworks
    "fastapi": ["fastapi"],
    "django": ["django"],
    "flask": ["flask"],
    # Go frameworks
    "gin": ["github.com/gin-gonic/gin"],
    # Rust frameworks
    "actix": ["actix-web"],
    "axum": ["axum"],
    # Java frameworks
    "spring-boot": ["spring-boot"],
    "spring": ["spring"],
}


def _detect_framework_from_package_json(dirpath: Path) -> str | None:
    """Detect framework from package.json."""
    pkg_path = dirpath / "package.json"
    if not pkg_path.exists():
        return None
    try:
        pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
        all_deps: dict[str, str] = {}
        for key in ("dependencies", "devDependencies"):
            if key in pkg and isinstance(pkg[key], dict):
                all_deps.update(pkg[key])
        for framework, signatures in FRAMEWORK_SIGNATURES.items():
            if any(sig in all_deps for sig in signatures):
                return framework
    except (OSError, json.JSONDecodeError):
        pass
    return None


def _detect_framework_from_python_reqs(dirpath: Path) -> str | None:
    """Detect framework from Python requirements files."""
    for req_file in ("requirements.txt", "pyproject.toml"):
        req_path = dirpath / req_file
        if not req_path.exists():
            continue
        try:
            content = req_path.read_text(encoding="utf-8").lower()
            for framework, signatures in FRAMEWORK_SIGNATURES.items():
                if any(sig.lower() in content for sig in signatures):
                    return framework
        except OSError:
            pass
    return None


def _detect_framework_from_django(dirpath: Path) -> str | None:
    """Detect Django framework."""
    # Check for manage.py
    manage_py = dirpath / "manage.py"
    if manage_py.exists():
        try:
            content = manage_py.read_text(encoding="utf-8")
            if "django" in content.lower():
                return "django"
        except OSError:
            pass

    # Check for settings.py in common locations
    for settings_path in ["settings.py", "config/settings.py", "myproject/settings.py"]:
        if (dirpath / settings_path).exists():
            return "django"
    return None


def _detect_framework_from_go_mod(dirpath: Path) -> str | None:
    """Detect framework from go.mod."""
    go_mod = dirpath / "go.mod"
    if not go_mod.exists():
        return None
    try:
        content = go_mod.read_text(encoding="utf-8")
        for framework, signatures in FRAMEWORK_SIGNATURES.items():
            if any(sig in content for sig in signatures):
                return framework
    except OSError:
        pass
    return None


def _detect_framework_from_java_build(dirpath: Path) -> str | None:
    """Detect framework from Java build files."""
    for build_file in ("pom.xml", "build.gradle", "build.gradle.kts"):
        build_path = dirpath / build_file
        if not build_path.exists():
            continue
        try:
            content = build_path.read_text(encoding="utf-8")
            if "spring" in content.lower():
                return "spring"
        except OSError:
            pass
    return None


def _detect_framework_from_cargo_toml(dirpath: Path) -> str | None:
    """Detect framework from Cargo.toml."""
    cargo_toml = dirpath / "Cargo.toml"
    if not cargo_toml.exists():
        return None
    try:
        content = cargo_toml.read_text(encoding="utf-8").lower()
        for framework, signatures in FRAMEWORK_SIGNATURES.items():
            if any(sig.lower() in content for sig in signatures):
                return framework
    except OSError:
        pass
    return None


def _detect_framework_impl(dirpath: Path, language: str | None) -> str | None:
    """Detect framework from project config files."""
    # Check package.json (Node.js/TypeScript)
    result = _facade()._detect_framework_from_package_json(dirpath)
    if result:
        return result

    # Check Python requirements
    result = _facade()._detect_framework_from_python_reqs(dirpath)
    if result:
        return result

    # Check Django
    result = _facade()._detect_framework_from_django(dirpath)
    if result:
        return result

    # Check go.mod
    result = _facade()._detect_framework_from_go_mod(dirpath)
    if result:
        return result

    # Check Java build files
    result = _facade()._detect_framework_from_java_build(dirpath)
    if result:
        return result

    # Check Rust Cargo.toml
    result = _facade()._detect_framework_from_cargo_toml(dirpath)
    if result:
        return result

    return None


def _detect_framework(dirpath: Path, language: str | None) -> str | None:
    """转发分发器：经门面解析 ``_detect_framework`` 当前属性后调用（保替身面）。"""
    facade = _facade()
    current = getattr(facade, "_detect_framework", None)
    if current is not None and current is not _detect_framework:
        return current(dirpath, language)
    return _detect_framework_impl(dirpath, language)


__all__ = [
    "FRAMEWORK_SIGNATURES",
    "_detect_framework",
    "_detect_framework_from_cargo_toml",
    "_detect_framework_from_django",
    "_detect_framework_from_go_mod",
    "_detect_framework_from_java_build",
    "_detect_framework_from_package_json",
    "_detect_framework_from_python_reqs",
    "_detect_framework_impl",
]
