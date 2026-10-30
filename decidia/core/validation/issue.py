"""Problèmes détectés par la validation et rapport qui les regroupe."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import Enum
from typing import Final

FIX_NORMALIZE_WEIGHTS: Final = "normalize_weights"


class Severity(Enum):
    """Gravité d'un problème : seul ``BLOCKING`` empêche le calcul."""

    BLOCKING = "blocking"
    WARNING = "warning"


class IssueScope(Enum):
    """Calculs concernés par un problème : les deux branches sont indépendantes."""

    MULTICRITERIA = "multicriteria"
    UNCERTAINTY = "uncertainty"


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """Un problème, son message et l'élément à mettre en évidence.

    ``fix`` nomme une correction que l'interface peut proposer ; rien n'est
    jamais corrigé sans l'accord de l'utilisateur.
    """

    code: str
    severity: Severity
    message: str
    alternative_id: str | None = None
    criterion_id: str | None = None
    method: str | None = None
    node_id: str | None = None
    line: int | None = None
    fix: str | None = None
    scope: IssueScope = IssueScope.MULTICRITERIA

    @property
    def is_blocking(self) -> bool:
        """Indique si ce problème empêche le calcul."""
        return self.severity is Severity.BLOCKING


@dataclass(frozen=True, slots=True)
class ValidationReport:
    """Résultat d'une validation."""

    issues: tuple[ValidationIssue, ...] = ()

    @property
    def blocking(self) -> tuple[ValidationIssue, ...]:
        """Problèmes qui empêchent le calcul."""
        return tuple(issue for issue in self.issues if issue.is_blocking)

    @property
    def warnings(self) -> tuple[ValidationIssue, ...]:
        """Problèmes qui n'empêchent pas le calcul."""
        return tuple(issue for issue in self.issues if not issue.is_blocking)

    @property
    def has_blocking(self) -> bool:
        """Indique si au moins un problème empêche le calcul."""
        return any(issue.is_blocking for issue in self.issues)

    def blocking_for(
        self,
        methods: Iterable[str] | None = None,
        scope: IssueScope = IssueScope.MULTICRITERIA,
    ) -> tuple[ValidationIssue, ...]:
        """Renvoie ce qui empêche de lancer ces méthodes (toutes si ``methods`` est absent)."""
        selected = None if methods is None else set(methods)
        return tuple(
            issue
            for issue in self.blocking
            if issue.scope is scope
            and (selected is None or issue.method is None or issue.method in selected)
        )

    def by_code(self, code: str) -> tuple[ValidationIssue, ...]:
        """Renvoie les problèmes d'un code donné."""
        return tuple(issue for issue in self.issues if issue.code == code)

    def for_cell(self, alternative_id: str, criterion_id: str) -> tuple[ValidationIssue, ...]:
        """Renvoie les problèmes à surligner sur une cellule de la matrice."""
        return tuple(
            issue
            for issue in self.issues
            if issue.alternative_id == alternative_id and issue.criterion_id == criterion_id
        )

    def __iter__(self) -> Iterator[ValidationIssue]:
        return iter(self.issues)

    def __len__(self) -> int:
        return len(self.issues)
