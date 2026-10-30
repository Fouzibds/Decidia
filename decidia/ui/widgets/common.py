"""Composants réutilisés par tous les écrans, repris du design system."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence

import matplotlib
from PySide6.QtCore import QEvent, QModelIndex, QObject, Qt, Signal
from PySide6.QtGui import QColor, QMouseEvent, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from decidia.models.results import ResultTable
from decidia.ui.context import AppContext
from decidia.ui.text import format_number
from decidia.ui.theme.manager import ThemeManager

matplotlib.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
matplotlib.rcParams["svg.fonttype"] = "none"

_CELL_PADDING = 15
RESULT_COLUMN_WIDTH = 96
# Les en-têtes longs passent sur deux lignes ; Qt range ce drapeau de texte avec l'alignement.
_HEADER_FLAGS = Qt.AlignmentFlag.AlignVCenter.value | Qt.TextFlag.TextWordWrap.value
HEADER_LEFT = Qt.AlignmentFlag(Qt.AlignmentFlag.AlignLeft.value | _HEADER_FLAGS)
HEADER_RIGHT = Qt.AlignmentFlag(Qt.AlignmentFlag.AlignRight.value | _HEADER_FLAGS)
HEADER_CENTER = Qt.AlignmentFlag(Qt.AlignmentFlag.AlignHCenter.value | _HEADER_FLAGS)
_SPIN_TEXT_MARGIN = 8
_ICON_TOKENS = {
    "primary": "color.text.on-accent",
    "danger": "color.text.on-danger",
    "ghost": "color.text.secondary",
    "secondary": "color.text.primary",
}
_STATE_TOKENS = {
    "error": "color.status.error.fg",
    "warning": "color.status.warning.fg",
    "success": "color.status.success.fg",
    "muted": "color.text.muted",
    "info": "color.text.muted",
    "progress": "color.accent.decision",
}
STATE_ICONS = {
    "error": "circle-alert",
    "warning": "triangle-alert",
    "success": "circle-check",
    "muted": "info",
    "info": "info",
    "progress": "loader-circle",
}


def clear_layout(layout: QLayout) -> None:
    """Retire et détruit tous les éléments d'une disposition."""
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


def repolish(widget: QWidget) -> None:
    """Réapplique le style après un changement de propriété dynamique."""
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


def set_style_property(widget: QWidget, name: str, value: object) -> None:
    """Change une propriété utilisée par la feuille de style."""
    widget.setProperty(name, value)
    repolish(widget)


def label(text: str = "", kind: str | None = None, wrap: bool = False) -> QLabel:
    """Crée un libellé typographié (``h1``, ``h2``, ``small``…)."""
    widget = QLabel(text)
    if kind:
        widget.setProperty("type", kind)
    widget.setWordWrap(wrap)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    return widget


def pad_spin(widget: QAbstractSpinBox) -> QAbstractSpinBox:
    """Décolle le texte du bord : Qt ignore le ``padding`` QSS d'un champ numérique."""
    widget.lineEdit().setTextMargins(_SPIN_TEXT_MARGIN, 0, 0, 0)
    return widget


def elided_label(text: str, width: int, kind: str | None = None) -> QLabel:
    """Crée un libellé de largeur fixe, abrégé si besoin : le texte entier reste en infobulle."""
    widget = label(text, kind)
    widget.ensurePolished()
    widget.setText(
        widget.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, width)
    )
    widget.setToolTip(text)
    widget.setFixedWidth(width)
    return widget


def button(
    context: AppContext,
    text: str,
    variant: str = "secondary",
    icon: str | None = None,
    size: str | None = None,
    on_click: Callable[[], None] | None = None,
    tooltip: str = "",
) -> QPushButton:
    """Crée un bouton du design system."""
    widget = QPushButton(text)
    widget.setProperty("variant", variant)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    if size:
        widget.setProperty("size", size)
    if icon:
        context.theme.set_icon(widget, icon, _ICON_TOKENS.get(variant, "color.text.primary"))
    if tooltip:
        widget.setToolTip(tooltip)
    if on_click is not None:
        widget.clicked.connect(lambda: on_click())
    return widget


def icon_label(theme: ThemeManager, name: str, token: str, size: int = 16) -> QLabel:
    """Crée une icône seule."""
    widget = QLabel()
    widget.setFixedSize(size, size)
    theme.set_icon(widget, name, token, size)
    return widget


def hbox(*items: QWidget | QLayout | int | None, spacing: int = 8, margins: int = 0) -> QHBoxLayout:
    """Crée une rangée : un entier ajoute un ressort de ce facteur."""
    layout = QHBoxLayout()
    _fill(layout, items, spacing, margins)
    return layout


def vbox(*items: QWidget | QLayout | int | None, spacing: int = 8, margins: int = 0) -> QVBoxLayout:
    """Crée une colonne : un entier ajoute un ressort de ce facteur."""
    layout = QVBoxLayout()
    _fill(layout, items, spacing, margins)
    return layout


def _fill(
    layout: QHBoxLayout | QVBoxLayout,
    items: Iterable[QWidget | QLayout | int | None],
    spacing: int,
    margins: int,
) -> None:
    layout.setSpacing(spacing)
    layout.setContentsMargins(margins, margins, margins, margins)
    for item in items:
        if item is None:
            continue
        if isinstance(item, int):
            layout.addStretch(item)
        elif isinstance(item, QLayout):
            layout.addLayout(item)
        else:
            layout.addWidget(item)


class Card(QFrame):
    """Carte avec en-tête facultatif ; le contenu se place dans ``body``."""

    def __init__(
        self,
        title: str = "",
        subtitle: str = "",
        actions: Sequence[QWidget] = (),
        padding: int = 16,
        spacing: int = 12,
    ) -> None:
        super().__init__()
        self.setProperty("role", "card")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.title_label: QLabel | None = None
        if title:
            head = QWidget()
            head.setFixedHeight(48)
            head_layout = QHBoxLayout(head)
            head_layout.setContentsMargins(16, 0, 16, 0)
            head_layout.setSpacing(10)
            self.title_label = label(title, "h2")
            head_layout.addWidget(self.title_label)
            if subtitle:
                caption = label(subtitle, "small")
                caption.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
                head_layout.addWidget(caption, 1)
            else:
                head_layout.addStretch(1)
            for action in actions:
                head_layout.addWidget(action)
            outer.addWidget(head)
            line = QFrame()
            line.setProperty("role", "separator")
            line.setFixedHeight(1)
            outer.addWidget(line)
        self._content = QWidget()
        self.body = QVBoxLayout(self._content)
        self.body.setContentsMargins(padding, padding, padding, padding)
        self.body.setSpacing(spacing)
        outer.addWidget(self._content, 1)


class Badge(QLabel):
    """Pastille de statut : icône et libellé, jamais la couleur seule."""

    def __init__(self, text: str = "", state: str = "") -> None:
        super().__init__(text)
        self.setProperty("role", "badge")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        if state:
            self.setProperty("state", state)

    def update_badge(self, text: str, state: str) -> None:
        """Change le texte et l'état."""
        self.setText(text)
        set_style_property(self, "state", state)


class Banner(QFrame):
    """Message d'état avec icône, à la place d'une couleur seule."""

    def __init__(self, context: AppContext, state: str, title: str, detail: str = "") -> None:
        super().__init__()
        self.setProperty("role", "banner")
        self.setProperty("state", state)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(10)
        layout.addWidget(
            icon_label(context.theme, STATE_ICONS[state], _STATE_TOKENS[state]),
            0,
            Qt.AlignmentFlag.AlignTop,
        )
        texts = QVBoxLayout()
        texts.setSpacing(2)
        strong = label(title, "body-strong", wrap=True)
        texts.addWidget(strong)
        if detail:
            texts.addWidget(label(detail, "small", wrap=True))
        layout.addLayout(texts, 1)


class InfoNote(QFrame):
    """Encart d'aide."""

    def __init__(self, context: AppContext, text: str, icon: str = "info") -> None:
        super().__init__()
        self.setProperty("role", "info")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)
        layout.addWidget(
            icon_label(context.theme, icon, "color.text.muted", 14), 0, Qt.AlignmentFlag.AlignTop
        )
        self.text = label(text, "small", wrap=True)
        layout.addWidget(self.text, 1)


class Field(QWidget):
    """Libellé placé au-dessus d'un champ."""

    def __init__(self, text: str, control: QWidget, help_text: str = "") -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(label(text, "label"))
        layout.addWidget(control)
        self.control = control
        if help_text:
            layout.addWidget(label(help_text, "small", wrap=True))


class Segmented(QFrame):
    """Contrôle segmenté à choix unique."""

    selected = Signal(str)

    def __init__(self, options: Sequence[tuple[str, str]], current: str | None = None) -> None:
        super().__init__()
        self.setProperty("role", "segmented")
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for key, text in options:
            item = QPushButton(text)
            item.setProperty("variant", "segment")
            item.setCheckable(True)
            item.setCursor(Qt.CursorShape.PointingHandCursor)
            item.clicked.connect(lambda _=False, chosen=key: self.selected.emit(chosen))
            self._group.addButton(item)
            layout.addWidget(item)
            self.buttons[key] = item
        self.set_current(current or options[0][0])

    def set_current(self, key: str | None) -> None:
        """Coche un seul segment, ou aucun, sans émettre de signal."""
        # Un groupe exclusif refuse de décocher son bouton actif : on le lève le temps du réglage.
        self._group.setExclusive(False)
        for name, item in self.buttons.items():
            item.setChecked(name == key)
        self._group.setExclusive(True)

    @property
    def current(self) -> str:
        """Clé du segment coché."""
        return next(key for key, item in self.buttons.items() if item.isChecked())


class Gauge(QWidget):
    """Jauge horizontale à repères."""

    def __init__(self, context: AppContext, height: int = 8) -> None:
        super().__init__()
        self._context = context
        self._value = 0.0
        self._maximum = 1.0
        self._marks: list[float] = []
        self._token = "color.text.primary"
        self.setFixedHeight(height + 6)
        self._bar = height
        context.theme.changed.connect(self._on_theme_changed)

    def _on_theme_changed(self, _theme: str) -> None:
        self.update()

    def set_value(
        self,
        value: float,
        maximum: float = 1.0,
        marks: Sequence[float] = (),
        token: str = "color.text.primary",
    ) -> None:
        """Met à jour la valeur, l'échelle et les repères."""
        self._value = value
        self._maximum = maximum
        self._marks = list(marks)
        self._token = token
        self.update()

    def paintEvent(self, event: QEvent) -> None:  # noqa: N802 - nom imposé par Qt
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        theme = self._context.theme
        top = 3
        width = self.width()
        painter.setBrush(theme.color("color.neutral.data-subtle"))
        radius = self._bar / 2
        painter.drawRoundedRect(0, top, width, self._bar, radius, radius)
        share = min(max(self._value / self._maximum, 0.0), 1.0)
        painter.setBrush(theme.color(self._token))
        painter.drawRoundedRect(0, top, int(width * share), self._bar, radius, radius)
        painter.setBrush(theme.color("color.text.muted"))
        for mark in self._marks:
            painter.drawRect(int(width * mark / self._maximum) - 1, 0, 2, self._bar + 6)


class StepHeader(QWidget):
    """En-tête d'une étape : surtitre, titre, phrase d'accompagnement et actions."""

    def __init__(self, overline: str, title: str, subtitle: str = "") -> None:
        super().__init__()
        self.setObjectName("StepHeader")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        self.overline = label(overline.upper(), "overline")
        self.title = label(title, "h1")
        self.subtitle = label(subtitle, wrap=True)
        self.subtitle.setProperty("type", "secondary")
        texts.addWidget(self.overline)
        texts.addWidget(self.title)
        texts.addSpacing(2)
        texts.addWidget(self.subtitle)
        layout.addLayout(texts, 1)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        layout.addLayout(self.actions)


class StepFooter(QFrame):
    """Pied d'étape : message à gauche, boutons à droite."""

    def __init__(self, context: AppContext) -> None:
        super().__init__()
        self.setObjectName("StepFooter")
        self._context = context
        layout = QHBoxLayout(self)
        layout.setContentsMargins(32, 0, 32, 0)
        layout.setSpacing(12)
        self._icon = icon_label(context.theme, "info", "color.text.muted")
        self._message = label("", "small")
        layout.addWidget(self._icon)
        layout.addWidget(self._message, 1)
        self.buttons = QHBoxLayout()
        self.buttons.setSpacing(8)
        layout.addLayout(self.buttons)

    def set_message(self, text: str, state: str = "muted") -> None:
        """Affiche le message du pied."""
        self._message.setText(text)
        set_style_property(self._message, "state", state)
        self._context.theme.set_icon(self._icon, STATE_ICONS[state], _STATE_TOKENS[state])


class ClickableCard(QFrame):
    """Carte qui réagit au clic."""

    clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setProperty("role", "clickable")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - nom imposé par Qt
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class TableDelegate(QStyledItemDelegate):
    """Donne toute la cellule aux contrôles : le QSS leur retirerait la marge du texte."""

    def updateEditorGeometry(  # noqa: N802 - nom imposé par Qt
        self, editor: QWidget, option: QStyleOptionViewItem, index: QModelIndex
    ) -> None:
        editor.setGeometry(option.rect)


class FilledCellDelegate(TableDelegate):
    """Dessine fond et texte d'une cellule : le QSS des tableaux ignorerait ces rôles."""

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        fill = index.data(Qt.ItemDataRole.BackgroundRole)
        if fill is None:
            super().paint(painter, option, index)
            return
        painter.save()
        painter.fillRect(option.rect.adjusted(1, 1, -1, -1), fill)
        ink = index.data(Qt.ItemDataRole.ForegroundRole)
        if ink is not None:
            painter.setPen(ink.color())
        painter.drawText(
            option.rect.adjusted(_CELL_PADDING, 0, -_CELL_PADDING, 0),
            index.data(Qt.ItemDataRole.TextAlignmentRole) or Qt.AlignmentFlag.AlignCenter,
            str(index.data(Qt.ItemDataRole.DisplayRole) or ""),
        )
        painter.restore()


class ColumnFitter(QObject):
    """Étire les colonnes tant qu'elles restent lisibles, sinon fait défiler le tableau."""

    def __init__(
        self, table: QTableWidget, minimum: int, stretch_column: int | None = None
    ) -> None:
        super().__init__(table)
        self._table = table
        self._minimum = minimum
        self._stretch_column = stretch_column
        table.viewport().installEventFilter(self)
        table.model().columnsInserted.connect(lambda *_: self.apply())
        table.model().columnsRemoved.connect(lambda *_: self.apply())
        self.apply()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 - nom imposé par Qt
        if event.type() == QEvent.Type.Resize:
            self.apply()
        return False

    def apply(self) -> None:
        """Choisit le mode de redimensionnement selon la place disponible."""
        table = self._table
        header = table.horizontalHeader()
        room = table.viewport().width()
        if self._stretch_column is None:
            columns = range(table.columnCount())
            fits = room >= table.columnCount() * self._minimum
        else:
            columns = (self._stretch_column,)
            others = sum(
                table.columnWidth(column)
                for column in range(table.columnCount())
                if column != self._stretch_column
            )
            fits = room - others >= self._minimum
        for column in columns:
            if fits:
                header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
            else:
                header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
                table.setColumnWidth(column, self._minimum)


def scroll(content: QWidget) -> QScrollArea:
    """Place un contenu dans une zone défilante sans cadre."""
    content.setObjectName("Page")
    area = QScrollArea()
    area.setWidget(content)
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    return area


def configure_table(table: QTableWidget, row_height: int = 44, editable: bool = False) -> None:
    """Applique les dimensions du design à un tableau."""
    table.setAlternatingRowColors(False)
    table.setShowGrid(False)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(row_height)
    table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
    header = table.horizontalHeader()
    header.setHighlightSections(False)
    header.setFixedHeight(40)
    header.setDefaultAlignment(HEADER_LEFT)
    table.setItemDelegate(TableDelegate(table))
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    if not editable:
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)


def result_table(data: ResultTable, height_for_rows: bool = True) -> QTableWidget:
    """Affiche un tableau intermédiaire d'une méthode."""
    table = QTableWidget(len(data.rows), len(data.column_labels))
    table.setHorizontalHeaderLabels(list(data.column_labels))
    table.setVerticalHeaderLabels(list(data.row_labels))
    configure_table(table, 30)
    table.verticalHeader().setVisible(True)
    table.setSelectionMode(QAbstractItemView.SelectionMode.ContiguousSelection)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
    for row, values in enumerate(data.rows):
        for column, value in enumerate(values):
            text = format_number(round(float(value), 6)) if isinstance(value, float) else str(value)
            item = QTableWidgetItem(text)
            item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row, column, item)
    table.horizontalHeader().setDefaultAlignment(HEADER_RIGHT)
    ColumnFitter(table, RESULT_COLUMN_WIDTH)
    if height_for_rows:
        table.setFixedHeight(46 + 30 * max(len(data.rows), 1))
    return table


def table_to_tsv(table: QTableWidget) -> str:
    """Rend un tableau copiable dans un tableur."""
    headers = [
        table.horizontalHeaderItem(column).text() if table.horizontalHeaderItem(column) else ""
        for column in range(table.columnCount())
    ]
    rows = ["\t".join(["", *headers])]
    for row in range(table.rowCount()):
        heading = table.verticalHeaderItem(row)
        cells = [heading.text() if heading else ""]
        for column in range(table.columnCount()):
            item = table.item(row, column)
            cells.append(item.text() if item else "")
        rows.append("\t".join(cells))
    return "\n".join(rows)


def heat_colors(theme: ThemeManager, level: int) -> tuple[QColor, QColor]:
    """Renvoie le fond et le texte d'un niveau de carte de chaleur (1 à 5)."""
    bounded = min(max(level, 1), 5)
    return theme.color(f"color.heat.{bounded}"), theme.color(f"color.heat.on-{bounded}")
