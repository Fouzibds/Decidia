"""Règles sur la matrice de décision : E03, E04, E05, E09 et E10.

Seules les alternatives actives comptent : les autres sortent des calculs.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Final

from decidia.core.validation.formatting import format_number
from decidia.core.validation.issue import Severity, ValidationIssue
from decidia.core.validation.rules.base import ValidationRule
from decidia.models import (
    Alternative,
    CellValue,
    CellValueError,
    Criterion,
    CriterionKind,
    DecisionProject,
    Direction,
    NormalizationTechnique,
)

_RECIPROCAL_TECHNIQUES: Final = {
    NormalizationTechnique.MAX: "min/x",
    NormalizationTechnique.SUM: "1/x",
}


def _cells(project: DecisionProject) -> Iterator[tuple[Alternative, Criterion, CellValue]]:
    for alternative in project.active_alternatives:
        for criterion in project.criteria:
            yield alternative, criterion, project.cell(alternative.id, criterion.id)


def _numeric(criterion: Criterion, raw: CellValue) -> float | None:
    try:
        return criterion.to_number(raw)
    except CellValueError:
        return None


def _show(raw: CellValue) -> str:
    return raw if isinstance(raw, str) else format_number(raw or 0.0)


class MissingValueRule(ValidationRule):
    """E03 : valeur manquante dans la matrice."""

    code = "E03"
    severity = Severity.BLOCKING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        for alternative, criterion, raw in _cells(project):
            if raw is None:
                yield self.issue(
                    f"Valeur manquante : {project.alternative_label} {alternative.name} "
                    f"× {criterion.name}.",
                    alternative_id=alternative.id,
                    criterion_id=criterion.id,
                )


class InvalidValueRule(ValidationRule):
    """E04 : valeur non numérique ou hors échelle qualitative."""

    code = "E04"
    severity = Severity.BLOCKING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        for alternative, criterion, raw in _cells(project):
            if raw is None or _numeric(criterion, raw) is not None:
                continue
            problem = (
                f"n'est pas dans l'échelle de {criterion.name}"
                if criterion.kind is CriterionKind.QUALITATIVE
                else "n'est pas un nombre"
            )
            yield self.issue(
                f'"{_show(raw)}" {problem} ({alternative.name} × {criterion.name}).',
                alternative_id=alternative.id,
                criterion_id=criterion.id,
            )


class OutOfBoundsRule(ValidationRule):
    """E05 : valeur hors des bornes min/max du critère."""

    code = "E05"
    severity = Severity.BLOCKING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        for alternative, criterion, raw in _cells(project):
            value = _numeric(criterion, raw)
            if value is None or criterion.in_bounds(value):
                continue
            unit = f" {criterion.unit}" if criterion.unit else ""
            yield self.issue(
                f"{criterion.name} = {format_number(value)}{unit} pour {alternative.name} ; "
                f"plage autorisée {self._range(criterion)}.",
                alternative_id=alternative.id,
                criterion_id=criterion.id,
            )

    @staticmethod
    def _range(criterion: Criterion) -> str:
        lower, upper = criterion.lower_bound, criterion.upper_bound
        if lower is None:
            return f"≤ {format_number(upper or 0.0)}"
        if upper is None:
            return f"≥ {format_number(lower)}"
        return f"{format_number(lower)}–{format_number(upper)}"


class ReciprocalNormalizationRule(ValidationRule):
    """E09 : valeur nulle ou négative sur un critère à minimiser normalisé en 1/x.

    Le cahier des charges cite la normalisation par le maximum (min/x). La
    normalisation par la somme divise aussi par x sur un critère à minimiser :
    elle est contrôlée de la même façon.
    """

    code = "E09"
    severity = Severity.BLOCKING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        for config in project.method_configs:
            formula = _RECIPROCAL_TECHNIQUES.get(config.normalization)
            if formula is None:
                continue
            for alternative, criterion, raw in _cells(project):
                value = _numeric(criterion, raw)
                if criterion.direction is Direction.MINIMIZE and value is not None and value <= 0:
                    yield self.issue(
                        f"Normalisation {formula} impossible : {alternative.name} × "
                        f"{criterion.name} = {format_number(value)}. Choisissez min-max.",
                        alternative_id=alternative.id,
                        criterion_id=criterion.id,
                        method=config.method,
                    )


class ConstantCriterionRule(ValidationRule):
    """E10 : critère dont toutes les valeurs sont égales."""

    code = "E10"
    severity = Severity.WARNING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        alternatives = project.active_alternatives
        if len(alternatives) < 2:
            return
        for criterion in project.criteria:
            values = [
                _numeric(criterion, project.cell(alternative.id, criterion.id))
                for alternative in alternatives
            ]
            if None not in values and len(set(values)) == 1:
                yield self.issue(
                    f"Le critère {criterion.id} ne distingue aucune alternative.",
                    criterion_id=criterion.id,
                )
