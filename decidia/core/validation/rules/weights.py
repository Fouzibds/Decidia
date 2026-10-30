"""Règles sur le jeu de poids actif : E01, E02 et E11."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

from decidia.core.validation.formatting import format_fixed, format_total
from decidia.core.validation.issue import (
    FIX_NORMALIZE_WEIGHTS,
    Severity,
    ValidationIssue,
)
from decidia.core.validation.rules.base import ValidationRule
from decidia.models import DecisionProject

TOTAL_TOLERANCE: Final = 1e-6


class NegativeWeightRule(ValidationRule):
    """E01 : poids négatif."""

    code = "E01"
    severity = Severity.BLOCKING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        weights = project.active_weight_set.weights
        for criterion in project.criteria:
            weight = weights[criterion.id]
            if weight < 0:
                yield self.issue(
                    f"Le poids du critère {criterion.id} ({criterion.name}) "
                    f"est négatif : {format_fixed(weight)}.",
                    criterion_id=criterion.id,
                )


class WeightTotalRule(ValidationRule):
    """E02 : somme des poids différente de 1 à 10⁻⁶ près."""

    code = "E02"
    severity = Severity.BLOCKING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        if not project.criteria:
            return
        weight_set = project.active_weight_set
        total = weight_set.total
        if abs(total - 1) <= TOTAL_TOLERANCE:
            return
        can_fix = total > 0 and all(weight >= 0 for weight in weight_set.weights.values())
        question = " Normaliser automatiquement ?" if can_fix else ""
        yield self.issue(
            f"La somme des poids vaut {format_total(total)} au lieu de 1.{question}",
            fix=FIX_NORMALIZE_WEIGHTS if can_fix else None,
        )


class ZeroWeightRule(ValidationRule):
    """E11 : poids nul."""

    code = "E11"
    severity = Severity.WARNING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        weights = project.active_weight_set.weights
        for criterion in project.criteria:
            if weights[criterion.id] == 0:
                yield self.issue(
                    f"Le critère {criterion.id} a un poids nul et n'influence pas le résultat.",
                    criterion_id=criterion.id,
                )
