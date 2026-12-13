from __future__ import annotations

from tools.scripts._case_study_results import Severity, ValidationResult


class _ValidatorStateMixin:
    """共享状态与报告原语（CaseStudyValidator 组合基类，真源一处）。

    strict/legacy_mode/results 属性与 _add_* 三方法原定义在此；
    其余域混入仅 TYPE_CHECKING 声明引用，不重复定义。
    """

    strict: bool
    legacy_mode: bool
    results: list[ValidationResult]

    def __init__(self, strict: bool = False, legacy_mode: bool = False) -> None:
        self.strict = strict
        self.legacy_mode = legacy_mode
        self.results: list[ValidationResult] = []

    def _add_error(self, msg: str, file: str = "", line: int = 0) -> None:
        self.results.append(ValidationResult(Severity.ERROR, msg, file, line))

    def _add_warning(self, msg: str, file: str = "", line: int = 0) -> None:
        if self.strict:
            self._add_error(msg, file, line)
        else:
            self.results.append(ValidationResult(Severity.WARNING, msg, file, line))

    def _add_new_submission_warning(self, msg: str, file: str = "", line: int = 0) -> None:
        """报告"新提交要求"类问题。

        这类要求只针对新提交的案例。存量案例早于该要求出台，批量校验不应
        因为缺少新格式而失败，因此 legacy_mode 下不因 --strict 升级为 error。
        """
        if self.strict and not self.legacy_mode:
            self._add_error(msg, file, line)
        else:
            self.results.append(ValidationResult(Severity.WARNING, msg, file, line))
