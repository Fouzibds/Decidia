"""Import de tableaux CSV et Excel."""

from __future__ import annotations

import csv
import io
import logging
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from decidia.core.validation import check_tabular_rows, file_format_issue
from decidia.models import DecisionProject
from decidia.services.errors import ProjectFormatError

logger = logging.getLogger(__name__)

_DELIMITERS: Final = (";", "\t", ",")
_EXCEL_SUFFIXES: Final = (".xlsx", ".xlsm")

Row = list[object]


@dataclass(frozen=True, slots=True)
class ImportReport:
    """Bilan d'un import, à afficher à l'utilisateur."""

    rows: int
    columns: int
    created_alternatives: tuple[str, ...]
    created_criteria: tuple[str, ...]


def _key(name: object) -> str:
    return str(name).strip().casefold()


class ImportService:
    """Lit un tableau et l'applique à un projet ; rien n'est modifié si le fichier est invalide."""

    def read_table(self, path: str | Path) -> tuple[list[Row], str]:
        """Renvoie les lignes d'un fichier et le mot qui le désigne dans les messages."""
        source = Path(path)
        if source.suffix.lower() in _EXCEL_SUFFIXES:
            return self._read_excel(source), "classeur"
        return self._read_csv(source), "CSV"

    def read_matrix(self, path: str | Path) -> tuple[list[str], list[str], list[Row]]:
        """Lit un tableau alternatives × critères : renvoie noms de lignes, de colonnes et valeurs."""
        rows, source = self.read_table(path)
        issues = check_tabular_rows(rows, source=source)
        if issues:
            raise ProjectFormatError(*issues)
        table = [row for row in rows if any(str(cell or "").strip() for cell in row)]
        header = table[0]
        if len(header) < 2:
            raise ProjectFormatError(
                file_format_issue(f"Ligne 1 du {source} : au moins 2 colonnes attendues.", line=1)
            )
        criteria = [str(cell or "").strip() for cell in header[1:]]
        if not all(criteria):
            raise ProjectFormatError(
                file_format_issue(f"Ligne 1 du {source} : une colonne n'a pas de nom.", line=1)
            )
        names = [str(row[0] or "").strip() for row in table[1:]]
        if not all(names):
            raise ProjectFormatError(
                file_format_issue(f"Une ligne du {source} n'a pas de nom d'alternative.")
            )
        for label, values in (("colonne", criteria), ("ligne", names)):
            if len({_key(item) for item in values}) != len(values):
                raise ProjectFormatError(
                    file_format_issue(f"Le {source} contient une {label} en double.")
                )
        return names, criteria, [row[1:] for row in table[1:]]

    def apply_matrix(
        self,
        project: DecisionProject,
        names: list[str],
        criteria: list[str],
        values: list[Row],
    ) -> ImportReport:
        """Reporte un tableau dans le projet, en créant les éléments absents."""
        existing_rows = {_key(item.name): item.id for item in project.alternatives}
        existing_columns = {_key(item.name): item.id for item in project.criteria}
        created_rows: list[str] = []
        created_columns: list[str] = []
        for name in criteria:
            if _key(name) not in existing_columns:
                existing_columns[_key(name)] = project.add_criterion(name).id
                created_columns.append(name)
        for name, row in zip(names, values, strict=True):
            if _key(name) not in existing_rows:
                existing_rows[_key(name)] = project.add_alternative(name).id
                created_rows.append(name)
            for column, cell in zip(criteria, row, strict=True):
                project.set_cell(existing_rows[_key(name)], existing_columns[_key(column)], cell)
        logger.info("Import : %d lignes, %d colonnes", len(names), len(criteria))
        return ImportReport(len(names), len(criteria), tuple(created_rows), tuple(created_columns))

    def read_alternatives(self, path: str | Path) -> list[tuple[str, str]]:
        """Lit une liste d'alternatives : nom, puis description facultative."""
        rows, source = self.read_table(path)
        issues = check_tabular_rows(rows, source=source)
        if issues:
            raise ProjectFormatError(*issues)
        table = [row for row in rows if any(str(cell or "").strip() for cell in row)]
        result = []
        for row in table[1:]:
            name = str(row[0] or "").strip()
            description = str(row[1] or "").strip() if len(row) > 1 else ""
            if not name:
                raise ProjectFormatError(
                    file_format_issue(f"Une ligne du {source} n'a pas de nom d'alternative.")
                )
            result.append((name, description))
        return result

    @staticmethod
    def _decode(data: bytes) -> str:
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError:
            return data.decode("cp1252", errors="replace")

    def _read_csv(self, source: Path) -> list[Row]:
        try:
            text = self._decode(source.read_bytes())
        except OSError as error:
            raise ProjectFormatError(
                file_format_issue(f"Impossible de lire {source.name} : {error.strerror}.")
            ) from error
        first_line = text.split("\n", maxsplit=1)[0]
        delimiter = max(_DELIMITERS, key=first_line.count)
        try:
            return [list(row) for row in csv.reader(io.StringIO(text), delimiter=delimiter)]
        except csv.Error as error:
            raise ProjectFormatError(
                file_format_issue(f"{source.name} n'est pas un CSV valide : {error}.")
            ) from error

    @staticmethod
    def _read_excel(source: Path) -> list[Row]:
        try:
            workbook = load_workbook(source, read_only=True, data_only=True)
        except (OSError, InvalidFileException, zipfile.BadZipFile, KeyError, ValueError) as error:
            raise ProjectFormatError(
                file_format_issue(f"{source.name} n'est pas un classeur Excel lisible.")
            ) from error
        try:
            return [list(row) for row in workbook.worksheets[0].iter_rows(values_only=True)]
        finally:
            workbook.close()
