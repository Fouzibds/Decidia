"""Façade ProjectService : édition, annulation, calcul et enchaînement des analyses."""

from __future__ import annotations

from pathlib import Path

import pytest

from decidia.core.analysis import Aggregation
from decidia.core.errors import ComputationError
from decidia.models import (
    DecisionProject,
    DecisionTree,
    Direction,
    MethodConfig,
    Node,
    NodeKind,
    NormalizationTechnique,
    PairwiseMatrix,
    PayoffMatrix,
    WeightingMethod,
)
from decidia.services import (
    NoProjectResults,
    ProjectFormatError,
    ProjectService,
    ServiceEvent,
    ValidationBlocked,
)


@pytest.fixture
def service(project: DecisionProject, tmp_path: Path) -> ProjectService:
    result = ProjectService()
    path = tmp_path / "base.moad.json"
    from decidia.services import ProjectRepository

    ProjectRepository().save(project, path)
    result.open_project(path)
    return result


def _three_alternatives(service: ProjectService) -> None:
    third = service.add_alternative("F3")
    service.set_cell(third.id, "C1", 110)
    service.set_cell(third.id, "C2", 5)


def test_starts_with_an_empty_project() -> None:
    service = ProjectService()
    assert service.project.alternatives == ()
    assert service.path is None
    assert not service.is_dirty


def test_new_project_replaces_the_current_one(service: ProjectService) -> None:
    project = service.new_project("Autre", alternative_label="Option")
    assert service.project is project
    assert project.alternative_label == "Option"
    assert not service.can_undo


def test_edits_notify_listeners(service: ProjectService) -> None:
    events: list[ServiceEvent] = []
    service.subscribe(events.append)
    service.set_cell("A1", "C1", 90)
    assert events == [ServiceEvent.DATA_CHANGED, ServiceEvent.VALIDATION_CHANGED]
    assert service.is_dirty


def test_project_change_is_announced(service: ProjectService) -> None:
    events: list[ServiceEvent] = []
    service.subscribe(events.append)
    service.new_project()
    assert ServiceEvent.PROJECT_CHANGED in events


def test_undo_and_redo(service: ProjectService) -> None:
    service.set_cell("A1", "C1", 90)
    service.set_cell("A1", "C1", 80)
    service.undo()
    assert service.project.cell("A1", "C1") == 90
    assert service.can_redo
    service.undo()
    assert service.project.cell("A1", "C1") == 100
    assert not service.can_undo
    service.redo()
    service.redo()
    assert service.project.cell("A1", "C1") == 80
    assert not service.can_redo


def test_undo_with_nothing_to_undo_is_harmless(service: ProjectService) -> None:
    service.undo()
    service.redo()
    assert service.project.cell("A1", "C1") == 100


def test_a_new_edit_clears_redo(service: ProjectService) -> None:
    service.set_cell("A1", "C1", 90)
    service.undo()
    service.set_cell("A1", "C2", 2)
    assert not service.can_redo


def test_undo_restores_structure_and_weights(service: ProjectService) -> None:
    before = service.project.to_dict()
    service.remove_criterion("C1")
    service.undo()
    after = service.project.to_dict()
    before.pop("modified_at"), after.pop("modified_at")
    assert after == before


def test_failed_edit_stays_out_of_the_undo_stack(service: ProjectService) -> None:
    with pytest.raises(ValueError):
        service.update_alternative("A9", name="x")
    assert not service.can_undo
    assert not service.is_dirty


def test_save_and_reopen(service: ProjectService, tmp_path: Path) -> None:
    service.set_cell("A1", "C1", 90)
    path = service.save_project(tmp_path / "copie")
    assert path.name == "copie.moad.json"
    assert service.path == path
    assert not service.is_dirty
    other = ProjectService()
    other.open_project(path)
    assert other.project.cell("A1", "C1") == 90


def test_save_without_path_needs_one() -> None:
    with pytest.raises(ValueError):
        ProjectService().save_project()


def test_save_uses_the_current_file(service: ProjectService) -> None:
    service.set_cell("A1", "C1", 90)
    assert service.save_project() == service.path


def test_open_invalid_file_keeps_the_current_project(
    service: ProjectService, tmp_path: Path
) -> None:
    path = tmp_path / "bad.moad.json"
    path.write_text("oups", encoding="utf-8")
    current = service.project
    with pytest.raises(ProjectFormatError):
        service.open_project(path)
    assert service.project is current


def test_autosave_only_writes_changes(service: ProjectService, tmp_path: Path) -> None:
    target = tmp_path / "secours.moad.json"
    assert service.autosave(target) is None
    service.set_cell("A1", "C1", 90)
    assert service.autosave(target) == target
    assert service.is_dirty
    assert service.path != target


def test_validation_is_refreshed_after_each_edit(service: ProjectService) -> None:
    assert not service.validation.has_blocking
    service.set_cell("A1", "C1", None)
    assert service.validation.has_blocking


def test_e02_fix_through_the_service(service: ProjectService) -> None:
    service.set_weight("C1", 0.7)
    assert service.validation.by_code("E02")
    service.normalize_weights()
    assert not service.validation.by_code("E02")


def test_set_weights_is_one_undo_step(service: ProjectService) -> None:
    service.set_weights({"C1": 0.5, "C2": 0.5})
    service.undo()
    assert service.project.active_weight_set.weights["C1"] == 0.6


def test_set_cells_is_one_undo_step(service: ProjectService) -> None:
    service.set_cells([("A1", "C1", 1), ("A2", "C1", 2)])
    service.undo()
    assert service.project.cell("A1", "C1") == 100
    assert service.project.cell("A2", "C1") == 120


def test_run_all_methods(service: ProjectService) -> None:
    _three_alternatives(service)
    results = service.run_methods()
    assert list(results) == ["saw", "topsis", "ahp", "electre", "promethee"]
    assert service.comparison.ranks.shape == (3, 5)


def test_run_refuses_blocking_errors(service: ProjectService) -> None:
    service.set_cell("A1", "C1", None)
    with pytest.raises(ValidationBlocked) as caught:
        service.run_methods()
    assert caught.value.issues[0].code == "E03"
    assert service.results == {}


def test_run_validates_the_default_normalization_of_each_method(service: ProjectService) -> None:
    service.set_cell("A1", "C1", 0)
    with pytest.raises(ValidationBlocked) as caught:
        service.run_methods(["ahp"])
    assert caught.value.issues[0].code == "E09"
    assert "saw" in service.run_methods(["saw"])


def test_a_method_problem_does_not_block_other_methods(service: ProjectService) -> None:
    service.set_method_config(MethodConfig("electre", params={"c": 2}))
    assert "saw" in service.run_methods(["saw"])
    with pytest.raises(ValidationBlocked):
        service.run_methods(["electre"])


def test_results_are_invalidated_by_an_edit(service: ProjectService) -> None:
    service.run_methods()
    events: list[ServiceEvent] = []
    service.subscribe(events.append)
    service.set_cell("A1", "C1", 90)
    assert service.results == {}
    assert ServiceEvent.RESULTS_CHANGED in events


def test_config_for_prefers_the_saved_config(service: ProjectService) -> None:
    assert service.config_for("saw").normalization is NormalizationTechnique.MIN_MAX
    service.set_method_config(MethodConfig("saw", NormalizationTechnique.MAX))
    assert service.config_for("saw").normalization is NormalizationTechnique.MAX


def test_suggestions(service: ProjectService) -> None:
    assert service.suggestions()


def test_analyses_need_results(service: ProjectService) -> None:
    with pytest.raises(NoProjectResults):
        service.sensitivity("C1")
    with pytest.raises(NoProjectResults):
        service.recommend()


def test_full_analysis_chain(service: ProjectService) -> None:
    _three_alternatives(service)
    service.run_methods()
    sweep = service.sensitivity("C1")
    assert sweep.ranks.shape == (101, 3)
    result = service.recommend()
    assert service.monte_carlo is not None
    assert service.monte_carlo.simulations == 1000
    assert result.alternative_id in {item.id for item in service.project.alternatives}
    assert result.justification.startswith("Recommandation : Fournisseur ")


def test_recommendation_uses_the_chosen_aggregation(service: ProjectService) -> None:
    _three_alternatives(service)
    service.run_methods()
    service.aggregation = Aggregation.MEAN_RANK
    assert service.recommend() is service.recommendation
    assert service.bundle().aggregation is Aggregation.MEAN_RANK


def test_monte_carlo_is_reproducible_through_the_service(service: ProjectService) -> None:
    _three_alternatives(service)
    service.run_methods()
    first = service.run_monte_carlo(200).stability
    assert service.run_monte_carlo(200).stability == first


def test_apply_ahp_weights(service: ProjectService) -> None:
    matrix = PairwiseMatrix(["C1", "C2"])
    matrix.set("C1", "C2", 3)
    result = service.apply_ahp_weights(matrix)
    active = service.project.active_weight_set
    assert active.method is WeightingMethod.AHP
    assert active.weights["C1"] == pytest.approx(0.75)
    assert active.consistency_ratio == 0
    assert result.lambda_max == pytest.approx(2)


def test_apply_entropy_weights(service: ProjectService) -> None:
    service.apply_entropy_weights()
    active = service.project.active_weight_set
    assert active.method is WeightingMethod.ENTROPY
    assert active.total == pytest.approx(1)


def test_apply_roc_weights(service: ProjectService) -> None:
    service.apply_roc_weights({"C1": 2, "C2": 1})
    active = service.project.active_weight_set
    assert active.method is WeightingMethod.ROC
    assert active.weights["C2"] == pytest.approx(0.75)


def test_computed_weights_can_be_undone(service: ProjectService) -> None:
    service.apply_roc_weights({"C1": 2, "C2": 1})
    service.undo()
    assert service.project.active_weight_set.method is WeightingMethod.DIRECT


def test_scenarios(service: ProjectService) -> None:
    # Min-max : C1 = (1 ; 0 ; 0,5), C2 = (0 ; 0,5 ; 1).
    # Poids (0,9 ; 0,1) : S = 0,9 ; 0,05 ; 0,55. Poids (0,1 ; 0,9) : S = 0,1 ; 0,45 ; 0,95.
    _three_alternatives(service)
    service.set_weights({"C1": 0.9, "C2": 0.1})
    scenario = service.add_scenario("Qualité d'abord")
    service.activate_scenario(scenario.id)
    service.set_weights({"C1": 0.1, "C2": 0.9})
    outcomes = service.compare_scenarios(["saw"])
    assert [item.name for item in outcomes] == ["Poids principaux", "Qualité d'abord"]
    assert outcomes[0].winner == "F1"
    assert outcomes[1].winner == "F3"
    service.activate_scenario("W1")
    service.remove_scenario(scenario.id)
    assert len(service.project.weight_sets) == 1


def test_scenarios_with_unusable_weights_are_skipped(service: ProjectService) -> None:
    scenario = service.add_scenario("Vide")
    service.activate_scenario(scenario.id)
    service.set_weights({"C1": 0, "C2": 0})
    assert len(service.compare_scenarios(["saw"])) == 1


def _payoffs() -> PayoffMatrix:
    return PayoffMatrix(
        ["A1", "A2"],
        ["Forte", "Faible"],
        [[100.0, -20.0], [40.0, 30.0]],
        probabilities=[0.5, 0.5],
    )


def test_uncertainty(service: ProjectService) -> None:
    service.set_payoff_matrix(_payoffs())
    report = service.evaluate_uncertainty()
    assert [item.criterion for item in report.criteria] == [
        "wald",
        "maximax",
        "laplace",
        "hurwicz",
        "savage",
    ]
    assert report.expected.values == pytest.approx((40, 35))
    # E[meilleur par état] = 0,5 × 100 + 0,5 × 30 = 65 ; meilleure espérance = 40.
    assert report.perfect_information == pytest.approx(25)
    assert service.uncertainty is report


def test_uncertainty_without_probabilities(service: ProjectService) -> None:
    matrix = _payoffs()
    matrix.probabilities = None
    service.set_payoff_matrix(matrix)
    report = service.evaluate_uncertainty()
    assert report.expected is None
    assert report.perfect_information is None


def test_hurwicz_alpha_comes_from_the_config(service: ProjectService) -> None:
    assert service.hurwicz_alpha() == 0.5
    service.set_method_config(MethodConfig("hurwicz", params={"alpha": 0.8}))
    assert service.hurwicz_alpha() == 0.8


def test_uncertainty_refuses_bad_data(service: ProjectService) -> None:
    with pytest.raises(ComputationError):
        service.evaluate_uncertainty()
    matrix = _payoffs()
    matrix.probabilities = [0.5, 0.4]
    service.set_payoff_matrix(matrix)
    with pytest.raises(ValidationBlocked):
        service.evaluate_uncertainty()


def test_uncertainty_ignores_problems_of_the_decision_matrix(service: ProjectService) -> None:
    service.set_payoff_matrix(_payoffs())
    service.set_cell("A1", "C1", None)
    assert service.evaluate_uncertainty().expected is not None


def test_tree(service: ProjectService) -> None:
    with pytest.raises(ComputationError):
        service.solve_tree()
    leaf = Node("N2", NodeKind.TERMINAL, "Fin", payoff=5.0)
    service.set_decision_tree(DecisionTree(Node("N1", NodeKind.DECISION, children=[leaf])))
    assert service.solve_tree().value == 5


def test_incomplete_tree_is_refused(service: ProjectService) -> None:
    service.set_decision_tree(DecisionTree())
    with pytest.raises(ValidationBlocked):
        service.solve_tree()


def test_metadata_and_criteria_edits(service: ProjectService) -> None:
    service.update_metadata(name="Nouveau")
    criterion = service.add_criterion("Service", direction=Direction.MAXIMIZE)
    service.update_criterion(criterion.id, unit="pts")
    assert service.project.name == "Nouveau"
    assert service.project.criterion(criterion.id).unit == "pts"
    service.update_alternative("A1", active=False)
    service.remove_alternative("A2")
    assert len(service.project.alternatives) == 1
