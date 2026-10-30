"""Classe de base des règles de validation."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable
from typing import Any, ClassVar

from decidia.core.validation.issue import IssueScope, Severity, ValidationIssue
from decidia.models import DecisionProject


class ValidationRule(ABC):
    """Contrôle associé à un code d'erreur du cahier des charges."""

    code: ClassVar[str]
    severity: ClassVar[Severity]
    scope: ClassVar[IssueScope] = IssueScope.MULTICRITERIA

    @abstractmethod
    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        """Renvoie les problèmes de ce type présents dans le projet."""

    def issue(self, message: str, **location: Any) -> ValidationIssue:
        """Crée un problème portant le code et la gravité de la règle."""
        return ValidationIssue(self.code, self.severity, message, scope=self.scope, **location)
