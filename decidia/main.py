"""Point d'entrée de Decidia."""

from __future__ import annotations

import logging
import sys

from PySide6.QtWidgets import QApplication

from decidia.ui.main_window import MainWindow
from decidia.ui.theme.manager import ThemeManager


def main() -> int:
    """Lance l'application."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s : %(message)s")
    application = QApplication(sys.argv)
    application.setApplicationName("Decidia")
    application.setOrganizationName("Decidia")
    theme = ThemeManager("light")
    theme.apply()
    window = MainWindow(theme=theme)
    window.show()
    return application.exec()


if __name__ == "__main__":
    raise SystemExit(main())
