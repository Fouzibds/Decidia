"""Grille de comparaisons par paires : la moitié haute se saisit, la réciproque se déduit."""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHeaderView, QTableWidget, QTableWidgetItem

from decidia.models import PairwiseMatrix
from decidia.ui.context import AppContext
from decidia.ui.text import format_number, parse_french
from decidia.ui.widgets.common import HEADER_CENTER, FilledCellDelegate, configure_table

_MAX_DENOMINATOR = 9


def judgement_text(value: float) -> str:
    """Écrit une comparaison, sous forme de fraction si elle est inférieure à 1."""
    if value >= 1 or value <= 0:
        return format_number(round(value, 3))
    fraction = Fraction(value).limit_denominator(_MAX_DENOMINATOR)
    if abs(float(fraction) - value) < 1e-6:
        return f"{fraction.numerator}/{fraction.denominator}"
    return format_number(round(value, 3))


def parse_judgement(text: str) -> float | None:
    """Lit « 3 », « 1/3 » ou « 0,5 »."""
    cleaned = text.strip()
    if "/" in cleaned:
        top, _, bottom = cleaned.partition("/")
        numerator, denominator = parse_french(top), parse_french(bottom)
        if numerator is None or not denominator:
            return None
        return numerator / denominator
    return parse_french(cleaned)


class PairwiseEditor(QTableWidget):
    """Édite une ``PairwiseMatrix`` et signale chaque modification."""

    edited = Signal()

    def __init__(self, context: AppContext) -> None:
        super().__init__()
        self._context = context
        self._matrix = PairwiseMatrix([])
        configure_table(self, 44, editable=True)
        self.verticalHeader().setVisible(True)
        self.horizontalHeader().setDefaultAlignment(HEADER_CENTER)
        self.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectItems)
        self.setItemDelegate(FilledCellDelegate(self))
        self.itemChanged.connect(self._on_changed)

    @property
    def matrix(self) -> PairwiseMatrix:
        """Matrice en cours d'édition."""
        return self._matrix

    def load(self, matrix: PairwiseMatrix, labels: Sequence[str]) -> None:
        """Affiche une matrice."""
        self._matrix = matrix
        ids = matrix.criterion_ids
        self.blockSignals(True)
        self.setRowCount(len(ids))
        self.setColumnCount(len(ids))
        self.setVerticalHeaderLabels(list(labels))
        self.setHorizontalHeaderLabels(list(labels))
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._paint_cells()
        self.blockSignals(False)

    def _paint_cells(self) -> None:
        theme = self._context.theme
        ids = self._matrix.criterion_ids
        for row, row_id in enumerate(ids):
            for column, column_id in enumerate(ids):
                value = self._matrix.get(row_id, column_id) if self._usable(row, column) else None
                item = QTableWidgetItem("" if value is None else judgement_text(value))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if row >= column:
                    item.setFlags(Qt.ItemFlag.ItemIsEnabled)
                    token = "color.bg.sunken" if row == column else "color.bg.surface-alt"
                    item.setBackground(theme.color(token))
                    item.setForeground(theme.color("color.text.muted"))
                self.setItem(row, column, item)

    def _usable(self, row: int, column: int) -> bool:
        ids = self._matrix.criterion_ids
        if row <= column:
            return True
        return self._matrix.get(ids[column], ids[row]) > 0

    def _on_changed(self, item: QTableWidgetItem) -> None:
        row, column = item.row(), item.column()
        if row >= column:
            return
        ids = self._matrix.criterion_ids
        value = parse_judgement(item.text())
        if value is not None:
            self._matrix.set(ids[row], ids[column], value)
        self.blockSignals(True)
        self._paint_cells()
        self.blockSignals(False)
        self.edited.emit()
