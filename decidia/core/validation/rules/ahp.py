"""Règles sur les données AHP du jeu de poids actif : E12 et E13."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

from decidia.core.validation.formatting import format_fixed, format_number
from decidia.core.validation.issue import Severity, ValidationIssue
from decidia.core.validation.rules.base import ValidationRule
from decidia.models import DecisionProject, WeightSet

MAX_CONSISTENCY_RATIO: Final = 0.10
MIN_SAATY: Final = 1 / 9
MAX_SAATY: Final = 9.0
_SCALE_TOLERANCE: Final = 1e-9


def _least_consistent_pair(weight_set: WeightSet) -> tuple[str, str] | None:
    """Renvoie la paire dont le jugement s'écarte le plus du rapport des poids."""
    matrix = weight_set.ahp_matrix
    if matrix is None:
        return None
    weights = weight_set.weights
    worst: tuple[str, str] | None = None
    worst_gap = 1.0
    for row, column, value in matrix.judgements():
        if value <= 0 or weights[row] <= 0 or weights[column] <= 0:
            continue
        ratio = value * weights[column] / weights[row]
        gap = max(ratio, 1 / ratio)
        if gap > worst_gap:
            worst, worst_gap = (row, column), gap
    return worst


class ConsistencyRule(ValidationRule):
    """E12 : ratio de cohérence AHP supérieur à 0,10."""

    code = "E12"
    severity = Severity.WARNING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        weight_set = project.active_weight_set
        ratio = weight_set.consistency_ratio
        if ratio is None or ratio <= MAX_CONSISTENCY_RATIO:
            return
        message = f"CR = {format_fixed(ratio)} : jugements incohérents."
        pair = _least_consistent_pair(weight_set)
        if pair is None:
            yield self.issue(message)
            return
        first, second = project.criterion(pair[0]), project.criterion(pair[1])
        yield self.issue(f"{message} Revoyez la paire {first.name}/{second.name}.")


class SaatyScaleRule(ValidationRule):
    """E13 : comparaison AHP hors de l'échelle 1/9 à 9."""

    code = "E13"
    severity = Severity.BLOCKING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        matrix = project.active_weight_set.ahp_matrix
        if matrix is None:
            return
        for row, column, value in matrix.judgements():
            if MIN_SAATY - _SCALE_TOLERANCE <= value <= MAX_SAATY + _SCALE_TOLERANCE:
                continue
            first, second = project.criterion(row), project.criterion(column)
            yield self.issue(
                "La comparaison doit être comprise entre 1/9 et 9 : "
                f"{first.name}/{second.name} = {format_number(value)}.",
                criterion_id=row,
            )
