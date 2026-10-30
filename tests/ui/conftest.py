"""Fenêtre réelle, sans affichage, isolée des réglages de l'utilisateur."""

from __future__ import annotations

import gc
import os
from collections.abc import Iterator
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Sans police, le mode offscreen dessine des cases larges qui fausseraient les mesures.
if Path("C:/Windows/Fonts").is_dir():
    os.environ.setdefault("QT_QPA_FONTDIR", "C:/Windows/Fonts")

import pytest  # noqa: E402
from PySide6.QtCore import QCoreApplication, QEvent, QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from decidia.ui.main_window import MainWindow  # noqa: E402
from decidia.ui.theme.manager import ThemeManager  # noqa: E402


@pytest.fixture(scope="session")
def styled_application(qapp: QApplication) -> ThemeManager:
    """Applique la feuille de style une seule fois : c'est coûteux."""
    theme = ThemeManager("light")
    theme.apply()
    return theme


@pytest.fixture
def window(
    qtbot,
    styled_application: ThemeManager,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[MainWindow]:
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *_args, **_kwargs: QMessageBox.StandardButton.Discard,
    )
    theme = ThemeManager("light")
    settings = QSettings(str(tmp_path / "reglages.ini"), QSettings.Format.IniFormat)
    result = MainWindow(theme=theme, settings=settings)
    result.show()
    yield result
    qtbot.waitUntil(lambda: not result.context.is_busy, timeout=30000)
    result.close()
    result.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    del result
    gc.collect()
