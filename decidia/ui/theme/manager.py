"""Thème actif de l'application et rendu des icônes."""

from __future__ import annotations

from typing import Final

from PySide6.QtCore import QByteArray, QObject, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication, QLabel, QWidget

from decidia.ui.theme.build_qss import stylesheet
from decidia.ui.theme.icons import ICON_PATHS
from decidia.ui.theme.tokens import tokens_for

_FALLBACK_ICON: Final = "circle"
ICON_PROPERTY: Final = "iconName"
ICON_COLOR_PROPERTY: Final = "iconColor"
ICON_SIZE_PROPERTY: Final = "iconPixels"


class ThemeManager(QObject):
    """Charge les feuilles de style et fournit couleurs et icônes aux widgets."""

    changed = Signal(str)

    def __init__(self, theme: str = "light") -> None:
        super().__init__()
        self._theme = theme
        self._tokens = tokens_for(theme)
        self._cache: dict[tuple[str, str, int, float], QPixmap] = {}

    @property
    def theme(self) -> str:
        """Nom du thème actif."""
        return self._theme

    def token(self, name: str) -> str:
        """Renvoie la valeur d'un jeton."""
        return self._tokens[name]

    def color(self, name: str) -> QColor:
        """Renvoie la couleur d'un jeton."""
        return QColor(self._tokens[name])

    def tokens(self) -> dict[str, str]:
        """Renvoie tous les jetons du thème."""
        return dict(self._tokens)

    def apply(self, theme: str | None = None) -> None:
        """Applique un thème à toute l'application."""
        self._theme = theme or self._theme
        self._tokens = tokens_for(self._theme)
        application = QApplication.instance()
        application.setStyleSheet(stylesheet(self._theme))
        for widget in application.allWidgets():
            self._refresh_icon(widget)
        self.changed.emit(self._theme)

    def pixmap(self, name: str, color: str, size: int = 16, stroke: float = 2.0) -> QPixmap:
        """Dessine une icône Lucide de la couleur demandée."""
        ratio = QApplication.instance().devicePixelRatio()
        key = (f"{name}:{stroke}", color, size, ratio)
        if key not in self._cache:
            path = ICON_PATHS.get(name, ICON_PATHS[_FALLBACK_ICON])
            svg = (
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
                f'stroke="{color}" stroke-width="{stroke}" stroke-linecap="round" '
                f'stroke-linejoin="round"><path d="{path}"/></svg>'
            )
            pixmap = QPixmap(QSize(size, size) * ratio)
            pixmap.fill(Qt.GlobalColor.transparent)
            pixmap.setDevicePixelRatio(ratio)
            painter = QPainter(pixmap)
            QSvgRenderer(QByteArray(svg.encode("utf-8"))).render(painter, QRectF(0, 0, size, size))
            painter.end()
            self._cache[key] = pixmap
        return self._cache[key]

    def icon(self, name: str, token: str = "color.text.primary", size: int = 16) -> QIcon:
        """Renvoie une icône colorée par un jeton."""
        return QIcon(self.pixmap(name, self._tokens[token], size))

    def set_icon(
        self,
        widget: QWidget,
        name: str,
        token: str = "color.text.primary",
        size: int = 16,
    ) -> None:
        """Pose une icône qui suivra les changements de thème."""
        widget.setProperty(ICON_PROPERTY, name)
        widget.setProperty(ICON_COLOR_PROPERTY, token)
        widget.setProperty(ICON_SIZE_PROPERTY, size)
        self._refresh_icon(widget)

    def _refresh_icon(self, widget: QWidget) -> None:
        name = widget.property(ICON_PROPERTY)
        if not name:
            return
        token = widget.property(ICON_COLOR_PROPERTY)
        size = widget.property(ICON_SIZE_PROPERTY)
        if isinstance(widget, QLabel):
            widget.setPixmap(self.pixmap(name, self._tokens[token], size))
        else:
            widget.setIcon(self.icon(name, token, size))
            widget.setIconSize(QSize(size, size))
