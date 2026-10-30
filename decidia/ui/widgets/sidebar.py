"""Barre latérale : les étapes du processus, zone sombre dans les deux thèmes."""

from __future__ import annotations

from typing import Final

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from decidia.services import StepState, StepStatus
from decidia.ui.context import AppContext
from decidia.ui.widgets.common import label, set_style_property

EXPANDED_WIDTH: Final = 248
COLLAPSED_WIDTH: Final = 64
_ROW_WIDTH: Final = 224
_COLLAPSED_ROW_WIDTH: Final = 40
_LOGO_WIDTH: Final = 30
_MARKER_SIZE: Final = 22
_BRAND_MARGIN: Final = 20
_ROW_MARGIN: Final = 8
LABELS: Final = {
    1: "Projet",
    3: "Critères et poids",
    4: "Matrice de décision",
    5: "Méthodes",
    6: "Résultats",
    7: "Comparaison et robustesse",
    8: "Recommandation et export",
    9: "Incertitude et risque",
}
# Teintes de la maquette, propres à la pastille sur fond sombre.
_MARKERS: Final = {
    StepState.DONE: ("#1E3B49", None, "#5CCB95", "check"),
    StepState.ERROR: ("#4A2A3A", None, "#F2827A", "x"),
    StepState.WARNING: ("#3D3B26", None, "#E9CD4E", "triangle-alert"),
    StepState.LOCKED: (None, "#34436B", "#8790AB", "lock"),
    StepState.TODO: (None, "#8790AB", "#C3CADD", None),
}


class Logo(QWidget):
    """Logo Decidia : deux trajectoires, celle de la décision en orange."""

    def __init__(self, width: int, height: int, stem: str, base: str, accent: str) -> None:
        super().__init__()
        self.setFixedSize(width, height)
        self._colors = (stem, base, accent)

    def set_colors(self, stem: str, base: str, accent: str) -> None:
        """Change les couleurs."""
        self._colors = (stem, base, accent)
        self.update()

    def paintEvent(self, event: object) -> None:  # noqa: N802 - nom imposé par Qt
        stem, base, accent = self._colors
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        scale = min(self.width() / 102, self.height() / 86)
        painter.scale(scale, scale)
        painter.translate(-11, -22)
        lower = QPainterPath()
        lower.moveTo(26, 69)
        lower.lineTo(86, 69)
        lower.moveTo(26, 69)
        lower.cubicTo(54, 69, 58, 101, 86, 101)
        painter.setPen(self._pen(stem, 7))
        painter.drawPath(lower)
        upper = QPainterPath()
        upper.moveTo(26, 69)
        upper.cubicTo(54, 69, 58, 37, 92, 37)
        painter.setPen(self._pen(accent, 8))
        painter.drawPath(upper)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(accent))
        painter.drawEllipse(87, 26, 22, 22)
        painter.setBrush(QColor(base))
        painter.drawEllipse(15, 58, 22, 22)

    @staticmethod
    def _pen(color: str, width: float) -> QPen:
        pen = QPen(QColor(color), width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        return pen


class StepMarker(QWidget):
    """Pastille d'une étape : numéro, coche, croix, triangle ou cadenas."""

    def __init__(self, context: AppContext, number: int) -> None:
        super().__init__()
        self.setFixedSize(_MARKER_SIZE, _MARKER_SIZE)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._context = context
        self._number = number
        self._state = StepState.LOCKED
        self._current = False

    def set_state(self, state: StepState, current: bool) -> None:
        """Change l'état affiché."""
        self._state = state
        self._current = current
        self.update()

    def paintEvent(self, event: object) -> None:  # noqa: N802 - nom imposé par Qt
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        theme = self._context.theme
        accent = theme.token("color.sidebar.accent")
        if self._current:
            fill, ring, ink, icon = theme.token("color.sidebar.active"), accent, accent, None
        else:
            fill, ring, ink, icon = _MARKERS[self._state]
        painter.setBrush(QColor(fill) if fill else Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(ring), 1.5) if ring else Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(1, 1, 20, 20))
        if icon:
            painter.drawPixmap(5, 5, theme.pixmap(icon, ink, 12, 2.5))
        else:
            font = QFont(self.font())
            font.setPixelSize(11)
            font.setWeight(QFont.Weight.DemiBold)
            painter.setFont(font)
            painter.setPen(QColor(ink))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, str(self._number))


class NavRow(QPushButton):
    """Ligne cliquable de la barre latérale."""

    def __init__(self, context: AppContext, number: int) -> None:
        super().__init__()
        self.number = number
        self.setProperty("role", "nav")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(36)
        self._context = context
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(_ROW_MARGIN, 0, _ROW_MARGIN, 0)
        self._layout.setSpacing(10)
        self.marker = StepMarker(context, number)
        self._layout.addWidget(self.marker)
        self.text_label = QLabel()
        self.text_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._layout.addWidget(self.text_label, 1)
        self.badge = QLabel()
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setFixedHeight(18)
        self.badge.setMinimumWidth(20)
        self.badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._layout.addWidget(self.badge)
        self.badge.hide()

    def apply(self, text: str, status: StepStatus, current: bool, collapsed: bool) -> None:
        """Met la ligne à jour."""
        self.text_label.setText(text)
        self.marker.set_state(status.state, current)
        self.setChecked(current)
        self.setEnabled(status.is_open)
        self.setCursor(
            Qt.CursorShape.PointingHandCursor
            if status.is_open
            else Qt.CursorShape.ForbiddenCursor
        )
        state = "étape en cours" if current else status.state.value
        self.setToolTip(f"{status.number} · {text} — {state}")
        self.text_label.setVisible(not collapsed)
        self.setFixedWidth(_COLLAPSED_ROW_WIDTH if collapsed else _ROW_WIDTH)
        margin = (_COLLAPSED_ROW_WIDTH - _MARKER_SIZE) // 2 if collapsed else _ROW_MARGIN
        self._layout.setContentsMargins(margin, 0, margin, 0)
        if status.badge and not collapsed:
            self.badge.setText(str(status.badge))
            ink = "#F2827A" if status.state is StepState.ERROR else "#E9CD4E"
            fill = "#4A2A3A" if status.state is StepState.ERROR else "#3D3B26"
            self.badge.setStyleSheet(
                f"background:{fill};color:{ink};border-radius:9px;padding:0 6px;"
                "font-size:11px;font-weight:600;"
            )
            self.badge.show()
        else:
            self.badge.hide()
        color = "#FFFFFF" if current else ("#8790AB" if not status.is_open else "#C3CADD")
        weight = 600 if current else 400
        self.text_label.setStyleSheet(f"color:{color};font-weight:{weight};background:transparent;")


class Sidebar(QFrame):
    """Navigation entre les écrans ; un écran verrouillé n'est pas accessible."""

    navigated = Signal(int)

    def __init__(self, context: AppContext) -> None:
        super().__init__()
        self.setObjectName("Sidebar")
        self._context = context
        self._collapsed = False
        self._current = 0
        self.setFixedWidth(EXPANDED_WIDTH)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._brand_row = QWidget()
        self._brand_row.setFixedHeight(56)
        self._brand_layout = QHBoxLayout(self._brand_row)
        brand = self._brand_layout
        brand.setContentsMargins(_BRAND_MARGIN, 0, _BRAND_MARGIN, 0)
        brand.setSpacing(10)
        self.logo = Logo(_LOGO_WIDTH, 25, "#7D88A8", "#FFFFFF", "#F0A53A")
        brand.addWidget(self.logo)
        self._brand = label("Decidia")
        self._brand.setObjectName("Brand")
        brand.addWidget(self._brand)
        brand.addStretch(1)
        layout.addWidget(self._brand_row)

        content = QWidget()
        content.setObjectName("SidebarContent")
        content.setStyleSheet("#SidebarContent { background: transparent; }")
        rows = QVBoxLayout(content)
        rows.setContentsMargins(12, 4, 12, 12)
        rows.setSpacing(2)
        self.home = QPushButton()
        self.home.setProperty("role", "nav")
        self.home.setCheckable(True)
        self.home.setFixedHeight(36)
        self.home.setToolTip("Accueil")
        self.home.setCursor(Qt.CursorShape.PointingHandCursor)
        self.home.clicked.connect(lambda: self.navigated.emit(0))
        context.theme.set_icon(self.home, "house", "color.sidebar.text-secondary")
        rows.addWidget(self.home)

        # Sans le titre « PROCESSUS », un trait sépare l'accueil des étapes.
        self._home_divider = QWidget()
        divider = QVBoxLayout(self._home_divider)
        divider.setContentsMargins(0, 8, 0, 8)
        line = QFrame()
        line.setProperty("role", "separator")
        line.setFixedHeight(1)
        divider.addWidget(line)
        self._home_divider.hide()
        rows.addWidget(self._home_divider)

        self._process = QWidget()
        process = QHBoxLayout(self._process)
        process.setContentsMargins(8, 16, 8, 6)
        title = label("PROCESSUS", "overline")
        self._progress = label("", "overline")
        process.addWidget(title)
        process.addStretch(1)
        process.addWidget(self._progress)
        rows.addWidget(self._process)

        self.rows: dict[int, NavRow] = {}
        for number in range(1, 9):
            rows.addWidget(self._row(number))
        self._line = QFrame()
        self._line.setProperty("role", "separator")
        self._line.setFixedHeight(1)
        rows.addSpacing(12)
        rows.addWidget(self._line)
        rows.addSpacing(12)
        self._group = label("ANALYSE COMPLÉMENTAIRE", "overline")
        self._group.setContentsMargins(8, 0, 8, 6)
        rows.addWidget(self._group)
        rows.addWidget(self._row(9))
        rows.addStretch(1)

        area = QScrollArea()
        area.setWidget(content)
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setStyleSheet("QScrollArea { background: transparent; }")
        area.viewport().setAutoFillBackground(False)
        layout.addWidget(area, 1)

        footer = QFrame()
        footer.setStyleSheet("border-top: 1px solid #26345A;")
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(12, 8, 12, 8)
        self.toggle = QPushButton("Réduire le panneau")
        self.toggle.setProperty("role", "nav")
        self.toggle.setFixedHeight(32)
        self.toggle.setToolTip("Réduire le panneau (Ctrl+B)")
        self.toggle.setStyleSheet("border-top: none;")
        self.toggle.clicked.connect(self.toggle_collapsed)
        context.theme.set_icon(self.toggle, "panel-left-close", "color.sidebar.text-secondary")
        footer_layout.addWidget(self.toggle)
        layout.addWidget(footer)
        self.home.setIconSize(QSize(16, 16))

    def _row(self, number: int) -> NavRow:
        row = NavRow(self._context, number)
        row.clicked.connect(lambda: self.navigated.emit(number))
        self.rows[number] = row
        return row

    @property
    def is_collapsed(self) -> bool:
        """Indique si la barre est réduite."""
        return self._collapsed

    def toggle_collapsed(self) -> None:
        """Passe de la barre déployée à la barre réduite."""
        self._collapsed = not self._collapsed
        self.setFixedWidth(COLLAPSED_WIDTH if self._collapsed else EXPANDED_WIDTH)
        self._brand.setVisible(not self._collapsed)
        self._process.setVisible(not self._collapsed)
        self._group.setVisible(not self._collapsed)
        self._home_divider.setVisible(self._collapsed)
        margin = (
            (COLLAPSED_WIDTH - _LOGO_WIDTH) // 2 if self._collapsed else _BRAND_MARGIN
        )
        self._brand_layout.setContentsMargins(margin, 0, margin, 0)
        self.toggle.setText("" if self._collapsed else "Réduire le panneau")
        self.toggle.setToolTip(
            "Développer le panneau (Ctrl+B)" if self._collapsed else "Réduire le panneau (Ctrl+B)"
        )
        self._context.theme.set_icon(
            self.toggle,
            "panel-left-open" if self._collapsed else "panel-left-close",
            "color.sidebar.text-secondary",
        )
        self.home.setText("" if self._collapsed else "Accueil")
        width = _COLLAPSED_ROW_WIDTH if self._collapsed else _ROW_WIDTH
        for item in (self.home, self.toggle):
            item.setFixedWidth(width)
            set_style_property(item, "collapsed", self._collapsed)
        self.refresh(self._statuses, self._current, self._label, self._progress_text)

    def refresh(
        self,
        statuses: dict[int, StepStatus],
        current: int,
        alternatives_label: str,
        progress: str,
    ) -> None:
        """Redessine les lignes selon l'état des étapes."""
        self._statuses = statuses
        self._current = current
        self._label = alternatives_label
        self._progress_text = progress
        self._progress.setText(progress)
        self.home.setChecked(current == 0)
        if not self._collapsed:
            self.home.setText("Accueil")
        for number, row in self.rows.items():
            text = alternatives_label if number == 2 else LABELS[number]
            row.apply(text, statuses[number], number == current, self._collapsed)
