"""Exceptions des services."""

from __future__ import annotations

from collections.abc import Sequence

from decidia.core.validation import ValidationIssue


class ProjectFormatError(Exception):
    """Fichier illisible ou de mauvais format ; porte les problèmes E18."""

    def __init__(self, *issues: ValidationIssue) -> None:
        super().__init__(issues[0].message)
        self.issues = issues
        self.issue = issues[0]


class ValidationBlocked(Exception):
    """Un calcul est refusé : des erreurs bloquantes subsistent."""

    def __init__(self, issues: Sequence[ValidationIssue]) -> None:
        super().__init__(issues[0].message if issues else "Données invalides.")
        self.issues = tuple(issues)


class NoProjectResults(Exception):
    """L'analyse demandée a besoin de résultats qui n'existent pas encore."""
