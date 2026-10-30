"""Règles sur les données AHP du jeu de poids actif : E12 et E13."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Final

from decidia.core.validation.formatting import format_fixed, format_number
from decidia.core.validation.issue import Severity, ValidationIssue
from decidia.core.validation.rules.base import ValidationRule
from decidia.core.weighting import pair_deviations
from decidia.models import DecisionProject, ModelError, PairwiseMatrix

MAX_CONSISTENCY_RATIO: Final = 0.10
MIN_SAATY: Final = 1 / 9
MAX_SAATY: Final = 9.0
_SCALE_TOLERANCE: Final = 1e-9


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
        matrix = weight_set.ahp_matrix
        deviations = pair_deviations(matrix, weight_set.weights) if matrix is not None else []
        worst = next((item for item in deviations if item[2] > 1), None)
        if worst is None:
            yield self.issue(message)
            return
        first, second = project.criterion(worst[0]), project.criterion(worst[1])
        yield self.issue(f"{message} Revoyez la paire {first.name}/{second.name}.")


class SaatyScaleRule(ValidationRule):
    """E13 : comparaison AHP hors de l'échelle 1/9 à 9."""

    code = "E13"
    severity = Severity.BLOCKING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        matrix = project.active_weight_set.ahp_matrix
        if matrix is not None:
            for row, column, value in self._out_of_scale(matrix):
                first, second = project.criterion(row), project.criterion(column)
                yield self.issue(
                    "La comparaison doit être comprise entre 1/9 et 9 : "
                    f"{first.name}/{second.name} = {format_number(value)}.",
                    criterion_id=row,
                )
        for config in project.method_configs:
            stored = config.params.get("alternative_matrices")
            if not isinstance(stored, Mapping):
                continue
            names = {item.id: item.name for item in project.alternatives}
            for criterion_id, data in stored.items():
                try:
                    comparisons = PairwiseMatrix.from_dict(data)
                except (ModelError, KeyError, TypeError):
                    yield self.issue(
                        f"Les comparaisons d'alternatives du critère {criterion_id} "
                        "sont illisibles.",
                        criterion_id=criterion_id,
                        method=config.method,
                    )
                    continue
                for row, column, value in self._out_of_scale(comparisons):
                    yield self.issue(
                        "La comparaison doit être comprise entre 1/9 et 9 : "
                        f"{names.get(row, row)}/{names.get(column, column)} "
                        f"= {format_number(value)}.",
                        criterion_id=criterion_id,
                        method=config.method,
                    )

    @staticmethod
    def _out_of_scale(matrix: PairwiseMatrix) -> list[tuple[str, str, float]]:
        return [
            (row, column, value)
            for row, column, value in matrix.judgements()
            if not MIN_SAATY - _SCALE_TOLERANCE <= value <= MAX_SAATY + _SCALE_TOLERANCE
        ]
