"""Scénario de démonstration de la section 12.1, joué sur les vrais écrans (jeux A, B et C).

Chaque jeu est saisi de bout en bout à partir d'un projet vide, sans aucun code propre au domaine.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import load_workbook
from PySide6.QtCore import Qt

from decidia.core.analysis import Aggregation
from decidia.models import CriterionKind, DecisionProject
from decidia.models.results import ConfidenceLevel
from decidia.services import TemplateService
from decidia.ui.dialogs import NormalizeDialog
from decidia.ui.main_window import MainWindow

DATASETS = ["fournisseur", "laptop", "projet"]


def _source(key: str) -> DecisionProject:
    return TemplateService().instantiate(key)


def _wait_idle(qtbot, window: MainWindow) -> None:
    qtbot.waitUntil(lambda: not window.context.is_busy, timeout=60000)


def _create_project(qtbot, window: MainWindow, source: DecisionProject) -> None:
    """Étape 1 : le décideur crée le projet."""
    home = window.screens[0]
    qtbot.mouseClick(home.new_button, Qt.MouseButton.LeftButton)
    assert window.current_step == 1
    screen = window.screens[1]
    screen.name.setText(source.name)
    screen.description.setPlainText(source.description)
    screen.decision_maker.setText(source.decision_maker)
    screen.alternative_label.setText(source.alternative_label)
    screen._save()
    assert window.service.project.name == source.name
    qtbot.mouseClick(screen._next, Qt.MouseButton.LeftButton)
    assert window.current_step == 2


def _add_alternatives(qtbot, window: MainWindow, source: DecisionProject) -> None:
    """Étape 2 : il ajoute les alternatives."""
    screen = window.screens[2]
    for item in source.alternatives:
        screen.add_alternative(item.name)
    assert len(window.service.project.alternatives) == len(source.alternatives)
    assert screen.header.title.text().startswith(source.alternative_label)
    qtbot.mouseClick(screen._next, Qt.MouseButton.LeftButton)
    assert window.current_step == 3


def _add_criteria(qtbot, window: MainWindow, source: DecisionProject) -> None:
    """Étape 3 : il ajoute les critères et indique pour chacun max ou min."""
    screen = window.screens[3]
    for item in source.criteria:
        screen.add_criterion(
            item.name,
            unit=item.unit,
            direction=item.direction,
            kind=item.kind,
            scale=item.scale,
            lower_bound=item.lower_bound,
            upper_bound=item.upper_bound,
        )
    window.refresh_all()
    assert screen.table.rowCount() == len(source.criteria)
    assert not window.service.validation.by_code("E08")


def _enter_data(window: MainWindow, source: DecisionProject) -> None:
    """Étape 4 : il saisit les données ; une valeur manquante est signalée, puis corrigée."""
    service = window.service
    criteria = list(service.project.criteria)
    alternatives = list(service.project.alternatives)
    held_back = (alternatives[1].id, criteria[0].id)
    for target, original in zip(alternatives, source.alternatives, strict=True):
        for criterion, reference in zip(criteria, source.criteria, strict=True):
            if (target.id, criterion.id) != held_back:
                service.set_cell(target.id, criterion.id, source.cell(original.id, reference.id))
    window.navigate(3)
    assert window.tracker.statuses()[4].badge == 1


def _correct_missing_value(window: MainWindow, source: DecisionProject) -> None:
    service = window.service
    screen = window.screens[4]
    screen.refresh()
    issue = service.validation.by_code("E03")[0]
    assert issue.message.startswith(f"Valeur manquante : {source.alternative_label} ")
    assert screen.issues.count() >= 1
    assert not screen._next.isEnabled()
    screen._go_to_issue(screen.issues.item(0))
    assert screen.grid.currentRow() == 1
    assert screen.grid.currentColumn() == 0
    value = source.cell(source.alternatives[1].id, source.criteria[0].id)
    screen.grid.item(1, 0).setText(str(value))
    assert not service.validation.by_code("E03")


def _set_weights(
    window: MainWindow,
    source: DecisionProject,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Étape 5 : la somme vaut 1,10 ; le système propose de normaliser."""
    service = window.service
    reference = [source.active_weight_set.weights[item.id] for item in source.criteria]
    weights = dict(zip((item.id for item in service.project.criteria), reference, strict=True))
    first = next(iter(weights))
    weights[first] += 0.10
    service.set_weights(weights)
    window.navigate(3)
    assert "1,10" in service.validation.by_code("E02")[0].message
    screen = window.screens[3]
    assert not screen._next.isEnabled()
    monkeypatch.setattr(NormalizeDialog, "exec", lambda _self: 1)
    screen.normalize_weights()
    assert not service.validation.by_code("E02")
    assert service.project.active_weight_set.total == pytest.approx(1)
    window.refresh_all()
    assert screen._next.isEnabled()


def _run_methods(qtbot, window: MainWindow) -> None:
    """Étape 6 : il lance SAW, TOPSIS, AHP, ELECTRE et PROMETHEE II."""
    window.navigate(4)
    assert window.screens[4]._next.isEnabled()
    window.navigate(5)
    assert window.current_step == 5
    screen = window.screens[5]
    qtbot.mouseClick(screen.run_all_button, Qt.MouseButton.LeftButton)
    _wait_idle(qtbot, window)
    qtbot.waitUntil(lambda: window.current_step == 6, timeout=10000)
    assert list(window.service.results) == ["saw", "topsis", "ahp", "electre", "promethee"]
    results = window.screens[6]
    assert results.tabs.count() == 5
    for index in range(results.tabs.count()):
        results.tabs.setCurrentIndex(index)
        assert results.table_choice.count() > 0


def _compare(window: MainWindow) -> None:
    """Étape 7 : il compare les résultats et obtient le classement global (Borda)."""
    window.navigate(7)
    screen = window.screens[7]
    assert window.service.aggregation is Aggregation.BORDA
    alternatives = len(window.service.comparison.alternative_ids)
    assert screen.ranks_table.rowCount() == alternatives
    assert screen.ranks_table.columnCount() == 5
    assert screen.global_table.item(0, 0).text() == "1"
    assert screen.spearman_table.item(0, 0).text() == "—"


def _robustness(qtbot, window: MainWindow) -> None:
    """Étape 8 : sensibilité sur le 1er poids, puis simulation de Monte-Carlo."""
    screen = window.screens[7]
    screen.tabs.setCurrentIndex(1)
    assert screen.criterion.count() == len(window.service.project.criteria)
    assert screen.curve.figure is not None
    screen.slider.setValue(90)
    assert "arrive en tête" in screen.preview.text()
    qtbot.mouseClick(screen.thresholds_button, Qt.MouseButton.LeftButton)
    assert screen.thresholds_table.rowCount() == len(window.service.thresholds)
    screen.tabs.setCurrentIndex(2)
    qtbot.mouseClick(screen.run_simulation_button, Qt.MouseButton.LeftButton)
    _wait_idle(qtbot, window)
    qtbot.waitUntil(lambda: window.service.monte_carlo is not None, timeout=30000)
    assert window.service.monte_carlo.simulations == 1000
    qtbot.waitUntil(lambda: screen.stability_value.text().endswith("%"), timeout=5000)


def _recommend(qtbot, window: MainWindow) -> None:
    """Étape 9 : le système affiche la recommandation et son niveau de confiance."""
    window.navigate(8)
    _wait_idle(qtbot, window)
    qtbot.waitUntil(lambda: window.service.recommendation is not None, timeout=30000)
    screen = window.screens[8]
    window.refresh_all()
    recommendation = window.service.recommendation
    assert recommendation.confidence in ConfidenceLevel
    assert screen.justification.text() == recommendation.justification
    label = window.service.project.alternative_label
    assert recommendation.justification.startswith(f"Recommandation : {label} ")


def _export(window: MainWindow, folder: Path) -> None:
    """Étape 10 : il exporte le rapport PDF et le classeur Excel."""
    screen = window.screens[8]
    pdf = folder / "rapport.pdf"
    excel = folder / "resultats.xlsx"
    screen.export_pdf(str(pdf))
    screen._exports.export_excel(excel, window.service.bundle())
    assert pdf.read_bytes().startswith(b"%PDF")
    assert "PROMETHEE II" in load_workbook(excel).sheetnames
    assert len(screen.export_images(str(folder / "images"))) >= 7


@pytest.mark.parametrize("dataset", DATASETS)
def test_demonstration_scenario(
    qtbot,
    window: MainWindow,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    dataset: str,
) -> None:
    source = _source(dataset)
    _create_project(qtbot, window, source)
    _add_alternatives(qtbot, window, source)
    _add_criteria(qtbot, window, source)
    _enter_data(window, source)
    _set_weights(window, source, monkeypatch)
    window.navigate(4)
    _correct_missing_value(window, source)
    _run_methods(qtbot, window)
    _compare(window)
    _robustness(qtbot, window)
    _recommend(qtbot, window)
    _export(window, tmp_path)


def test_qualitative_template_shows_labels(qtbot, window: MainWindow) -> None:
    window.service.new_from_template("fournisseur")
    window.navigate(4)
    grid = window.screens[4].grid
    column = next(
        index
        for index, item in enumerate(window.service.project.criteria)
        if item.kind is CriterionKind.QUALITATIVE
    )
    assert grid.item(0, column).text() == "Bon"


def test_switching_dataset_needs_no_restart(qtbot, window: MainWindow) -> None:
    window.service.new_from_template("fournisseur")
    window.service.run_methods()
    window.service.new_from_template("laptop")
    assert window.service.results == {}
    window.navigate(2)
    assert window.screens[2].header.title.text() == "Ordinateurs"
    window.service.run_methods()
    window.navigate(7)
    assert window.screens[7].ranks_table.rowCount() == 5
