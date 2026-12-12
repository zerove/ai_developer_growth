"""签名验证器。"""

from __future__ import annotations

import json
import subprocess
import urllib.request
from pathlib import Path
from typing import Any


class SignatureVerifier:
    """签名验证器"""

    def __init__(self) -> None:
        pass

    def verify_pypi_package(self, name: str, version: str) -> dict[str, Any]:
        """验证 PyPI 包存在性 (PyPI JSON API).

        Args:
            name: 包名
            version: 版本号

        Returns:
            {"verified": bool, "message": str, ...包元数据}
        """
        url = f"https://pypi.org/pypi/{name}/{version}/json"
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as resp:  # nosec B310 - host 字面量 https://pypi.org
                data: dict[str, Any] = json.loads(resp.read().decode())
        except Exception as e:  # noqa: BLE001 -- PyPI 网络查询边界，失败转 verified=False
            return {"verified": False, "message": str(e)}

        info = data.get("info", {})
        urls = data.get("urls", [])
        has_digests = any(u.get("digests") for u in urls)
        return {
            "verified": bool(info.get("name")) and bool(urls) and has_digests,
            "message": f"PyPI 包 {name}=={version} 存在",
            "name": info.get("name"),
            "version": info.get("version"),
            "release_files": len(urls),
            "has_digests": has_digests,
        }

    def verify_cosign_signature(self, image: str, public_key: str | None = None) -> dict[str, Any]:
        """验证容器镜像签名"""
        try:
            cmd = ["cosign", "verify", image]
            if public_key:
                cmd.extend(["--key", public_key])
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            return {
                "verified": result.returncode == 0,
                "output": result.stdout,
                "error": result.stderr,
            }
        except FileNotFoundError:
            return {"verified": False, "message": "cosign not installed"}
        except (subprocess.SubprocessError, OSError) as e:  # noqa: BLE001 -- cosign 子进程边界，失败转 verified=False
            return {"verified": False, "message": str(e)}

    def verify_slsa_provenance(self, package_path: Path) -> dict[str, Any]:
        """验证 SLSA provenance (查找同目录 attestation/intoto 文件).

        Args:
            package_path: 待验证包/文件路径

        Returns:
            {"verified": bool, "message": str, ...}
        """
        if package_path.is_dir():
            candidates = (
                sorted(package_path.glob("*.attestation"))
                + sorted(package_path.glob("*.intoto.jsonl"))
                + sorted(package_path.glob("*.provenance"))
            )
        else:
            candidates = (
                sorted(package_path.parent.glob(f"{package_path.name}*.attestation"))
                + sorted(package_path.parent.glob(f"{package_path.name}*.intoto.jsonl"))
                + sorted(package_path.parent.glob(f"{package_path.name}*.provenance"))
            )
        if not candidates:
            return {"verified": False, "message": "未找到 SLSA provenance 文件"}

        for f in candidates:
            try:
                data: dict[str, Any] = json.loads(f.read_text())
                predicate_type = data.get("predicateType", "")
                if "slsa.dev/provenance" in predicate_type:
                    subject = (data.get("subject") or [{}])[0]
                    return {
                        "verified": True,
                        "message": f"检测到 SLSA provenance: {f.name}",
                        "file": str(f),
                        "predicate_type": predicate_type,
                        "subject_name": subject.get("name"),
                        "subject_digest": subject.get("digest"),
                    }
            except (json.JSONDecodeError, OSError):
                continue
        return {"verified": False, "message": "未找到有效 SLSA provenance"}
