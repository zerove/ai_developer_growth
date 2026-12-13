"""rule_registry 命令域真源（ADR-139）：各 cmd_* 处理器。"""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import yaml

from tools.scripts._common import file_hash
from tools.scripts._rule_registry_resolver import _resolve_attr
from tools.scripts._rule_registry_storage import _load_registry as _load_registry
from tools.scripts._rule_registry_storage import _packs_dir as _packs_dir
from tools.scripts._rule_registry_storage import _registry_file as _registry_file
from tools.scripts._rule_registry_storage import _save_registry as _save_registry
from tools.scripts._rule_registry_storage import init_registry as init_registry


def cmd_init(args: argparse.Namespace) -> None:
    """Initialize the registry."""
    _resolve_attr("init_registry")()


def cmd_list(args: argparse.Namespace) -> None:
    """List all available rule packs."""
    reg = _resolve_attr("_load_registry")()
    packs = reg.get("packs", {})
    if not packs:
        if getattr(args, "json", False):
            print(json.dumps({}, ensure_ascii=False))
        else:
            print("No packs")
        return
    if getattr(args, "json", False):
        print(json.dumps(packs, ensure_ascii=False))
        return
    for pack_id, info in packs.items():
        print(f"  {pack_id}: v{info.get('version', '?')} - {info.get('description', 'No description')}")


def cmd_publish(args: argparse.Namespace) -> None:
    """Publish a rule pack to the registry."""
    source = Path(args.source)
    if not source.exists():
        print(f"not found: {source}")
        return

    name = args.name or source.stem
    version = args.version or "1.0.0"

    # Load source pack
    with open(source) as f:
        data = yaml.safe_load(f)

    if not isinstance(data, dict):
        print("Invalid pack format")
        return

    rule_count = len(data.get("anti_patterns", []))
    if rule_count == 0:
        print("Empty pack")
        return

    # Copy to registry
    dest_dir = _resolve_attr("_registry_file")().parent / "packs" / name
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{version}.yml"
    shutil.copy2(args.source, dest)

    # Update registry
    reg = _resolve_attr("_load_registry")()
    reg["packs"][name] = {
        "version": version,
        "source": str(source),
        "rule_count": rule_count,
        "hash": file_hash(dest),
        "published": datetime.now(timezone.utc).isoformat(),
        "updated": datetime.now(timezone.utc).isoformat(),
        "description": args.description or f"Rule pack: {name}",
        "tags": args.tags.split(",") if args.tags else [],
    }
    _resolve_attr("_save_registry")(reg)

    print(f"✅ Published: {name} v{version} ({rule_count} rules)")


def cmd_install(args: argparse.Namespace) -> None:
    """Install a rule pack to a project."""
    reg = _resolve_attr("_load_registry")()
    pack_name = getattr(args, "pack", getattr(args, "name", None))
    pack = reg.get("packs", {}).get(pack_name)
    if not pack:
        print(f"not found: {pack_name}")
        return

    project_dir = getattr(args, "project_dir", getattr(args, "dest", None))
    dest = Path(project_dir) if project_dir else Path(".")
    dest.mkdir(parents=True, exist_ok=True)

    # Create .ai-rules directory
    ai_rules_dir = dest / ".ai-rules"
    ai_rules_dir.mkdir(parents=True, exist_ok=True)

    # Copy rules - if pack has explicit "rules" list, use it; otherwise use the pack's source file
    rules = pack.get("rules")
    if rules:
        for rule_file in rules:
            src = Path(pack["source"]).parent / rule_file
            dst = ai_rules_dir / rule_file
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    elif "source" in pack and Path(pack["source"]).exists():
        # Copy the main pack file
        src = Path(pack["source"])
        dst = ai_rules_dir / f"{pack_name}.yml"
        shutil.copy2(src, dst)
    else:
        # Try to find pack file in packs directory
        pack_file = _resolve_attr("_packs_dir")() / f"{pack_name}.yml"
        if pack_file.exists():
            dst = ai_rules_dir / f"{pack_name}.yml"
            shutil.copy2(pack_file, dst)
        else:
            print(f"not found: {pack_name}")
            return

    print(f"✅ Installed: {pack_name}")


def cmd_search(args: argparse.Namespace) -> None:
    """Search rule packs by keyword."""
    reg = _resolve_attr("_load_registry")()
    query = args.query.lower()
    found = []
    for pack_id, info in reg.get("packs", {}).items():
        if query in pack_id.lower() or query in info.get("description", "").lower():
            found.append({pack_id: info})
            if not getattr(args, "json", False):
                print(f"Found: {pack_id} (v{info['version']}): {info.get('description', 'No description')}")
    if not found:
        if getattr(args, "json", False):
            print(json.dumps({}, ensure_ascii=False))
        else:
            print("No packs matching")
    elif getattr(args, "json", False):
        # Convert list of single-key dicts to a single dict
        result = {}
        for item in found:
            result.update(item)
        print(json.dumps(result, ensure_ascii=False))


def cmd_info(args: argparse.Namespace) -> None:
    """Show info about a rule pack."""
    reg = _resolve_attr("_load_registry")()
    pack_name = getattr(args, "pack", getattr(args, "name", None))
    pack = reg.get("packs", {}).get(pack_name)
    if not pack:
        if getattr(args, "json", False):
            print(json.dumps({}, ensure_ascii=False))
        else:
            print(f"not found: {pack_name}")
        return

    if getattr(args, "json", False):
        # Output as {pack_name: pack_info}
        print(json.dumps({pack_name: pack}, ensure_ascii=False))
        return

    print(f"Name: {pack_name}")
    print(f"Version: {pack['version']}")
    print(f"Description: {pack.get('description', 'N/A')}")
    print(f"Rule count: {pack.get('rule_count', 'N/A')}")
    print(f"Published: {pack.get('published', 'N/A')}")
    print(f"Updated: {pack.get('updated', 'N/A')}")


def cmd_remove(args: argparse.Namespace) -> None:
    """Remove a rule pack from the registry."""
    reg = _resolve_attr("_load_registry")()
    pack_name = getattr(args, "pack", getattr(args, "name", None))
    if pack_name not in reg.get("packs", {}):
        print(f"not found: {pack_name}")
        return

    # Also delete pack file if exists
    pack_file = _resolve_attr("_packs_dir")() / f"{pack_name}.yml"
    if pack_file.exists():
        pack_file.unlink()

    del reg["packs"][pack_name]
    _resolve_attr("_save_registry")(reg)
    print(f"✅ Removed: {pack_name}")
