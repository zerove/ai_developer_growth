"""许可证合规检查器。"""

from __future__ import annotations

from ._sc_models import Dependency, LicensePolicy


class LicenseChecker:
    """许可证合规检查器"""

    # 常见许可证分类
    PERMISSIVE_LICENSES = {
        "MIT",
        "BSD-2-Clause",
        "BSD-3-Clause",
        "Apache-2.0",
        "ISC",
        "Unlicense",
        "CC0-1.0",
        "Zlib",
        "HPND",
    }
    COPYLEFT_LICENSES = {
        "GPL-2.0",
        "GPL-3.0",
        "LGPL-2.1",
        "LGPL-3.0",
        "AGPL-3.0",
        "MPL-2.0",
        "EPL-2.0",
        "CDDL-1.0",
    }
    PROPRIETARY_LICENSES = {
        "Proprietary",
        "Commercial",
        "Non-OSI",
        "Custom",
    }

    def __init__(self, policy: dict[str, LicensePolicy] | None = None):
        """policy: 许可证 -> 策略映射，如 {"GPL-3.0": LicensePolicy.DENY}"""
        self.policy = policy or {}

    def check_license(self, license_str: str | None) -> LicensePolicy:
        """检查单个许可证.

        V2.20 P4-48 拆分: 抽 _classify_license 收口标准化后策略匹配 (4 档),
        主函数仅 None 守卫 + 标准化 + 委托.
        """
        if not license_str:
            return LicensePolicy.REVIEW

        license_str = license_str.strip()
        return self._classify_license(license_str)

    def _classify_license(self, license_str: str) -> LicensePolicy:
        """根据 license_str 返回 LicensePolicy (模块级 helper).

        支持 PEP 639 复合表达式: "A OR B" 表示可选其一 (任一被允许即合规),
        "A AND B" 表示两者同时适用 (任一被禁即不合规)。

        Args:
            license_str: 已标准化的 license 字符串

        Returns:
            LicensePolicy 等级
        """
        if " OR " in license_str:
            alternatives = [self._classify_license(part) for part in license_str.split(" OR ")]
            return self._combine_policies(alternatives, require_all=False)
        if " AND " in license_str:
            alternatives = [self._classify_license(part) for part in license_str.split(" AND ")]
            return self._combine_policies(alternatives, require_all=True)
        if license_str in self.policy:
            return self.policy[license_str]
        if license_str in self.PERMISSIVE_LICENSES:
            return LicensePolicy.ALLOW
        if license_str in self.COPYLEFT_LICENSES:
            return LicensePolicy.REVIEW  # 需要人工评估
        if license_str in self.PROPRIETARY_LICENSES:
            return LicensePolicy.DENY
        return LicensePolicy.REVIEW

    @staticmethod
    def _combine_policies(policies: list[LicensePolicy], require_all: bool) -> LicensePolicy:
        """合并复合许可证表达式的策略。

        Args:
            policies: 各分支的策略
            require_all: True 表示 "AND" (全部适用), False 表示 "OR" (可选其一)

        Returns:
            合并后的 LicensePolicy
        """
        if require_all:
            if LicensePolicy.DENY in policies:
                return LicensePolicy.DENY
            if all(policy == LicensePolicy.ALLOW for policy in policies):
                return LicensePolicy.ALLOW
            return LicensePolicy.REVIEW
        if LicensePolicy.ALLOW in policies:
            return LicensePolicy.ALLOW
        if LicensePolicy.REVIEW in policies:
            return LicensePolicy.REVIEW
        return LicensePolicy.DENY

    def evaluate_dependencies(self, dependencies: list[Dependency]) -> tuple[list[str], list[str]]:
        """按策略评估依赖许可证, 返回 (阻断项, 待复核项)。

        Args:
            dependencies: 依赖列表 (会就地写入 dep.license_policy)

        Returns:
            (denied, review): denied 是明确禁止的许可证 (阻断合规),
            review 是未知许可证 / copyleft 等需要人工复核的项 (不阻断)
        """
        denied: list[str] = []
        review: list[str] = []
        for dep in dependencies:
            policy = self.check_license(dep.license)
            dep.license_policy = policy
            if policy == LicensePolicy.DENY:
                denied.append(f"DENIED license: {dep.name}@{dep.version} ({dep.license})")
            elif policy == LicensePolicy.REVIEW:
                review.append(f"REVIEW needed: {dep.name}@{dep.version} ({dep.license})")
        return denied, review

    def check_dependencies(self, dependencies: list[Dependency]) -> list[str]:
        """检查依赖许可证合规 (只返回阻断项: 明确禁止的许可证)。

        Args:
            dependencies: 依赖列表

        Returns:
            阻断项列表 (空列表表示没有禁用许可证)
        """
        denied, _ = self.evaluate_dependencies(dependencies)
        return denied

    def collect_review_items(self, dependencies: list[Dependency]) -> list[str]:
        """收集待人工复核的许可证项 (未知许可证 / copyleft)。

        Args:
            dependencies: 依赖列表

        Returns:
            待复核项列表
        """
        _, review = self.evaluate_dependencies(dependencies)
        return review
