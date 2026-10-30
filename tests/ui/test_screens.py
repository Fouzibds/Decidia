"""Comportement des écrans, de la coquille et des éditeurs."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QDoubleSpinBox, QLabel, QScrollArea, QTableWidgetItem

from decidia.models import (
    Direction,
    NodeKind,
    NormalizationTechnique,
    PreferenceKind,
)
from decidia.services import ProcessTracker, ProjectService, StepState
from decidia.ui.dialogs import ConfirmDialog, ScaleDialog, TextDialog
from decidia.ui.main_window import MainWindow
from decidia.ui.screens.analysis import _short
from decidia.ui.text import parse_french, plural, pluralize
from decidia.ui.widgets.common import Banner, FilledCellDelegate, Segmented
from decidia.ui.widgets.pairwise_editor import judgement_text, parse_judgement


def test_starts_on_home_with_every_step_locked(window: MainWindow) -> None:
    assert window.current_step == 0
    assert all(not row.isEnabled() for row in window.sidebar.rows.values())
    assert window.top_bar.title.text() == "Accueil"
    assert window.status_project.text() == "Aucun projet ouvert"


def test_sidebar_keeps_the_design_width(window: MainWindow) -> None:
    assert window.sidebar.width() == 248


@pytest.mark.parametrize("step", range(1, 10))
def test_no_screen_scrolls_sideways_at_the_design_size(
    window: MainWindow, qtbot, step: int
) -> None:
    window.resize(1440, 900)
    window.service.new_from_template("incertitude")
    window.service.run_methods()
    window.service.recommend()
    window.navigate(step)
    qtbot.wait(100)
    for area in window.screens[step].findChildren(QScrollArea):
        if area.isVisible():
            assert area.horizontalScrollBar().maximum() == 0


def test_heatmap_cells_keep_their_design_colors(qapp, window: MainWindow) -> None:
    window.service.new_from_template("laptop")
    window.service.run_methods()
    window.navigate(7)
    table = window.screens[7].ranks_table
    assert isinstance(table.itemDelegate(), FilledCellDelegate)
    rank_one = next(
        table.item(row, 0) for row in range(table.rowCount()) if table.item(row, 0).text() == "1"
    )
    assert rank_one.background().color().name().upper() == "#22365E"
    image = table.viewport().grab().toImage()
    rect = table.visualItemRect(rank_one)
    pixel = image.pixelColor(rect.left() + 4, rect.top() + 4)
    assert pixel.name().upper() == "#22365E"


def test_method_names_are_shortened_in_narrow_columns() -> None:
    assert _short("ELECTRE I") == "ELEC."
    assert _short("SAW") == "SAW"


def test_home_lists_the_four_templates(window: MainWindow) -> None:
    keys = [item.key for item in window.service.templates.list_templates()]
    assert keys == ["fournisseur", "incertitude", "laptop", "projet"]
    home = window.screens[0]
    assert home._models.count() == 4


def test_templates_are_marked_illustrative(window: MainWindow) -> None:
    for template in window.service.templates.list_templates():
        assert "données illustratives" in template.description.lower()


def test_locked_step_cannot_be_opened(window: MainWindow) -> None:
    window.service.new_project("Test")
    window.navigate(6)
    assert window.current_step != 6
    assert window.sidebar.rows[5].isEnabled() is False


def test_process_tracker_follows_the_data() -> None:
    service = ProjectService()
    tracker = ProcessTracker(service)
    assert tracker.statuses()[1].state is StepState.LOCKED
    service.new_project("")
    assert tracker.statuses()[1].state is StepState.TODO
    assert tracker.statuses()[4].state is StepState.LOCKED
    service.new_from_template("laptop")
    statuses = tracker.statuses()
    assert [statuses[n].state for n in range(1, 5)] == [StepState.DONE] * 4
    assert statuses[5].state is StepState.TODO
    assert statuses[6].state is StepState.LOCKED
    service.set_cell("A1", "C1", None)
    statuses = tracker.statuses()
    assert statuses[4].state is StepState.ERROR
    assert statuses[4].badge == 1
    assert statuses[5].state is StepState.LOCKED
    service.undo()
    service.run_methods()
    statuses = tracker.statuses()
    assert statuses[6].state is StepState.DONE
    assert statuses[7].state is StepState.TODO
    assert tracker.validated_count(statuses) == 6


def test_process_tracker_reports_weight_errors() -> None:
    service = ProjectService()
    tracker = ProcessTracker(service)
    service.new_from_template("laptop")
    service.set_weight("C1", 0.9)
    assert tracker.statuses()[3].state is StepState.ERROR
    service.undo()
    service.set_weights({"C1": 0.0, "C2": 0.55})
    assert tracker.statuses()[3].state is StepState.WARNING


def test_process_tracker_with_too_few_elements() -> None:
    service = ProjectService()
    tracker = ProcessTracker(service)
    service.new_project("x")
    service.add_alternative("a")
    service.add_criterion("c", direction=Direction.MAXIMIZE)
    statuses = tracker.statuses()
    assert statuses[2].state is StepState.ERROR
    assert statuses[3].state is StepState.ERROR


def test_status_bar_counts_errors_and_links_to_the_matrix(qtbot, window: MainWindow) -> None:
    window.service.new_from_template("laptop")
    window.navigate(1)
    assert window.status_errors.text() == "Aucune erreur"
    window.service.set_cell("A1", "C1", None)
    qtbot.waitUntil(lambda: window.status_errors.text() == "1 erreur", timeout=2000)
    qtbot.mouseClick(window.status_errors, Qt.MouseButton.LeftButton)
    assert window.current_step == 4


def test_undo_redo_buttons(qtbot, window: MainWindow) -> None:
    window.service.new_from_template("laptop")
    window.service.set_cell("A1", "C1", 1)
    qtbot.waitUntil(window.top_bar.undo.isEnabled, timeout=2000)
    qtbot.mouseClick(window.top_bar.undo, Qt.MouseButton.LeftButton)
    assert window.service.project.cell("A1", "C1") == 185000
    qtbot.waitUntil(window.top_bar.redo.isEnabled, timeout=2000)


def test_dirty_indicator_and_save(qtbot, window: MainWindow, tmp_path: Path) -> None:
    window.service.new_from_template("laptop")
    window.service.set_cell("A1", "C1", 1)
    qtbot.waitUntil(window.top_bar.dirty.isVisible, timeout=2000)
    assert window._write(str(tmp_path / "pc"))
    assert not window.top_bar.dirty.isVisible()
    assert window.context.recent.paths() == [str(tmp_path / "pc.moad.json")]
    assert "Dernière sauvegarde" in window.status_info.text()


def test_open_recent_project_from_home(qtbot, window: MainWindow, tmp_path: Path) -> None:
    window.service.new_from_template("laptop")
    window._write(str(tmp_path / "pc"))
    window.service.close_project()
    window.navigate(0)
    home = window.screens[0]
    home.refresh()
    assert home._recent_table.rowCount() == 1
    home._filter.setText("introuvable")
    assert home._recent_table.rowCount() == 0
    home._filter.setText("")
    home._open(home._recent_table.item(0, 0))
    assert window.current_step == 1


def test_open_invalid_file_shows_e18(window: MainWindow, tmp_path: Path) -> None:
    path = tmp_path / "x.moad.json"
    path.write_text("oups", encoding="utf-8")
    window.open_path(str(path))
    assert window._toast.isVisible()
    assert "JSON invalide" in window._toast_detail.text()
    assert not window.service.is_open


def test_autosave(window: MainWindow, tmp_path: Path) -> None:
    assert window.autosave() is None
    window.service.new_from_template("laptop")
    window._write(str(tmp_path / "pc"))
    assert window.autosave() is None
    window.service.set_cell("A1", "C1", 1)
    saved = window.autosave()
    assert saved.name == "pc.autosave.moad.json"
    assert saved.exists()


def test_theme_switch_redraws_everything(qtbot, window: MainWindow) -> None:
    window.service.new_from_template("laptop")
    window.service.run_methods()
    window.navigate(7)
    window.top_bar.theme.buttons["dark"].click()
    assert window.theme_manager.theme == "dark"
    assert "#0B1428" in window.theme_manager.token("color.bg.app")
    window.top_bar.theme.buttons["light"].click()
    assert window.theme_manager.theme == "light"


def test_sidebar_collapses(window: MainWindow) -> None:
    window.service.new_project("x")
    window.sidebar.toggle_collapsed()
    assert window.sidebar.width() == 64
    assert not window.sidebar.rows[1].text_label.isVisible()
    window.sidebar.toggle_collapsed()
    assert window.sidebar.width() == 248


def test_every_screen_opens_in_both_themes(qtbot, window: MainWindow) -> None:
    window.service.new_from_template("incertitude")
    window.service.run_methods()
    window.service.recommend()
    window.service.evaluate_uncertainty()
    window.service.solve_tree()
    for theme in ("light", "dark"):
        window.theme_manager.apply(theme)
        for step in range(10):
            window.navigate(step)
            assert window.current_step == step


def test_alternatives_add_remove_and_filter(
    window: MainWindow,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = window.service
    service.new_project("x", alternative_label="Site")
    window.navigate(2)
    screen = window.screens[2]
    assert screen._stack.currentIndex() == 1
    assert "Ajouter : site" == screen.add_button.text()
    screen.add_alternative("Alger")
    screen.add_alternative("Oran")
    assert screen._stack.currentIndex() == 0
    assert screen.table.rowCount() == 2
    assert screen._next.isEnabled()
    screen.table.item(0, 1).setText("Annaba")
    assert service.project.alternative("A1").name == "Annaba"
    screen.table.item(0, 4).setCheckState(Qt.CheckState.Unchecked)
    assert not service.project.alternative("A1").active
    screen.refresh()
    screen.filter.buttons["inactive"].click()
    screen.filter.selected.emit("inactive")
    assert screen.table.rowCount() == 1
    screen.filter.buttons["all"].click()
    screen.filter.selected.emit("all")
    screen.search.setText("ora")
    assert screen.table.rowCount() == 1
    screen.search.setText("")
    screen.table.setCurrentCell(1, 1)
    monkeypatch.setattr(ConfirmDialog, "exec", lambda _self: 0)
    screen.remove_selected()
    assert len(service.project.alternatives) == 2
    monkeypatch.setattr(ConfirmDialog, "exec", lambda _self: 1)
    screen.remove_selected()
    assert len(service.project.alternatives) == 1


def test_alternatives_duplicate_copies_values(window: MainWindow) -> None:
    window.service.new_from_template("laptop")
    window.navigate(2)
    screen = window.screens[2]
    screen.table.setCurrentCell(0, 1)
    screen.duplicate_selected()
    project = window.service.project
    assert project.alternatives[-1].name.endswith("(copie)")
    assert project.cell(project.alternatives[-1].id, "C1") == 185000


def test_alternatives_data_column_reports_problems(window: MainWindow) -> None:
    window.service.new_from_template("laptop")
    window.service.set_cell("A1", "C1", None)
    window.service.set_cell("A2", "C1", "abc")
    window.navigate(2)
    table = window.screens[2].table
    assert table.item(0, 3).text() == "1 valeur manquante"
    assert table.item(1, 3).text() == "1 valeur non numérique"
    assert table.item(2, 3).text() == "6 / 6 valeurs"


def test_criteria_table_edits(window: MainWindow) -> None:
    service = window.service
    service.new_project("x")
    service.add_alternative("a")
    window.navigate(3)
    screen = window.screens[3]
    criterion = screen.add_criterion("Note", unit="pts")
    window.refresh_all()
    screen.table.item(0, 2).setText("kg")
    assert service.project.criterion(criterion.id).unit == "kg"
    screen.table.item(0, 5).setText("0")
    assert service.project.criterion(criterion.id).lower_bound == 0
    window.refresh_all()
    toggle = screen.findChild(Segmented, f"sense-{criterion.id}")
    toggle.selected.emit("min")
    assert service.project.criterion(criterion.id).direction is Direction.MINIMIZE


def test_criteria_invalid_bounds_show_a_message(window: MainWindow) -> None:
    service = window.service
    service.new_project("x")
    window.navigate(3)
    screen = window.screens[3]
    screen.add_criterion("Note", lower_bound=5)
    window.refresh_all()
    screen.table.item(0, 6).setText("1")
    assert window._toast.isVisible()
    assert service.project.criteria[0].upper_bound is None


def test_qualitative_scale_dialog(window: MainWindow, qtbot, monkeypatch) -> None:
    dialog = ScaleDialog(window.context, None)
    qtbot.addWidget(dialog)
    dialog._validate()
    assert "au moins 2" in dialog.error.text()
    dialog.table.setItem(0, 0, QTableWidgetItem("Bas"))
    dialog._validate()
    assert "Ligne 1" in dialog.error.text()
    dialog.table.setItem(0, 1, QTableWidgetItem("1"))
    dialog.table.setItem(1, 0, QTableWidgetItem("Haut"))
    dialog.table.setItem(1, 1, QTableWidgetItem("2,5"))
    dialog._validate()
    assert dialog.scale.value_of("Haut") == 2.5


def test_equalize_and_weight_spin(window: MainWindow) -> None:
    service = window.service
    service.new_from_template("laptop")
    window.navigate(3)
    screen = window.screens[3]
    screen._equalize()
    assert service.project.active_weight_set.weights["C1"] == pytest.approx(1 / 6)
    window.refresh_all()
    spin = screen.findChild(QDoubleSpinBox, "weight-C1")
    spin.setValue(0.5)
    spin.editingFinished.emit()
    assert service.project.active_weight_set.weights["C1"] == 0.5


def test_ahp_tab_applies_weights(window: MainWindow) -> None:
    service = window.service
    service.new_from_template("laptop")
    window.navigate(3)
    screen = window.screens[3]
    screen.tabs.setCurrentIndex(1)
    editor = screen.pairwise
    assert editor.rowCount() == 6
    editor.item(0, 1).setText("3")
    assert editor.item(1, 0).text() == "1/3"
    assert screen.apply_ahp_button.isEnabled()
    screen.apply_ahp()
    active = service.project.active_weight_set
    assert active.method.value == "ahp"
    assert active.consistency_ratio is not None
    assert active.total == pytest.approx(1)
    assert screen.tabs.currentIndex() == 0


def test_ahp_tab_flags_inconsistency(window: MainWindow) -> None:
    service = window.service
    service.new_project("x")
    for name in "abc":
        service.add_criterion(name, direction=Direction.MAXIMIZE)
    window.navigate(3)
    screen = window.screens[3]
    screen.tabs.setCurrentIndex(1)
    screen.pairwise.item(0, 1).setText("9")
    screen.pairwise.item(1, 2).setText("9")
    screen.pairwise.item(0, 2).setText("1/9")
    assert screen.cr_badge.text() == "Incohérent"
    assert screen.cr_pairs.text().startswith("Revoyez")
    screen._reset_ahp()
    assert screen.cr_badge.text() == "Cohérent"


def test_entropy_and_roc_tabs(window: MainWindow) -> None:
    service = window.service
    service.new_from_template("laptop")
    window.navigate(3)
    screen = window.screens[3]
    screen.tabs.setCurrentIndex(2)
    screen._apply_entropy()
    assert service.project.active_weight_set.method.value == "entropy"
    screen.tabs.setCurrentIndex(2)
    screen._apply_roc()
    active = service.project.active_weight_set
    assert active.method.value == "roc"
    assert active.weights["C1"] > active.weights["C6"]


def test_matrix_paste_from_a_spreadsheet(qtbot, window: MainWindow) -> None:
    service = window.service
    service.new_from_template("laptop")
    window.navigate(4)
    grid = window.screens[4].grid
    QGuiApplication.clipboard().setText("1\t2\n3\t4\n")
    grid.setCurrentCell(0, 0)
    grid.paste()
    assert service.project.cell("A1", "C1") == "1"
    assert service.project.cell("A2", "C2") == "4"
    service.undo()
    assert service.project.cell("A1", "C1") == 185000


def test_matrix_marks_error_cells_and_statistics(qtbot, window: MainWindow) -> None:
    from decidia.ui.widgets.matrix_grid import STATE_ROLE

    service = window.service
    service.new_from_template("laptop")
    service.set_cell("A1", "C1", "abc")
    window.navigate(4)
    grid = window.screens[4].grid
    assert grid.item(0, 0).data(STATE_ROLE) == "error"
    assert grid.item(1, 0).data(STATE_ROLE) is None
    statistics_row = len(service.project.active_alternatives)
    assert grid.item(statistics_row, 2).text() == "8"


def test_matrix_fix_button_normalizes(window: MainWindow) -> None:
    service = window.service
    service.new_from_template("laptop")
    service.set_weight("C1", 0.5)
    window.navigate(4)
    screen = window.screens[4]
    assert not screen.fix_button.isHidden()
    screen._fix()
    assert service.project.active_weight_set.total == pytest.approx(1)


def test_methods_screen_is_built_from_the_registry(window: MainWindow) -> None:
    window.service.new_from_template("laptop")
    window.navigate(5)
    screen = window.screens[5]
    assert list(screen.cards) == list(window.service.registry.keys)
    screen.cards["ahp"].check.setChecked(False)
    assert screen.selected() == ["saw", "topsis", "electre", "promethee"]
    assert screen.run_button.text() == "Lancer la sélection (4)"


def test_method_settings_are_saved(window: MainWindow) -> None:
    service = window.service
    service.new_from_template("laptop")
    window.navigate(5)
    screen = window.screens[5]
    card = screen.cards["saw"]
    card.normalization.setCurrentIndex(card.normalization.findData(NormalizationTechnique.MAX))
    assert service.config_for("saw").normalization is NormalizationTechnique.MAX
    electre = screen.cards["electre"]
    electre.controls["c"].setValue(0.6)
    electre.controls["c"].editingFinished.emit()
    assert service.config_for("electre").params["c"] == 0.6


def test_promethee_settings_per_criterion(window: MainWindow) -> None:
    service = window.service
    service.new_from_template("laptop")
    window.navigate(5)
    card = window.screens[5].cards["promethee"]
    combo, q, p, _s = card.criteria_rows["C1"]
    q.setText("100")
    p.setText("5000")
    q.editingFinished.emit()
    combo.setCurrentIndex(combo.findData(PreferenceKind.LINEAR))
    saved = service.config_for("promethee").params["criteria"]["C1"]
    assert saved == {"function": "linear", "q": 100.0, "p": 5000.0}
    assert not service.validation.by_code("E16")
    q.setText("9000")
    q.editingFinished.emit()
    assert service.validation.by_code("E16")


def test_ahp_complete_mode_through_the_dialog(qtbot, window: MainWindow, monkeypatch) -> None:
    from decidia.ui.screens.methods import ComparisonsDialog

    service = window.service
    service.new_from_template("laptop")
    window.navigate(5)
    card = window.screens[5].cards["ahp"]
    card.controls["mode"].setCurrentIndex(1)
    assert service.config_for("ahp").params["mode"] == "complete"

    def fake_exec(dialog: ComparisonsDialog) -> int:
        dialog.editor.item(0, 1).setText("5")
        dialog._finish()
        return 1

    monkeypatch.setattr(ComparisonsDialog, "exec", fake_exec)
    card._edit_comparisons()
    assert "C1" in service.config_for("ahp").params["alternative_matrices"]
    assert "ahp" in service.run_methods(["ahp"])


def test_run_failure_is_displayed(qtbot, window: MainWindow) -> None:
    service = window.service
    service.new_from_template("laptop")
    window.navigate(5)
    service.set_cell("A1", "C1", 0)
    screen = window.screens[5]
    screen.cards["ahp"].check.setChecked(True)
    screen.run_methods(["ahp"])
    qtbot.waitUntil(lambda: not window.context.is_busy, timeout=10000)
    qtbot.waitUntil(window._toast.isVisible, timeout=3000)
    assert "impossible" in window._toast_title.text()
    assert window.current_step == 5


def test_results_copy_and_tabs(qtbot, window: MainWindow) -> None:
    window.service.new_from_template("laptop")
    window.service.run_methods()
    window.navigate(6)
    screen = window.screens[6]
    screen.copy_table()
    assert "\t" in QGuiApplication.clipboard().text()
    screen.tabs.setCurrentIndex(4)
    assert "Indices" in screen.table_choice.itemText(0)


def test_analysis_aggregations_and_sweeps(qtbot, window: MainWindow, monkeypatch) -> None:
    window.service.new_from_template("laptop")
    window.service.run_methods()
    window.navigate(7)
    screen = window.screens[7]
    for key in ("mean_rank", "majority", "mean_score", "borda"):
        screen._choose_aggregation(key)
        assert screen.global_table.rowCount() == 5
    screen.tabs.setCurrentIndex(1)
    screen._run_sweep()
    assert screen.sweep_table.rowCount() >= 2
    screen.sweep_choice.setCurrentIndex(1)
    screen._run_sweep()
    assert screen.sweep_table.rowCount() == 11


def test_scenarios_through_the_screen(qtbot, window: MainWindow, monkeypatch) -> None:
    window.service.new_from_template("laptop")
    window.service.run_methods()
    window.navigate(7)
    screen = window.screens[7]
    screen.tabs.setCurrentIndex(1)

    def fake_exec(dialog: TextDialog) -> int:
        dialog.input.setText("Prudence")
        return 1

    monkeypatch.setattr(TextDialog, "exec", fake_exec)
    screen._save_scenario()
    assert [item.name for item in window.service.project.weight_sets][-1] == "Prudence"


def test_monte_carlo_can_be_cancelled(qtbot, window: MainWindow) -> None:
    window.service.new_from_template("laptop")
    window.service.run_methods()
    window.navigate(7)
    screen = window.screens[7]
    screen.tabs.setCurrentIndex(2)
    screen.simulations.setValue(100000)
    screen.run_simulation()
    screen._cancel_simulation()
    qtbot.waitUntil(lambda: not window.context.is_busy, timeout=30000)
    qtbot.waitUntil(screen.run_simulation_button.isEnabled, timeout=3000)
    assert window.service.monte_carlo is None


def test_finished_workers_are_released_only_after_their_thread_stopped(
    qtbot, window: MainWindow
) -> None:
    done: list[int] = []
    worker = window.context.run_in_background(lambda _worker: 1, done.append, done.append)
    qtbot.waitUntil(lambda: not window.context.is_busy, timeout=5000)
    assert done == [1]
    assert worker.isFinished()


def test_closing_during_a_simulation_stops_it(qtbot, window: MainWindow) -> None:
    window.service.new_from_template("laptop")
    window.service.run_methods()
    window.navigate(7)
    screen = window.screens[7]
    screen.tabs.setCurrentIndex(2)
    screen.simulations.setValue(100000)
    screen.run_simulation()
    window.context.shutdown()
    assert all(item.isFinished() for item in window.context._workers)


def test_report_sections_and_exports(qtbot, window: MainWindow, tmp_path: Path) -> None:
    window.service.new_from_template("laptop")
    window.service.run_methods()
    window.service.recommend()
    window.navigate(8)
    screen = window.screens[8]
    assert screen.pdf_button.isEnabled()
    assert screen.tile_name.text() == window.service.recommendation.alternative_name
    assert screen.levels[window.service.recommendation.confidence].property("state") == "progress"
    pdf = tmp_path / "r.pdf"
    screen.sections[next(iter(screen.sections))].setChecked(False)
    screen.export_pdf(str(pdf))
    assert pdf.exists()


def test_uncertainty_screen_criteria(qtbot, window: MainWindow) -> None:
    service = window.service
    service.new_from_template("incertitude")
    window.navigate(9)
    screen = window.screens[9]
    assert screen.payoffs.rowCount() == 6
    screen.evaluate()
    assert screen.results_area.count() >= 6
    screen.payoffs.item(4, 0).setText("0,9")
    assert service.validation.by_code("E14")
    screen.evaluate()
    banner = screen.results_area.itemAt(0).widget()
    assert isinstance(banner, Banner)
    assert any("probabilités" in item.text() for item in banner.findChildren(QLabel))


def test_uncertainty_alpha_and_matrix_creation(qtbot, window: MainWindow, monkeypatch) -> None:
    service = window.service
    service.new_from_template("laptop")
    window.navigate(9)
    screen = window.screens[9]
    screen.create_matrix()
    window.refresh_all()
    assert service.project.payoff_matrix.state_names == ["État 1", "État 2"]

    def fake_exec(dialog: TextDialog) -> int:
        dialog.input.setText("Crise")
        return 1

    monkeypatch.setattr(TextDialog, "exec", fake_exec)
    screen.add_state()
    assert service.project.payoff_matrix.state_names[-1] == "Crise"
    window.refresh_all()
    screen.payoffs.item(0, 0).setText("12,5")
    assert service.project.payoff_matrix.values[0][0] == 12.5
    screen.alpha.setValue(80)
    screen._save_alpha()
    assert service.hurwicz_alpha() == 0.8


def test_uncertainty_screen_tree_editor(qtbot, window: MainWindow) -> None:
    service = window.service
    service.new_from_template("laptop")
    window.navigate(9)
    screen = window.screens[9]
    screen.tabs.setCurrentIndex(1)
    screen.add_node(NodeKind.DECISION)
    window.refresh_all()
    assert service.project.decision_tree.root.kind is NodeKind.DECISION
    screen.add_node(NodeKind.TERMINAL)
    window.refresh_all()
    screen.solve()
    assert screen.tree_message.count() == 1
    terminal = screen.nodes.topLevelItem(0).child(0)
    screen.nodes.setCurrentItem(terminal)
    assert screen.node_probability.text() == ""
    screen.node_payoff.setText("7")
    screen.save_node()
    window.refresh_all()
    screen.solve()
    assert "7" in screen.tree_value.text()
    screen.nodes.setCurrentItem(screen.nodes.topLevelItem(0).child(0))
    screen.remove_node()
    assert service.project.decision_tree.root.children == []


def test_branch_probability_is_edited_as_text(qtbot, window: MainWindow) -> None:
    service = window.service
    service.new_from_template("incertitude")
    window.navigate(9)
    screen = window.screens[9]
    screen.tabs.setCurrentIndex(1)
    leaf = screen.nodes.topLevelItem(0).child(0).child(0)
    screen.nodes.setCurrentItem(leaf)
    assert screen.node_probability.text() == "0,6"
    screen.node_probability.setText("0,5")
    screen.save_node()
    assert service.validation.by_code("E17")


def test_template_tree_is_solved_and_drawn(qtbot, window: MainWindow) -> None:
    service = window.service
    service.new_from_template("incertitude")
    window.navigate(9)
    screen = window.screens[9]
    screen.tabs.setCurrentIndex(1)
    screen.solve()
    # Tassili : 0,6 × 42 + 0,4 × 12 = 30. Numidia : 0,6 × 60 − 0,4 × 14 = 30,4.
    assert service.tree_solution.value == pytest.approx(30.4)
    assert service.tree_solution.decisions["N1"] == "N3"
    assert len(screen.canvas.scene().items()) > 5


def test_text_helpers() -> None:
    assert plural("Fournisseur") == "Fournisseurs"
    assert plural("Prix") == "Prix"
    assert pluralize(1, "erreur") == "1 erreur"
    assert pluralize(3, "erreur") == "3 erreurs"
    assert parse_french("1 234,5") == 1234.5
    assert parse_french("") is None
    assert parse_french("abc") is None


def test_pairwise_text_helpers() -> None:
    assert judgement_text(1 / 3) == "1/3"
    assert judgement_text(3) == "3"
    assert judgement_text(0.123) == "0,123"
    assert parse_judgement("1/3") == pytest.approx(1 / 3)
    assert parse_judgement("1/0") is None
    assert parse_judgement("2,5") == 2.5


def test_theme_selector_uses_icons_with_tooltips(qtbot, window: MainWindow) -> None:
    buttons = window.top_bar.theme.buttons
    assert all(not item.text() and not item.icon().isNull() for item in buttons.values())
    assert buttons["light"].property("iconName") == "sun"
    assert buttons["dark"].property("iconName") == "moon"
    assert buttons["light"].toolTip() == "Thème clair"
    assert buttons["dark"].toolTip() == "Thème sombre"


def test_theme_selector_follows_the_active_theme(qtbot, window: MainWindow) -> None:
    manager = window.theme_manager
    initial = manager.theme
    other = "dark" if initial == "light" else "light"
    buttons = window.top_bar.theme.buttons
    manager.apply(other)
    assert buttons[other].isChecked()
    assert not buttons[initial].isChecked()
    assert buttons[other].property("iconColor") == "color.text.primary"
    assert buttons[initial].property("iconColor") == "color.text.muted"
    manager.apply(initial)
    assert buttons[initial].isChecked()
