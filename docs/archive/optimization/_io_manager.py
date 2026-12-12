"""I/O 预读取缓存。"""

from __future__ import annotations

import threading
from pathlib import Path


class IOManager:
    def __init__(self, preload_size: int = 100):
        self.preload_size = preload_size
        self.file_cache = {}
        self.file_lock = threading.Lock()

    def preload_file(self, filepath: Path) -> str:
        """预读取文件内容到缓存"""
        with self.file_lock:
            if str(filepath) not in self.file_cache:
                try:
                    content = filepath.read_text(encoding="utf-8")
                    self.file_cache[str(filepath)] = content

                    # 如果缓存满了，清理最旧的项
                    if len(self.file_cache) > self.preload_size * 2:
                        oldest_keys = list(self.file_cache.keys())[: self.preload_size]
                        for key in oldest_keys:
                            del self.file_cache[key]
                except (OSError, UnicodeDecodeError) as e:  # noqa: BLE001 -- 归档 IO 脚本：预读取文件边界，失败打印警告
                    print(f"⚠️ 预读取文件失败 {filepath}: {e}")

            return self.file_cache.get(str(filepath), "")

    def get_file_with_cache(self, filepath: Path, use_cache: bool = True) -> str:
        """获取文件内容，可选缓存"""
        if use_cache:
            return self.preload_file(filepath)
        else:
            try:
                return filepath.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as e:  # noqa: BLE001 -- 归档 IO 脚本：直接读取文件边界，失败返空串
                print(f"⚠️ 读取文件失败 {filepath}: {e}")
                return ""

    def clear_cache(self):
        """清空文件缓存"""
        self.file_cache.clear()
        print("✅ 文件缓存已清空")
