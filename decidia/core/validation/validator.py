"""Exécution des règles de validation sur un projet."""

from __future__ import annotations

import logging
from collections.abc import Iterable

from decidia.core.validation.issue import ValidationIssue, ValidationReport
from decidia.core.validation.rules import ValidationRule, default_rules
from decidia.models import DecisionProject

logger = logging.getLogger(__name__)


class Validator:
    """Applique une liste de règles ; ajouter une règle n'impose aucun autre changement."""

    def __init__(self, rules: Iterable[ValidationRule] | None = None) -> None:
        self._rules = tuple(rules) if rules is not None else default_rules()

    def validate(self, project: DecisionProject) -> ValidationReport:
        """Contrôle le projet sans jamais le modifier."""
        issues: list[ValidationIssue] = []
        for rule in self._rules:
            issues.extend(rule.check(project))
        report = ValidationReport(tuple(issues))
        logger.debug(
            "Validation : %d bloquant(s), %d avertissement(s)",
            len(report.blocking),
            len(report.warnings),
        )
        return report
