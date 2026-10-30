"""Cycle de vie réel : un processus séparé ouvre, calcule, ferme, et doit sortir proprement."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = r"""
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QSettings, QTimer
from PySide6.QtWidgets import QApplication

from decidia.ui.main_window import MainWindow
from decidia.ui.theme.manager import ThemeManager

application = QApplication([])
theme = ThemeManager()
theme.apply()
settings = QSettings(str(Path(tempfile.mkdtemp()) / "r.ini"), QSettings.Format.IniFormat)
window = MainWindow(theme=theme, settings=settings)
window.show()


def compute():
    window.service.new_from_template("fournisseur")
    window.navigate(5)
    screen = window.screens[5]
    screen.run_methods(list(screen.cards))


def simulate():
    window.navigate(7)
    screen = window.screens[7]
    screen.tabs.setCurrentIndex(2)
    screen.simulations.setValue(100000)
    screen.run_simulation()


def leave():
    window.service._dirty = False
    window.close()
    application.quit()


QTimer.singleShot(100, compute)
QTimer.singleShot(1500, simulate)
QTimer.singleShot(1800, leave)
sys.exit(application.exec())
"""


def test_application_exits_cleanly_even_during_a_simulation() -> None:
    environment = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONPATH": str(ROOT)}
    completed = subprocess.run(
        [sys.executable, "-c", SCRIPT],
        capture_output=True,
        text=True,
        timeout=120,
        env=environment,
        cwd=ROOT,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr[-2000:]
