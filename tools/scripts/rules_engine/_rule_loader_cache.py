"""rule_loader 磁盘/内存缓存（拆分自 rule_loader，见 ADR-099~105 波次）。

缓存真源定义在本文件，门面以同一对象绑定再导出；``_DISK_CACHE_DIR``/
``_DISK_CACHE_FILE`` 为不可变 Path，调用时一律经门面解析当前属性值
（ADR-103 解析器模式），保住测试对门面属性的 patch/setattr 面。
方法/函数体由 AST 段落逐字搬移，仅调用点改为经门面解析。
"""

from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import os
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Protocol


class _RulesDirProvider(Protocol):
    """快照键只需门面 rules_dir() 能力（结构化类型收窄，替代宽泛 Any）。"""

    def rules_dir(self) -> Path: ...


def _facade() -> Any:
    """解析当前导入别名下的门面模块（ADR-103 解析器模式）。

    经门面取属性可保住 monkeypatch 面：测试 patch 的是门面模块属性
    （``_DISK_CACHE_DIR``/``rules_dir`` 等），本子模块在调用时读到门面
    当前值。门面缺失时回退本模块（直接导入子模块的场景）。
    """
    return sys.modules.get(f"{__package__}.rule_loader") or sys.modules[__name__]


# ──────────────────────────────────────────────────────────
# Rule cache
# ──────────────────────────────────────────────────────────

_RULE_CACHE: dict[str, dict[str, Any]] = {}
_FILE_HASH_CACHE: dict[str, str] = {}

# 按语言只读快照（Phase 2 cache-snapshot）：存放入口层已定稿的纯净深拷贝，
# 未命中内存缓存时先于独占锁查它，命中即深拷贝返回，不读盘、不整文件重写。
# 写路径仍只在 _rule_loader_entry.load_rules 的独占事务内经 _snapshot_store
# 回填（ADR-075 语义不变）。键含 language、framework_dir 规范字符串与
# rules_hash，与磁盘 cache_key 同构但三元独立，故无需解析磁盘键。
_RULE_SNAPSHOT_CACHE: dict[tuple[str, str, str], dict[str, Any]] = {}


def _snapshot_key(
    language: str,
    framework_dir: Path | None,
    rules_hash: str,
    facade: _RulesDirProvider | None = None,
) -> tuple[str, str, str]:
    """构造快照键 (language, framework_dir 规范字符串, rules_hash)。

    framework_dir 为 None 时经门面 rules_dir() 解析当前值（保住 patch 面）；
    规范化用 resolve() 折叠等价路径写法，解析失败回退原字符串。
    """
    if framework_dir is None:
        framework_dir = (facade or _facade()).rules_dir()
    raw = str(framework_dir)
    try:
        normalized = str(Path(framework_dir).resolve())
    except (OSError, RuntimeError):
        normalized = raw
    return (language, normalized, rules_hash)


def _snapshot_store(key: tuple[str, str, str], rules: dict[str, Any]) -> None:
    """以深拷贝存入纯净快照，调用方后续就地修改入参不污染快照。"""
    _RULE_SNAPSHOT_CACHE[key] = copy.deepcopy(rules)


def _snapshot_lookup(key: tuple[str, str, str]) -> dict[str, Any] | None:
    """命中返回深拷贝（调用方就地修改不回污染快照），未命中返回 None。"""
    snapshot = _RULE_SNAPSHOT_CACHE.get(key)
    if snapshot is None:
        return None
    return copy.deepcopy(snapshot)


# Disk cache path
# ADR-075: 支持用环境变量改写缓存位置。目的不是“方便配置”, 而是让
# **子进程**也能把缓存写到临时目录 —— 测试里大量用
# ``subprocess.run([sys.executable, hooks_runner.py, ...])`` 跑真实 CLI,
# in-process 的 monkeypatch 跨不过进程边界, 子进程会照样写真实缓存。
# 环境变量会被子进程继承, 是唯一能覆盖全链路的手段。
_CACHE_DIR_ENV = "ADG_RULES_CACHE_DIR"
_DEFAULT_DISK_CACHE_DIR = Path(__file__).parent.parent.parent / ".cache" / "rules_engine"
_DISK_CACHE_DIR = Path(os.environ.get(_CACHE_DIR_ENV) or _DEFAULT_DISK_CACHE_DIR)
_DISK_CACHE_FILE = _DISK_CACHE_DIR / "rules_cache.json"

# fcntl 仅 Unix 提供; Windows 上没有该模块 —— 此前无条件 import 会让
# Windows 的门禁作业在 import 阶段直接 ModuleNotFoundError。
# 用平台判断而非 try/except: mypy 对两种写法给出的结论不同
# (try/except 下 fcntl 退化为 Any, 随之而来的 type: ignore 会变成
# "未使用" 而报错), 平台判断则让类型在任何环境下都一致。
_HAS_FCNTL = sys.platform != "win32"
if _HAS_FCNTL:
    import fcntl
else:  # pragma: no cover - Windows 路径
    fcntl = None  # type: ignore[assignment]


@contextlib.contextmanager
def _disk_cache_lock(*, shared: bool) -> Iterator[None]:
    """对规则磁盘缓存做跨进程互斥 (ADR-075).

    为何需要: 缓存的读写是**读-改-写**序列, 天然会丢更新。
    实测 (6 个真实子进程并发): 去掉事务锁后每轮只剩 1 个 key, 丢 5/6;
    加锁后 5 轮均零丢失。pytest-xdist 下多个 worker 是独立进程, 都会走
    ``load_rules``, 故这不是理论风险。

    为何锁文件放在缓存目录**之外**: 缓存目录本身会被整体清理, 锁文件
    若放在里面, 清理后锁文件消失, 另一进程正持有的 fd 仍有效但新进程
    会新建另一个锁文件, 互斥失效。故放在系统临时目录。

    为何 ``shared=True`` 用 ``LOCK_SH``: 多个读者之间无冲突, 不该把
    缓存退化成全局串行; 而写者持 ``LOCK_EX``, 共享锁天然被它挡住。

    为何锁路径按缓存目录派生而非固定一个名字: 锁的作用域必须与它保护的
    数据一致。``ADG_RULES_CACHE_DIR`` 允许不同调用方指向不同缓存文件,
    此时它们本不该互相阻塞 —— 固定锁名会把不相关的缓存退化成全局串行
    (pytest 里每个测试都有自己的 tmp 缓存目录, 固定锁会让它们白白排队)。
    故用缓存目录路径的 sha1 前缀派生, 既保证“同一份缓存 → 同一把锁”
    (互斥成立), 又保证“不同缓存 → 不同锁”(互不干扰)。
    """
    # sha256 而非 sha1: 此前用 sha1 既被 bandit (B324) 拦截, 也被 ADG 自身的
    # "使用 SHA1" 规则拦截 —— usedforsecurity=False 只能消前者, 消不掉后者。
    # 此处仅把缓存目录路径派生成锁文件短名, 无安全用途, 换 sha256 无额外成本。
    digest = hashlib.sha256(str(_facade()._DISK_CACHE_DIR.resolve()).encode()).hexdigest()[:12]
    lock_path = Path(tempfile.gettempdir()) / f"adg-rules-disk-cache-{digest}.lock"
    lock_path.touch(exist_ok=True)
    with lock_path.open("r+") as handle:
        if not _facade()._HAS_FCNTL:  # Windows 无 fcntl → 退化为无锁（单进程语义）
            yield
            return
        fcntl.flock(handle.fileno(), fcntl.LOCK_SH if shared else fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _load_disk_cache() -> dict[str, Any]:
    """Load rules from disk cache.

    ADR-075: 读也必须持**共享**锁。仅锁写者时, 读者会在写者持
    ``LOCK_EX`` 期间读到 ``write_text`` 的中间态 (文件被截断但尚未
    写完), 于是 ``json.loads`` 抛 JSONDecodeError 而被下面的
    ``except`` 吞掉, 返回空 dict —— 缓存静默失效。
    """
    with _facade()._disk_cache_lock(shared=True):
        return _facade()._load_disk_cache_locked()


def _load_disk_cache_locked() -> dict[str, Any]:
    """**调用方必须已持锁**的读取实现 (ADR-075)."""
    if _facade()._DISK_CACHE_FILE.exists():
        try:
            result: dict[str, Any] = json.loads(_facade()._DISK_CACHE_FILE.read_text())
            return result
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def _save_disk_cache(cache: dict[str, Any]) -> None:
    """Save rules to disk cache.

    ADR-075: 必须持**独占**锁, 且必须是原子的。

    原实现是裸 ``write_text``: 它先把文件截断为 0 字节, 再逐字写入。
    任何并发读者都可能读到 0 字节或半截 JSON。
    """
    with _facade()._disk_cache_lock(shared=False):
        _facade()._save_disk_cache_locked(cache)


def _save_disk_cache_locked(cache: dict[str, Any]) -> None:
    """**调用方必须已持锁**的写入实现 (ADR-075)."""
    try:
        _facade()._DISK_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        # 先写临时文件再 ``os.replace`` —— rename 在同一文件系统内
        # 是原子的, 读者要么看到旧内容要么看到新内容, 不会看到半截。
        tmp = _facade()._DISK_CACHE_FILE.with_suffix(f".json.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(cache))
        os.replace(tmp, _facade()._DISK_CACHE_FILE)
    except OSError:
        pass
