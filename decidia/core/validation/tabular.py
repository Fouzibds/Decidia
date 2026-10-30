"""Contrôles E18 des fichiers : erreurs de format et lignes de tableaux importés."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Final

from decidia.core.validation.issue import Severity, ValidationIssue

FILE_FORMAT_CODE: Final = "E18"


def file_format_issue(message: str, line: int | None = None) -> ValidationIssue:
    """Crée le problème E18 d'un fichier illisible ou de mauvais format."""
    return ValidationIssue(FILE_FORMAT_CODE, Severity.BLOCKING, message, line=line)


def _is_blank(row: Sequence[object]) -> bool:
    return all(cell is None or str(cell).strip() == "" for cell in row)


def check_tabular_rows(
    rows: Iterable[Sequence[object]],
    expected_columns: int | None = None,
    source: str = "fichier",
) -> list[ValidationIssue]:
    """Vérifie que chaque ligne d'un tableau a le bon nombre de colonnes.

    Les lignes sont numérotées à partir de 1 en comptant l'en-tête, comme dans
    un tableur. Sans ``expected_columns``, l'en-tête donne le nombre attendu.
    Une ligne entièrement vide est ignorée mais garde son numéro.
    """
    issues: list[ValidationIssue] = []
    expected = expected_columns
    found_row = False
    for number, row in enumerate(rows, start=1):
        if _is_blank(row):
            continue
        found_row = True
        if expected is None:
            expected = len(row)
        elif len(row) != expected:
            issues.append(
                file_format_issue(
                    f"Ligne {number} du {source} : {expected} colonnes attendues, "
                    f"{len(row)} trouvées.",
                    line=number,
                )
            )
    if not found_row:
        issues.append(file_format_issue(f"Le {source} ne contient aucune ligne."))
    return issues
