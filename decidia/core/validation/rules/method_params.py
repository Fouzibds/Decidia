"""Règles sur les paramètres de méthode : E15 et E16.

Seules les clés connues sont contrôlées ; une autre clé est ignorée, car elle
peut appartenir à une méthode ajoutée plus tard.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator, Mapping
from typing import Any, Final

from decidia.core.validation.formatting import format_number
from decidia.core.validation.issue import IssueScope, Severity, ValidationIssue
from decidia.core.validation.rules.base import ValidationRule
from decidia.models import Criterion, DecisionProject, MethodConfig, PreferenceKind

_UNIT_THRESHOLDS: Final = {"c": "de concordance", "d": "de discordance"}
_REQUIRED_THRESHOLDS: Final[dict[PreferenceKind, tuple[str, ...]]] = {
    PreferenceKind.USUAL: (),
    PreferenceKind.U_SHAPE: ("q",),
    PreferenceKind.V_SHAPE: ("p",),
    PreferenceKind.LEVEL: ("q", "p"),
    PreferenceKind.LINEAR: ("q", "p"),
    PreferenceKind.GAUSSIAN: ("s",),
}
_THRESHOLD_LABELS: Final = {
    "q": "d'indifférence q",
    "p": "de préférence p",
    "s": "gaussien s",
}


def _number(value: Any) -> float | None:
    """Renvoie un nombre fini, ``None`` pour tout le reste."""
    if isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value):
        return float(value)
    return None


def _show(value: Any) -> str:
    number = _number(value)
    return format_number(number) if number is not None else f'"{value}"'


class HurwiczAlphaRule(ValidationRule):
    """E15 : α de Hurwicz hors de [0, 1]."""

    code = "E15"
    severity = Severity.BLOCKING
    scope = IssueScope.UNCERTAINTY

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        for config in project.method_configs:
            if "alpha" not in config.params:
                continue
            alpha = _number(config.params["alpha"])
            if alpha is None or not 0 <= alpha <= 1:
                yield self.issue(
                    f"α doit être compris entre 0 et 1 : {_show(config.params['alpha'])}.",
                    method=config.method,
                )


class ThresholdRule(ValidationRule):
    """E16 : seuils c ou d hors de [0, 1], ou réglages PROMETHEE incohérents."""

    code = "E16"
    severity = Severity.BLOCKING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        for config in project.method_configs:
            yield from self._check_unit_thresholds(config)
            yield from self._check_criteria_settings(project, config)

    def _check_unit_thresholds(self, config: MethodConfig) -> Iterator[ValidationIssue]:
        for key, label in _UNIT_THRESHOLDS.items():
            if key not in config.params:
                continue
            value = _number(config.params[key])
            if value is None or not 0 <= value <= 1:
                yield self.issue(
                    f"Le seuil {label} {key} doit être compris entre 0 et 1 : "
                    f"{_show(config.params[key])}.",
                    method=config.method,
                )

    def _check_criteria_settings(
        self,
        project: DecisionProject,
        config: MethodConfig,
    ) -> Iterator[ValidationIssue]:
        settings = config.params.get("criteria")
        if settings is None:
            return
        if not isinstance(settings, Mapping):
            yield self.issue(
                "Les réglages par critère doivent associer chaque critère à ses seuils.",
                method=config.method,
            )
            return
        criteria = {criterion.id: criterion for criterion in project.criteria}
        for criterion_id, entry in settings.items():
            if criterion_id not in criteria:
                yield self.issue(
                    f"Les réglages citent un critère inconnu : {criterion_id}.",
                    method=config.method,
                )
            elif not isinstance(entry, Mapping):
                yield self.issue(
                    f"Les réglages du critère {criterion_id} sont invalides.",
                    criterion_id=criterion_id,
                    method=config.method,
                )
            else:
                yield from self._check_entry(criteria[criterion_id], entry, config)

    def _check_entry(
        self,
        criterion: Criterion,
        entry: Mapping[str, Any],
        config: MethodConfig,
    ) -> Iterator[ValidationIssue]:
        location = {"criterion_id": criterion.id, "method": config.method}
        name = entry.get("function", PreferenceKind.USUAL.value)
        try:
            kind = PreferenceKind(name)
        except ValueError:
            yield self.issue(
                f'Fonction de préférence inconnue pour {criterion.name} : "{name}".', **location
            )
            return
        values: dict[str, float] = {}
        for key, label in _THRESHOLD_LABELS.items():
            required = key in _REQUIRED_THRESHOLDS[kind]
            if key not in entry or entry[key] is None:
                if required:
                    yield self.issue(f"{criterion.name} : le seuil {label} est requis.", **location)
                continue
            value = _number(entry[key])
            minimum_ok = value is not None and (value > 0 if key == "s" else value >= 0)
            if not minimum_ok:
                bound = "strictement positif" if key == "s" else "positif ou nul"
                yield self.issue(
                    f"{criterion.name} : le seuil {label} doit être {bound} : "
                    f"{_show(entry[key])}.",
                    **location,
                )
            else:
                values[key] = value
        if "q" in values and "p" in values and values["q"] > values["p"]:
            yield self.issue(
                f"{criterion.name} : le seuil d'indifférence q doit être ≤ p.", **location
            )
