"""Écriture des exports : CSV, Excel, JSON et fichiers déjà rendus (PDF, PNG)."""

from __future__ import annotations

import csv
import json
import logging
import re
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Final

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet

from decidia.core.analysis import AGGREGATION_LABELS, Aggregation
from decidia.models import DecisionProject
from decidia.models.results import MethodResult, ResultTable, TableCell
from decidia.services.analysis_bundle import AnalysisBundle

logger = logging.getLogger(__name__)

_CSV_DELIMITER: Final = ";"
_INVALID_SHEET_CHARACTERS: Final = re.compile(r"[\[\]:*?/\\]")
_MAX_SHEET_NAME: Final = 31
_HEADER_FONT: Final = Font(bold=True)


def _french(value: TableCell) -> object:
    """Écrit un nombre avec la virgule décimale, pour un tableur français."""
    if isinstance(value, float):
        return f"{value:.6g}".replace(".", ",")
    return "" if value is None else value


def _safe_name(text: str) -> str:
    return re.sub(r"[^\w-]+", "_", text.strip()).strip("_").lower() or "export"


def _sheet_name(text: str, used: set[str]) -> str:
    base = _INVALID_SHEET_CHARACTERS.sub(" ", text)[:_MAX_SHEET_NAME] or "Feuille"
    name = base
    suffix = 2
    while name in used:
        name = f"{base[:_MAX_SHEET_NAME - 3]} {suffix}"
        suffix += 1
    used.add(name)
    return name


class ExportService:
    """Écrit les fichiers demandés ; le contenu des rapports vient de la visualisation."""

    def write_bytes(self, path: str | Path, data: bytes) -> Path:
        """Écrit un fichier déjà rendu (PDF, PNG)."""
        target = Path(path)
        target.write_bytes(data)
        logger.info("Export : %s", target)
        return target

    def export_json(self, path: str | Path, bundle: AnalysisBundle) -> Path:
        """Écrit le projet et ses résultats en JSON."""
        target = Path(path)
        target.write_text(
            json.dumps(bundle.to_dict(), ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        logger.info("Export : %s", target)
        return target

    def export_matrix(self, project: DecisionProject, path: str | Path) -> Path:
        """Écrit la matrice de décision, en CSV ou en Excel selon l'extension."""
        target = Path(path)
        header: list[TableCell] = [
            project.alternative_label,
            *(item.name for item in project.criteria),
        ]
        rows: list[list[TableCell]] = [
            [item.name, *(project.cell(item.id, column.id) for column in project.criteria)]
            for item in project.alternatives
        ]
        if target.suffix.lower() == ".xlsx":
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Matrice"
            self._append_block(sheet, [header, *rows])
            workbook.save(target)
        else:
            self._write_csv(target, [header, *rows])
        return target

    def export_csv(self, directory: str | Path, bundle: AnalysisBundle) -> list[Path]:
        """Écrit un CSV de classement, plus un CSV par méthode."""
        folder = Path(directory)
        folder.mkdir(parents=True, exist_ok=True)
        written = [folder / "classement.csv"]
        self._write_csv(written[0], self._ranking_rows(bundle))
        for result in bundle.results.values():
            path = folder / f"{_safe_name(result.label)}.csv"
            self._write_csv(path, self._method_rows(result))
            written.append(path)
        return written

    def export_excel(self, path: str | Path, bundle: AnalysisBundle) -> Path:
        """Écrit un classeur : une synthèse, puis une feuille par méthode."""
        target = Path(path)
        workbook = Workbook()
        summary = workbook.active
        used: set[str] = set()
        summary.title = _sheet_name("Synthèse", used)
        self._append_block(summary, self._ranking_rows(bundle))
        if bundle.recommendation is not None:
            summary.append([])
            summary.append(["Recommandation", bundle.recommendation.justification])
            summary.append(["Confiance", bundle.recommendation.confidence.value])
        if bundle.comparison is not None:
            self._write_spearman(workbook.create_sheet(_sheet_name("Spearman", used)), bundle)
        for result in bundle.results.values():
            sheet = workbook.create_sheet(_sheet_name(result.label, used))
            self._append_block(sheet, self._method_rows(result))
        if bundle.uncertainty is not None:
            self._write_uncertainty(workbook.create_sheet(_sheet_name("Incertitude", used)), bundle)
        workbook.save(target)
        logger.info("Export : %s", target)
        return target

    @staticmethod
    def _write_csv(path: Path, rows: Iterable[Sequence[TableCell]]) -> None:
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream, delimiter=_CSV_DELIMITER)
            writer.writerows([_french(cell) for cell in row] for row in rows)

    @staticmethod
    def _append_block(sheet: Worksheet, rows: Iterable[Sequence[TableCell]]) -> None:
        for index, row in enumerate(rows):
            sheet.append(list(row))
            if index == 0:
                for cell in sheet[sheet.max_row]:
                    cell.font = _HEADER_FONT

    @staticmethod
    def _ranking_rows(bundle: AnalysisBundle) -> list[list[TableCell]]:
        results = list(bundle.results.values())
        if not results:
            return [["Aucun résultat"]]
        header: list[TableCell] = [bundle.project.alternative_label]
        header += [f"Rang {item.label}" for item in results]
        comparison = bundle.comparison
        if comparison is not None:
            header += [f"Rang {AGGREGATION_LABELS[item]}" for item in Aggregation]
        rows: list[list[TableCell]] = [header]
        for index, name in enumerate(results[0].alternative_names):
            row: list[TableCell] = [name, *(item.ranks[index] for item in results)]
            if comparison is not None:
                row += [int(comparison.aggregations[item].ranks[index]) for item in Aggregation]
            rows.append(row)
        return rows

    @staticmethod
    def _method_rows(result: MethodResult) -> list[list[TableCell]]:
        rows: list[list[TableCell]] = [["Alternative", "Score", "Rang"]]
        rows += [
            [name, score, rank]
            for name, score, rank in zip(
                result.alternative_names, result.scores, result.ranks, strict=True
            )
        ]
        for table in result.tables:
            rows += ExportService._table_rows(table)
        return rows

    @staticmethod
    def _table_rows(table: ResultTable) -> list[list[TableCell]]:
        rows: list[list[TableCell]] = [[], [table.title], ["", *table.column_labels]]
        rows += [
            [label, *row] for label, row in zip(table.row_labels, table.rows, strict=True)
        ]
        return rows

    @staticmethod
    def _write_spearman(sheet: Worksheet, bundle: AnalysisBundle) -> None:
        comparison = bundle.comparison
        ExportService._append_block(
            sheet,
            [
                ["", *comparison.method_labels],
                *(
                    [label, *(float(value) for value in row)]
                    for label, row in zip(
                        comparison.method_labels, comparison.correlations, strict=True
                    )
                ),
            ],
        )

    @staticmethod
    def _write_uncertainty(sheet: Worksheet, bundle: AnalysisBundle) -> None:
        report = bundle.uncertainty
        items = list(report.criteria) + ([report.expected] if report.expected else [])
        ExportService._append_block(
            sheet,
            [
                ["Critère", *items[0].alternative_ids, "Choix"],
                *([item.label, *item.values, ", ".join(item.chosen)] for item in items),
            ],
        )
        if report.perfect_information is not None:
            sheet.append(["EVPI", report.perfect_information])
