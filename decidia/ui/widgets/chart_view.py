"""Affichage d'une figure Matplotlib dans un widget Qt."""

from __future__ import annotations

import os

os.environ.setdefault("QT_API", "pyside6")

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from PySide6.QtWidgets import QVBoxLayout, QWidget  # noqa: E402


class ChartView(QWidget):
    """Conteneur qui remplace sa figure à chaque mise à jour."""

    def __init__(self, minimum_height: int = 220) -> None:
        super().__init__()
        self.setMinimumHeight(minimum_height)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._canvas: FigureCanvasQTAgg | None = None
        self.figure: Figure | None = None

    def show_figure(self, figure: Figure) -> None:
        """Affiche une nouvelle figure."""
        if self._canvas is not None:
            self._layout.removeWidget(self._canvas)
            self._canvas.setParent(None)
            self._canvas.deleteLater()
        self.figure = figure
        self._canvas = FigureCanvasQTAgg(figure)
        self._layout.addWidget(self._canvas)
        self._canvas.draw_idle()
