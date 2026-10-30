"""Règles sur les paramètres de méthode : E15 et E16.

Seules les clés connues sont contrôlées ; une autre clé est ignorée, car elle
peut appartenir à une méthode ajoutée plus tard.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator
from typing import Any, Final

from decidia.core.validation.formatting import format_number
from decidia.core.validation.issue import Severity, ValidationIssue
from decidia.core.validation.rules.base import ValidationRule
from decidia.models import DecisionProject, MethodConfig

_UNIT_THRESHOLDS: Final = {"c": "de concordance", "d": "de discordance"}
_PREFERENCE_THRESHOLDS: Final = {"q": "d'indifférence", "p": "de préférence"}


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
    """E16 : seuils c ou d hors de [0, 1], ou q > p."""

    code = "E16"
    severity = Severity.BLOCKING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        for config in project.method_configs:
            yield from self._check_unit_thresholds(config)
            yield from self._check_preference_thresholds(config)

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

    def _check_preference_thresholds(self, config: MethodConfig) -> Iterator[ValidationIssue]:
        values: dict[str, float] = {}
        for key, label in _PREFERENCE_THRESHOLDS.items():
            if key not in config.params:
                continue
            value = _number(config.params[key])
            if value is None or value < 0:
                yield self.issue(
                    f"Le seuil {label} {key} doit être un nombre positif ou nul : "
                    f"{_show(config.params[key])}.",
                    method=config.method,
                )
            else:
                values[key] = value
        if len(values) == 2 and values["q"] > values["p"]:
            yield self.issue(
                "Le seuil d'indifférence q doit être ≤ p.",
                method=config.method,
            )
