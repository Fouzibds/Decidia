from __future__ import annotations

import numpy as np
import pytest

from decidia.models import (
    CellValueError,
    DecisionProject,
    DecisionTree,
    Direction,
    MethodConfig,
    ModelError,
    PairwiseMatrix,
    PayoffMatrix,
    SchemaError,
)


def test_ids_are_generated_in_sequence() -> None:
    project = DecisionProject()
    assert [project.add_alternative(name).id for name in "ab"] == ["A1", "A2"]
    assert [project.add_criterion(name).id for name in "ab"] == ["C1", "C2"]


def test_ids_stay_unique_after_a_removal() -> None:
    project = DecisionProject()
    for name in "abc":
        project.add_alternative(name)
    project.remove_alternative("A1")
    assert project.add_alternative("d").id == "A4"


def test_adding_an_alternative_adds_an_empty_row(project: DecisionProject) -> None:
    alternative = project.add_alternative("F3")
    assert project.matrix.alternative_ids == ("A1", "A2", "A3")
    assert project.cell(alternative.id, "C1") is None


def test_removing_an_alternative_removes_its_row(project: DecisionProject) -> None:
    project.remove_alternative("A1")
    assert project.matrix.alternative_ids == ("A2",)
    assert [item.id for item in project.alternatives] == ["A2"]


def test_removing_an_alternative_removes_its_payoff_row(project: DecisionProject) -> None:
    project.set_payoff_matrix(PayoffMatrix(["A1", "A2"], ["Forte"], [[1.0], [2.0]]))
    project.remove_alternative("A1")
    assert project.payoff_matrix.alternative_ids == ["A2"]
    assert project.payoff_matrix.values == [[2.0]]


def test_adding_a_criterion_gives_it_weight_zero_in_every_set(project: DecisionProject) -> None:
    scenario = project.add_weight_set("Scénario")
    criterion = project.add_criterion("Service")
    assert project.active_weight_set.weights[criterion.id] == 0
    assert scenario.weights[criterion.id] == 0
    assert project.matrix.criterion_ids == ("C1", "C2", "C3")


def test_removing_a_criterion_removes_its_weight_in_every_set(project: DecisionProject) -> None:
    scenario = project.add_weight_set("Scénario")
    project.remove_criterion("C1")
    assert set(project.active_weight_set.weights) == {"C2"}
    assert set(scenario.weights) == {"C2"}
    assert project.matrix.criterion_ids == ("C2",)


def test_updates_replace_instances_and_keep_ids(project: DecisionProject) -> None:
    updated = project.update_alternative("A1", name="Nouveau", active=False)
    assert updated.name == "Nouveau"
    assert project.alternative("A1") is updated
    assert project.active_alternatives == (project.alternative("A2"),)

    criterion = project.update_criterion("C2", direction=Direction.MINIMIZE)
    assert project.criterion("C2") is criterion
    assert criterion.direction is Direction.MINIMIZE


def test_ids_cannot_be_changed(project: DecisionProject) -> None:
    with pytest.raises(ModelError):
        project.update_alternative("A1", id="A9")
    with pytest.raises(ModelError):
        project.update_criterion("C1", id="C9")


@pytest.mark.parametrize(
    "call",
    [
        lambda p: p.alternative("A9"),
        lambda p: p.criterion("C9"),
        lambda p: p.remove_alternative("A9"),
        lambda p: p.remove_criterion("C9"),
        lambda p: p.set_active_weight_set("W9"),
        lambda p: p.remove_weight_set("W9"),
    ],
)
def test_unknown_ids_are_refused(project: DecisionProject, call) -> None:
    with pytest.raises(ModelError):
        call(project)


def test_numeric_matrix_skips_inactive_alternatives(project: DecisionProject) -> None:
    project.update_alternative("A1", active=False)
    project.set_cell("A1", "C1", None)
    np.testing.assert_array_equal(project.numeric_matrix(), [[120, 4]])


def test_numeric_matrix_refuses_missing_values(project: DecisionProject) -> None:
    project.set_cell("A1", "C1", None)
    with pytest.raises(CellValueError):
        project.numeric_matrix()


def test_project_starts_with_one_active_weight_set() -> None:
    project = DecisionProject()
    assert len(project.weight_sets) == 1
    assert project.active_weight_set is project.weight_sets[0]


def test_scenarios_copy_the_active_set_and_can_become_active(project: DecisionProject) -> None:
    scenario = project.add_weight_set("Scénario")
    assert scenario.id == "W2"
    assert dict(scenario.weights) == dict(project.active_weight_set.weights)
    project.set_active_weight_set("W2")
    project.set_weight("C1", 0.1)
    assert project.active_weight_set.weights["C1"] == 0.1
    assert project.weight_sets[0].weights["C1"] == 0.6


def test_active_weight_set_cannot_be_removed(project: DecisionProject) -> None:
    project.add_weight_set("Scénario")
    with pytest.raises(ModelError):
        project.remove_weight_set("W1")
    project.remove_weight_set("W2")
    assert len(project.weight_sets) == 1


def test_normalize_active_weights(project: DecisionProject) -> None:
    project.set_weight("C1", 3)
    project.set_weight("C2", 1)
    project.normalize_active_weights()
    assert dict(project.active_weight_set.weights) == {"C1": 0.75, "C2": 0.25}
    assert project.active_weight_set is project.weight_sets[0]


def test_method_config_is_unique_per_method(project: DecisionProject) -> None:
    project.set_method_config(MethodConfig("hurwicz", params={"alpha": 0.2}))
    project.set_method_config(MethodConfig("hurwicz", params={"alpha": 0.8}))
    assert [item.params["alpha"] for item in project.method_configs] == [0.8]
    project.remove_method_config("hurwicz")
    assert project.method_configs == ()


def test_payoff_matrix_must_cite_known_alternatives(project: DecisionProject) -> None:
    with pytest.raises(ModelError):
        project.set_payoff_matrix(PayoffMatrix(["A9"], ["Forte"], [[1.0]]))


def test_metadata_and_modification_date(project: DecisionProject) -> None:
    before = project.modified_at
    project.update_metadata(name="Autre", decision_maker="Équipe", alternative_label="Projet")
    project.update_metadata(description="Note")
    assert (project.name, project.decision_maker) == ("Autre", "Équipe")
    assert (project.alternative_label, project.description) == ("Projet", "Note")
    assert project.modified_at >= before
    assert project.created_at <= project.modified_at


def test_equality_and_repr(project: DecisionProject) -> None:
    clone = DecisionProject.from_dict(project.to_dict())
    assert clone == project
    assert clone != "autre chose"
    clone.set_cell("A1", "C1", 1)
    assert clone != project
    assert "alternatives=2" in repr(project)


def test_round_trip_with_every_part(project: DecisionProject) -> None:
    matrix = PairwiseMatrix(["C1", "C2"])
    matrix.set("C1", "C2", 3)
    project.active_weight_set.set_ahp(matrix, 0.02)
    project.add_weight_set("Scénario")
    project.set_method_config(MethodConfig("hurwicz", params={"alpha": 0.5}))
    project.set_payoff_matrix(PayoffMatrix(["A1"], ["Forte"], [[None]], probabilities=[1.0]))
    project.set_decision_tree(DecisionTree())
    assert DecisionProject.from_dict(project.to_dict()) == project


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda d: d["alternatives"].append(dict(d["alternatives"][0])), "double"),
        (lambda d: d["criteria"].append(dict(d["criteria"][0])), "double"),
        (lambda d: d["matrix"]["alternatives"].reverse(), "lignes"),
        (lambda d: d["matrix"]["criteria"].reverse(), "colonnes"),
        (lambda d: d["weight_sets"][0]["weights"].pop("C1"), "couvre"),
        (lambda d: d.update(active_weight_set="W9"), "actif"),
        (lambda d: d.update(id=5), "id"),
    ],
)
def test_from_dict_refuses_inconsistent_documents(
    project: DecisionProject, mutate, message: str
) -> None:
    data = project.to_dict()
    mutate(data)
    with pytest.raises((SchemaError, ValueError), match=message):
        DecisionProject.from_dict(data)


def test_from_dict_refuses_unknown_payoff_alternative(project: DecisionProject) -> None:
    data = project.to_dict()
    data["payoff_matrix"] = PayoffMatrix(["A9"], ["Forte"], [[1.0]]).to_dict()
    with pytest.raises(SchemaError, match="alternative inconnue"):
        DecisionProject.from_dict(data)
