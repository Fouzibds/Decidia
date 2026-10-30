"""État des étapes du processus : ce qui est fait, à corriger ou encore verrouillé."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Final

from decidia.core.validation import Severity, ValidationIssue
from decidia.services.project_service import ProjectService

_MATRIX_CODES: Final = {"E03", "E04", "E05"}
_ALTERNATIVE_CODES: Final = {"E06"}
_CRITERIA_CODES: Final = {"E01", "E02", "E08"}
_CRITERIA_WARNINGS: Final = {"E11", "E12"}
_MATRIX_WARNINGS: Final = {"E10"}
_STEP_COUNT: Final = 8


class StepState(Enum):
    """État d'une étape."""

    DONE = "Terminée"
    ERROR = "Erreurs à corriger"
    WARNING = "Avertissement non bloquant"
    TODO = "À faire"
    LOCKED = "Verrouillée : étapes précédentes invalides"


@dataclass(frozen=True, slots=True)
class StepStatus:
    """Une ligne de la barre latérale."""

    number: int
    state: StepState
    badge: int = 0

    @property
    def is_open(self) -> bool:
        """Indique si l'écran de l'étape est accessible."""
        return self.state is not StepState.LOCKED

    @property
    def is_valid(self) -> bool:
        """Indique si l'étape autorise la suite."""
        return self.state in (StepState.DONE, StepState.WARNING)


class ProcessTracker:
    """Déduit l'état des étapes 1 à 9 du projet ouvert."""

    def __init__(self, service: ProjectService) -> None:
        self._service = service

    def statuses(self) -> dict[int, StepStatus]:
        """Renvoie l'état de chaque étape."""
        if not self._service.is_open:
            return {number: StepStatus(number, StepState.LOCKED) for number in range(1, 10)}
        project = self._service.project
        issues = self._service.validation.issues
        first = StepStatus(1, StepState.DONE if project.name.strip() else StepState.TODO)
        second = self._alternatives_step(issues)
        third = self._criteria_step(issues)
        fourth = self._matrix_step(issues, second, third)
        ready = all(item.is_valid for item in (first, second, third, fourth))
        steps = [first, second, third, fourth, *self._calculation_steps(ready)]
        steps.append(StepStatus(9, StepState.DONE if self._service.uncertainty else StepState.TODO))
        return {item.number: item for item in steps}

    def validated_count(self, statuses: dict[int, StepStatus]) -> int:
        """Compte les étapes du processus principal déjà validées."""
        return sum(1 for number in range(1, _STEP_COUNT + 1) if statuses[number].is_valid)

    def _alternatives_step(self, issues: tuple[ValidationIssue, ...]) -> StepStatus:
        project = self._service.project
        if not project.alternatives:
            return StepStatus(2, StepState.TODO)
        count = sum(
            1
            for issue in issues
            if issue.code in _ALTERNATIVE_CODES and issue.alternative_id is not None
        )
        if len(project.active_alternatives) < 2:
            count += 1
        return StepStatus(2, StepState.ERROR, count) if count else StepStatus(2, StepState.DONE)

    def _criteria_step(self, issues: tuple[ValidationIssue, ...]) -> StepStatus:
        project = self._service.project
        if not project.criteria:
            return StepStatus(3, StepState.TODO)
        errors = sum(
            1
            for issue in issues
            if issue.code in _CRITERIA_CODES
            or (issue.code == "E06" and issue.criterion_id is not None)
            or (issue.code == "E13" and issue.method is None)
        )
        if len(project.criteria) < 2:
            errors += 1
        if errors:
            return StepStatus(3, StepState.ERROR, errors)
        warnings = sum(1 for issue in issues if issue.code in _CRITERIA_WARNINGS)
        if warnings:
            return StepStatus(3, StepState.WARNING, warnings)
        return StepStatus(3, StepState.DONE)

    @staticmethod
    def _matrix_step(
        issues: tuple[ValidationIssue, ...],
        alternatives: StepStatus,
        criteria: StepStatus,
    ) -> StepStatus:
        if alternatives.state is StepState.TODO or criteria.state is StepState.TODO:
            return StepStatus(4, StepState.LOCKED)
        errors = sum(
            1
            for issue in issues
            if issue.code in _MATRIX_CODES and issue.severity is Severity.BLOCKING
            and issue.criterion_id is not None
        )
        if errors:
            return StepStatus(4, StepState.ERROR, errors)
        warnings = sum(1 for issue in issues if issue.code in _MATRIX_WARNINGS)
        if warnings:
            return StepStatus(4, StepState.WARNING, warnings)
        return StepStatus(4, StepState.DONE)

    def _calculation_steps(self, ready: bool) -> list[StepStatus]:
        service = self._service
        if not ready:
            return [StepStatus(number, StepState.LOCKED) for number in range(5, 9)]
        if not service.results:
            return [
                StepStatus(5, StepState.TODO),
                *(StepStatus(number, StepState.LOCKED) for number in range(6, 9)),
            ]
        return [
            StepStatus(5, StepState.DONE),
            StepStatus(6, StepState.DONE),
            StepStatus(7, StepState.DONE if service.monte_carlo else StepState.TODO),
            StepStatus(8, StepState.DONE if service.recommendation else StepState.TODO),
        ]
