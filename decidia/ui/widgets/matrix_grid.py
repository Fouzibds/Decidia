"""Grille alternatives × critères, avec cellules colorées selon la validation."""

from __future__ import annotations

from PySide6.QtCore import QModelIndex, QRect, Qt, Signal
from PySide6.QtGui import QGuiApplication, QKeyEvent, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QStyle,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
)

from decidia.core.validation import Severity, ValidationIssue
from decidia.models import CriterionKind, DecisionProject, Direction
from decidia.ui.context import AppContext
from decidia.ui.text import format_fixed, format_number
from decidia.ui.widgets.common import (
    HEADER_RIGHT,
    ColumnFitter,
    FilledCellDelegate,
    configure_table,
)

STATE_ROLE = Qt.ItemDataRole.UserRole + 1
_ERROR, _WARNING = "error", "warning"
_COLUMN_WIDTH = 90


class CellDelegate(FilledCellDelegate):
    """Dessine les statuts des cellules avec les mêmes jetons que le QSS."""

    def __init__(self, context: AppContext, parent: QTableWidget) -> None:
        super().__init__(parent)
        self._context = context

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        state = index.data(STATE_ROLE)
        if not state:
            super().paint(painter, option, index)
            return
        theme = self._context.theme
        painter.save()
        prefix = "color.status.error" if state == _ERROR else "color.status.warning"
        painter.fillRect(option.rect, theme.color(f"{prefix}.bg"))
        painter.setPen(theme.color(f"{prefix}.fg"))
        painter.drawRect(option.rect.adjusted(0, 0, -1, -1))
        icon = "circle-alert" if state == _ERROR else "triangle-alert"
        center = option.rect.center()
        painter.drawPixmap(
            option.rect.left() + 8, center.y() - 6, theme.pixmap(icon, theme.token(f"{prefix}.fg"), 13)
        )
        text_area = QRect(option.rect).adjusted(26, 0, -10, 0)
        painter.drawText(
            text_area,
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
            str(index.data(Qt.ItemDataRole.DisplayRole) or ""),
        )
        if option.state & QStyle.StateFlag.State_Selected:
            painter.setPen(theme.color("color.border.focus"))
            painter.drawRect(option.rect.adjusted(1, 1, -2, -2))
        painter.restore()


class MatrixGrid(QTableWidget):
    """Saisie de la matrice : édition directe et collage depuis un tableur."""

    cell_edited = Signal(str, str, str)
    cells_pasted = Signal(list)

    def __init__(self, context: AppContext) -> None:
        super().__init__()
        self._context = context
        self.setObjectName("MatrixGrid")
        self._alternatives: list[str] = []
        self._criteria: list[str] = []
        self._updating = False
        configure_table(self, 40, editable=True)
        self.verticalHeader().setVisible(True)
        self.verticalHeader().setMinimumWidth(168)
        self.horizontalHeader().setFixedHeight(76)
        self.horizontalHeader().setDefaultAlignment(HEADER_RIGHT)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ContiguousSelection)
        self.setItemDelegate(CellDelegate(context, self))
        ColumnFitter(self, _COLUMN_WIDTH)
        self.itemChanged.connect(self._on_changed)

    def load(self, project: DecisionProject, issues: tuple[ValidationIssue, ...]) -> None:
        """Affiche le projet et marque les cellules signalées."""
        self._updating = True
        alternatives = project.active_alternatives
        criteria = project.criteria
        self._alternatives = [item.id for item in alternatives]
        self._criteria = [item.id for item in criteria]
        self.setRowCount(len(alternatives) + 3)
        self.setColumnCount(len(criteria))
        weights = project.active_weight_set.weights
        headers = []
        for item in criteria:
            arrow = {Direction.MAXIMIZE: "↑", Direction.MINIMIZE: "↓", None: "?"}[item.direction]
            unit = f"\n{item.unit}" if item.unit else ""
            headers.append(
                f"{item.id} {arrow}  w {format_fixed(weights[item.id])}\n{item.name}{unit}"
            )
        self.setHorizontalHeaderLabels(headers)
        self.setVerticalHeaderLabels(
            [f"{item.id}  {item.name}" for item in alternatives] + ["Min", "Max", "Moyenne"]
        )
        states = {
            (issue.alternative_id, issue.criterion_id): (
                _ERROR if issue.severity is Severity.BLOCKING else _WARNING
            )
            for issue in issues
            if issue.alternative_id and issue.criterion_id
        }
        for row, alternative in enumerate(alternatives):
            for column, criterion in enumerate(criteria):
                raw = project.cell(alternative.id, criterion.id)
                item = QTableWidgetItem(self._display(criterion, raw))
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                item.setData(STATE_ROLE, states.get((alternative.id, criterion.id)))
                self.setItem(row, column, item)
        self._fill_statistics(project)
        self._updating = False

    @staticmethod
    def _display(criterion: object, raw: float | str | None) -> str:
        if raw is None:
            return ""
        if isinstance(raw, str):
            return raw
        if criterion.kind is CriterionKind.QUALITATIVE and criterion.scale is not None:
            return criterion.scale.label_of(raw) or format_number(raw)
        return format_number(raw)

    def _fill_statistics(self, project: DecisionProject) -> None:
        first = len(self._alternatives)
        theme = self._context.theme
        for column, criterion in enumerate(project.criteria):
            values = []
            for alternative in project.active_alternatives:
                try:
                    number = criterion.to_number(project.cell(alternative.id, criterion.id))
                except ValueError:
                    continue
                values.append(number)
            statistics = (
                (min(values), max(values), sum(values) / len(values)) if values else (None,) * 3
            )
            for offset, value in enumerate(statistics):
                text = "" if value is None else format_number(round(value, 3))
                item = QTableWidgetItem(text)
                item.setFlags(Qt.ItemFlag.ItemIsEnabled)
                item.setBackground(theme.color("color.bg.surface-alt"))
                item.setForeground(theme.color("color.text.muted"))
                item.setToolTip("Calculé sur les valeurs valides uniquement")
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.setItem(first + offset, column, item)

    def focus_cell(self, alternative_id: str | None, criterion_id: str | None) -> None:
        """Place le curseur sur une cellule signalée."""
        if alternative_id in self._alternatives and criterion_id in self._criteria:
            self.setCurrentCell(
                self._alternatives.index(alternative_id),
                self._criteria.index(criterion_id),
            )
            self.setFocus()

    def _on_changed(self, item: QTableWidgetItem) -> None:
        if self._updating or item.row() >= len(self._alternatives):
            return
        self.cell_edited.emit(
            self._alternatives[item.row()],
            self._criteria[item.column()],
            item.text(),
        )

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - nom imposé par Qt
        if event.matches(event.StandardKey.Paste):
            self.paste()
        else:
            super().keyPressEvent(event)

    def paste(self) -> None:
        """Colle une plage copiée depuis un tableur, à partir de la cellule courante."""
        text = QGuiApplication.clipboard().text()
        if not text.strip():
            return
        start_row = max(self.currentRow(), 0)
        start_column = max(self.currentColumn(), 0)
        cells: list[tuple[str, str, str]] = []
        for row_offset, line in enumerate(text.rstrip("\r\n").splitlines()):
            for column_offset, value in enumerate(line.split("\t")):
                row, column = start_row + row_offset, start_column + column_offset
                if row < len(self._alternatives) and column < len(self._criteria):
                    cells.append((self._alternatives[row], self._criteria[column], value))
        self.cells_pasted.emit(cells)
