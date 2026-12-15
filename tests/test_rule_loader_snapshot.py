"""按语言只读快照（snapshot）语义回归。

锁定四条契约：
1. 快照命中不取独占锁（``_disk_cache_lock`` 不被调用为独占）；
2. 快照命中不重写磁盘缓存文件（mtime/内容不变）；
3. 深拷贝防污染：就地修改返回值后，清内存缓存再取仍得纯净内容；
4. 键隔离：language / framework_dir / rules_hash 任一不同互不串扰，
   未知语言与空哈希仍走既有回退（嵌入式规则）。

实现经不同导入别名各持一份模块对象，故本文件只用 ``tools.*`` 别名，
并在每个用例前后清内存缓存与快照缓存以隔离用例间状态
（快照缓存本身在生产/测试夹具层按三元键隔离，此处清理由用例自负）。
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest import mock

import pytest
import yaml

from tools.scripts.rules_engine import rule_loader


@pytest.fixture(autouse=True)
def _reset_snapshot_state() -> None:
    rule_loader._RULE_CACHE.clear()
    rule_loader._RULE_SNAPSHOT_CACHE.clear()
    yield
    rule_loader._RULE_CACHE.clear()
    rule_loader._RULE_SNAPSHOT_CACHE.clear()


@pytest.fixture
def fw_dir(tmp_path: Path) -> Path:
    rules_dir = tmp_path / "framework" / "languages" / "python" / "rules.d"
    rules_dir.mkdir(parents=True)
    (rules_dir / "anti_patterns.yml").write_text(
        yaml.dump(
            {
                "anti_patterns": [
                    {
                        "id": "py-snap",
                        "name": "snapshot rule",
                        "severity": "warning",
                        "category": "style",
                        "pattern": r"\bsnap\s*\(",
                        "message": "snap",
                    }
                ],
                "thresholds": {"max_complexity": 10},
                "naming": {"function": "snake_case"},
            }
        )
    )
    common_dir = tmp_path / "framework" / "common"
    common_dir.mkdir()
    (common_dir / "security.yml").write_text(yaml.dump({"anti_patterns": []}))
    return tmp_path / "framework"


def _exploding_exclusive_lock():
    """独占锁替身：snapshot 命中路径若误入独占锁立即失败。"""
    import contextlib

    @contextlib.contextmanager
    def _lock(*, shared: bool):
        assert shared, "snapshot 命中路径不得取独占锁"
        yield

    return _lock


class TestSnapshotHitSkipsLockAndDiskRewrite:
    def test_snapshot_hit_takes_no_exclusive_lock(self, fw_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        first = rule_loader.load_rules("python", fw_dir)
        assert any(p["id"] == "py-snap" for p in first["anti_patterns"])
        rule_loader._RULE_CACHE.clear()
        monkeypatch.setattr(rule_loader, "_disk_cache_lock", _exploding_exclusive_lock())
        second = rule_loader.load_rules("python", fw_dir)
        assert second == first
        assert second is not first

    def test_snapshot_hit_does_not_rewrite_disk_file(self, fw_dir: Path) -> None:
        rule_loader.load_rules("python", fw_dir)
        cache_file = rule_loader._DISK_CACHE_FILE
        assert cache_file.exists()
        before_bytes = cache_file.read_bytes()
        before_mtime_ns = cache_file.stat().st_mtime_ns
        rule_loader._RULE_CACHE.clear()
        rule_loader.load_rules("python", fw_dir)
        assert cache_file.read_bytes() == before_bytes
        assert cache_file.stat().st_mtime_ns == before_mtime_ns


class TestSnapshotDeepCopyIsolation:
    def test_mutating_returned_rules_does_not_pollute_snapshot(self, fw_dir: Path) -> None:
        first = rule_loader.load_rules("python", fw_dir)
        first["anti_patterns"].append({"id": "polluted"})
        first["thresholds"]["max_complexity"] = 999
        rule_loader._RULE_CACHE.clear()
        second = rule_loader.load_rules("python", fw_dir)
        assert all(p["id"] != "polluted" for p in second["anti_patterns"])
        assert second["thresholds"]["max_complexity"] == 10

    def test_mutating_snapshot_hit_does_not_pollute_next_hit(self, fw_dir: Path) -> None:
        rule_loader.load_rules("python", fw_dir)
        rule_loader._RULE_CACHE.clear()
        hit = rule_loader.load_rules("python", fw_dir)
        hit["anti_patterns"].clear()
        rule_loader._RULE_CACHE.clear()
        again = rule_loader.load_rules("python", fw_dir)
        assert any(p["id"] == "py-snap" for p in again["anti_patterns"])


class TestSnapshotKeyIsolation:
    def test_different_language_isolated(self, fw_dir: Path) -> None:
        py = rule_loader.load_rules("python", fw_dir)
        rust = rule_loader.load_rules("rust", fw_dir)
        py_ids = {p["id"] for p in py["anti_patterns"]}
        rust_ids = {p["id"] for p in rust["anti_patterns"]}
        assert "py-snap" in py_ids
        assert "py-snap" not in rust_ids
        assert py is not rust

    def test_different_framework_dir_isolated(self, fw_dir: Path, tmp_path: Path) -> None:
        other = tmp_path / "other"
        other_rules = other / "languages" / "python" / "rules.d"
        other_rules.mkdir(parents=True)
        (other_rules / "anti_patterns.yml").write_text(
            yaml.dump({"anti_patterns": [{"id": "py-other", "severity": "info"}]})
        )
        (other / "common").mkdir()
        (other / "common" / "security.yml").write_text(yaml.dump({"anti_patterns": []}))
        first = rule_loader.load_rules("python", fw_dir)
        second = rule_loader.load_rules("python", other)
        assert any(p["id"] == "py-snap" for p in first["anti_patterns"])
        assert any(p["id"] == "py-other" for p in second["anti_patterns"])
        assert all(p["id"] != "py-snap" for p in second["anti_patterns"])

    def test_rules_hash_change_invalidates_snapshot(self, fw_dir: Path) -> None:
        rule_loader.load_rules("python", fw_dir)
        rule_file = fw_dir / "languages" / "python" / "rules.d" / "anti_patterns.yml"
        rule_file.write_text(
            yaml.dump(
                {
                    "anti_patterns": [{"id": "py-changed", "severity": "error"}],
                    "thresholds": {},
                    "naming": {},
                }
            )
        )
        rule_loader._RULE_CACHE.clear()
        refreshed = rule_loader.load_rules("python", fw_dir)
        assert any(p["id"] == "py-changed" for p in refreshed["anti_patterns"])
        assert all(p["id"] != "py-snap" for p in refreshed["anti_patterns"])

    def test_equivalent_framework_dir_spellings_share_snapshot(self, fw_dir: Path) -> None:
        first = rule_loader.load_rules("python", fw_dir)
        rule_loader._RULE_CACHE.clear()
        via_dotdot = fw_dir / "common" / ".."
        second = rule_loader.load_rules("python", via_dotdot)
        assert second == first
        assert second is not first


class TestSnapshotFallbackSemantics:
    def test_unknown_language_fallback_unchanged(self, tmp_path: Path) -> None:
        result = rule_loader.load_rules("nonexistent-xyz", tmp_path)
        assert "anti_patterns" in result
        # 空哈希（无规则文件可哈希）键隔离下重复调用仍稳定返回回退结果
        again = rule_loader.load_rules("nonexistent-xyz", tmp_path)
        assert again == result

    def test_empty_hash_key_is_three_part(self, tmp_path: Path) -> None:
        key = rule_loader._snapshot_key("nonexistent-xyz", tmp_path, "")
        assert key[0] == "nonexistent-xyz"
        assert key[2] == ""
        assert key[1] == str(tmp_path.resolve())

    def test_write_path_still_persists_disk_cache(self, fw_dir: Path) -> None:
        # 快照未命中时仍走独占事务落盘（ADR-075 不被绕过）
        rule_loader.load_rules("python", fw_dir)
        data = json.loads(rule_loader._DISK_CACHE_FILE.read_text())
        assert data
        assert all(isinstance(v, dict) for v in data.values())

    def test_disk_hit_backfills_snapshot(self, fw_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        rule_loader.load_rules("python", fw_dir)
        rule_loader._RULE_CACHE.clear()
        rule_loader._RULE_SNAPSHOT_CACHE.clear()
        disk_hit = rule_loader.load_rules("python", fw_dir)
        assert any(p["id"] == "py-snap" for p in disk_hit["anti_patterns"])
        # 磁盘命中后快照已回填：再清内存缓存可脱离磁盘（连文件都不读）命中
        rule_loader._RULE_CACHE.clear()
        with mock.patch.object(rule_loader, "_load_disk_cache_locked", side_effect=AssertionError("不应读盘")):
            again = rule_loader.load_rules("python", fw_dir)
        assert again == disk_hit
