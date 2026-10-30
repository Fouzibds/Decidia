"""Aucun contrôle ne doit être coupé, sur aucun écran, à la taille par défaut de la fenêtre."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QEvent
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QLabel,
    QPushButton,
    QTabWidget,
    QWidget,
)

from decidia.models import Direction
from decidia.ui.main_window import MainWindow
from decidia.ui.widgets.common import Segmented
from decidia.ui.widgets.sidebar import COLLAPSED_WIDTH, EXPANDED_WIDTH

_COMBO_CHROME = 50
_SPIN_LEFT_MARGIN = 8
_LAYOUT_TIMEOUT_MS = 2000


def _clipped(root: QWidget) -> list[str]:
    problems = []
    for widget in root.findChildren(QWidget):
        if not widget.isVisible():
            continue
        if isinstance(widget, QPushButton) and widget.sizeHint().width() > widget.width() + 1:
            problems.append(f"bouton « {widget.text()} »")
        elif isinstance(widget, QComboBox):
            metrics = widget.fontMetrics()
            longest = max(
                (metrics.horizontalAdvance(widget.itemText(i)) for i in range(widget.count())),
                default=0,
            )
            if longest + _COMBO_CHROME > widget.width() + 1:
                problems.append(f"liste « {widget.currentText()} »")
        elif (
            isinstance(widget, QLabel)
            and widget.text()
            and not widget.wordWrap()
            and widget.sizeHint().width() > widget.width() + 1
        ):
            problems.append(f"libellé « {widget.text()[:40]} »")
        elif (
            isinstance(widget, QLabel)
            and widget.wordWrap()
            and widget.heightForWidth(widget.width()) > widget.height() + 1
        ):
            problems.append(f"texte tronqué « {widget.text()[:40]} »")
    return problems


def _assert_settles_unclipped(qtbot, screen: QWidget) -> None:
    """Laisse à la mise en page le temps de finir : un poste chargé peut la retarder."""
    qtbot.waitUntil(lambda: not _clipped(screen), timeout=_LAYOUT_TIMEOUT_MS)


@pytest.fixture
def filled(qtbot, window: MainWindow) -> MainWindow:
    window.resize(1440, 844)
    window.service.new_from_template("fournisseur")
    window.service.run_methods()
    window.service.recommend()
    return window


@pytest.mark.parametrize("index", range(10))
def test_nothing_is_clipped_on_any_tab(qtbot, filled: MainWindow, index: int) -> None:
    filled.navigate(index)
    screen = filled.screens[index]
    _assert_settles_unclipped(qtbot, screen)
    for tabs in screen.findChildren(QTabWidget):
        for page in range(tabs.count()):
            tabs.setCurrentIndex(page)
            _assert_settles_unclipped(qtbot, screen)


def test_empty_home_message_is_fully_visible(qtbot, window: MainWindow) -> None:
    window.resize(1440, 844)
    window.navigate(0)
    qtbot.wait(10)
    assert not _clipped(window.screens[0])


def test_cell_controls_fill_their_cell(qtbot, filled: MainWindow) -> None:
    filled.navigate(3)
    qtbot.wait(10)
    table = filled.screens[3].table
    holder = table.cellWidget(0, 3)
    assert holder.width() == table.columnWidth(3)
    toggle = holder.findChild(QWidget, "sense-C1")
    assert toggle.minimumSizeHint().width() <= toggle.width()


def _sense_states(window: MainWindow, criterion_id: str) -> dict[str, bool]:
    toggle = window.screens[3].table.findChild(Segmented, f"sense-{criterion_id}")
    return {key: item.isChecked() for key, item in toggle.buttons.items()}


def test_only_one_direction_is_checked(qtbot, filled: MainWindow) -> None:
    filled.navigate(3)
    qtbot.wait(10)
    assert _sense_states(filled, "C1") == {"max": False, "min": True}
    assert _sense_states(filled, "C4") == {"max": True, "min": False}


def test_clicking_a_direction_replaces_the_other(qtbot, filled: MainWindow) -> None:
    filled.navigate(3)
    qtbot.wait(10)
    toggle = filled.screens[3].table.findChild(Segmented, "sense-C1")
    toggle.buttons["max"].click()
    qtbot.wait(10)
    assert filled.service.project.criterion("C1").direction is Direction.MAXIMIZE
    assert _sense_states(filled, "C1") == {"max": True, "min": False}


def test_undefined_direction_checks_nothing(qtbot, filled: MainWindow) -> None:
    filled.navigate(3)
    created = filled.screens[3].add_criterion("Nouveau", direction=None)
    qtbot.wait(10)
    assert _sense_states(filled, created.id) == {"max": False, "min": False}


def _center_x(widget: QWidget, bar: QWidget) -> float:
    return widget.mapTo(bar, widget.rect().topLeft()).x() + widget.width() / 2


def test_collapsed_panel_shares_one_axis(qtbot, filled: MainWindow) -> None:
    filled.navigate(3)
    bar = filled.sidebar
    bar.toggle_collapsed()
    qtbot.wait(10)
    axis = COLLAPSED_WIDTH / 2
    widgets = [bar.logo, bar.home, bar.toggle, *(row.marker for row in bar.rows.values())]
    assert [_center_x(widget, bar) for widget in widgets] == [axis] * len(widgets)
    assert bar.home.property("collapsed") is True
    assert bar.toggle.property("collapsed") is True


def test_expanding_the_panel_restores_it(qtbot, filled: MainWindow) -> None:
    filled.navigate(3)
    bar = filled.sidebar
    bar.toggle_collapsed()
    qtbot.wait(10)
    bar.toggle_collapsed()
    qtbot.wait(10)
    assert bar.width() == EXPANDED_WIDTH
    assert bar.home.text() == "Accueil"
    assert bar.home.property("collapsed") is False
    assert not _clipped(bar)


def test_theme_switch_ignores_deleted_gauges(qtbot, filled: MainWindow) -> None:
    filled.navigate(3)
    qtbot.wait(10)
    filled.service.set_weight("C1", 0.3)
    filled.refresh_all()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
    current = filled.theme_manager.theme
    filled.theme_manager.apply("dark" if current == "light" else "light")
    filled.theme_manager.apply(current)


def test_spin_boxes_leave_room_before_the_text(qtbot, filled: MainWindow) -> None:
    filled.navigate(3)
    qtbot.wait(10)
    spins = filled.screens[3].findChildren(QAbstractSpinBox)
    assert spins
    assert all(
        spin.lineEdit().textMargins().left() == _SPIN_LEFT_MARGIN for spin in spins
    )
