from __future__ import annotations

import pytest

from decidia.models import (
    ModelError,
    PairwiseMatrix,
    SchemaError,
    WeightingMethod,
    WeightSet,
)


def _matrix() -> PairwiseMatrix:
    matrix = PairwiseMatrix(["C1", "C2", "C3"])
    matrix.set("C1", "C2", 3)
    return matrix


def test_pairwise_reciprocal_and_defaults() -> None:
    matrix = _matrix()
    assert matrix.get("C1", "C1") == 1
    assert matrix.get("C1", "C2") == 3
    assert matrix.get("C2", "C1") == pytest.approx(1 / 3)
    assert matrix.get("C2", "C3") == 1
    assert matrix.get("C3", "C2") == 1


def test_pairwise_only_upper_half_is_entered() -> None:
    with pytest.raises(ModelError):
        _matrix().set("C2", "C1", 3)
    with pytest.raises(ModelError):
        _matrix().set("C1", "C1", 3)


def test_pairwise_keeps_out_of_scale_values_for_the_validator() -> None:
    matrix = _matrix()
    matrix.set("C1", "C2", 12)
    assert matrix.get("C1", "C2") == 12
    matrix.set("C1", "C2", 0)
    with pytest.raises(ModelError):
        matrix.get("C2", "C1")


def test_pairwise_rejects_non_finite_and_unknown() -> None:
    with pytest.raises(ModelError):
        _matrix().set("C1", "C2", float("inf"))
    with pytest.raises(ModelError):
        _matrix().get("C1", "C9")
    with pytest.raises(ModelError):
        PairwiseMatrix(["C1", "C1"])
    with pytest.raises(ModelError):
        _matrix().add_criterion("C1")


def test_pairwise_judgements_cover_the_upper_half() -> None:
    assert _matrix().judgements() == (("C1", "C2", 3.0), ("C1", "C3", 1.0), ("C2", "C3", 1.0))


def test_pairwise_criteria_changes_keep_other_judgements() -> None:
    matrix = _matrix()
    matrix.set("C2", "C3", 5)
    matrix.remove_criterion("C1")
    assert matrix.judgements() == (("C2", "C3", 5.0),)
    matrix.add_criterion("C4")
    assert matrix.get("C2", "C4") == 1


def test_pairwise_round_trip() -> None:
    matrix = _matrix()
    assert PairwiseMatrix.from_dict(matrix.to_dict()).to_dict() == matrix.to_dict()


def test_pairwise_from_dict_rejects_missing_value() -> None:
    data = {"criteria": ["C1", "C2"], "judgements": [{"row": "C1", "column": "C2"}]}
    with pytest.raises(SchemaError):
        PairwiseMatrix.from_dict(data)


def test_weights_are_read_only_from_outside() -> None:
    weight_set = WeightSet("W1", "Base", {"C1": 1})
    with pytest.raises(TypeError):
        weight_set.weights["C1"] = 2  # type: ignore[index]


def test_set_weight() -> None:
    weight_set = WeightSet("W1", "Base", {"C1": 1})
    weight_set.set_weight("C1", -0.5)
    assert weight_set.weights["C1"] == -0.5
    with pytest.raises(ModelError):
        weight_set.set_weight("C9", 1)
    with pytest.raises(ModelError):
        weight_set.set_weight("C1", float("nan"))


def test_normalized_returns_a_copy() -> None:
    weight_set = WeightSet("W1", "Base", {"C1": 1, "C2": 3})
    result = weight_set.normalized()
    assert dict(result.weights) == {"C1": 0.25, "C2": 0.75}
    assert weight_set.total == 4
    assert (result.id, result.name) == ("W1", "Base")


@pytest.mark.parametrize("weights", [{"C1": 0, "C2": 0}, {"C1": 2, "C2": -1}])
def test_normalized_refuses_meaningless_totals(weights: dict[str, float]) -> None:
    with pytest.raises(ModelError):
        WeightSet("W1", "Base", weights).normalized()


def test_add_and_remove_criterion() -> None:
    weight_set = WeightSet("W1", "Base", {"C1": 1})
    weight_set.add_criterion("C2")
    assert weight_set.weights["C2"] == 0
    weight_set.remove_criterion("C1")
    assert set(weight_set.weights) == {"C2"}
    with pytest.raises(ModelError):
        weight_set.add_criterion("C2")
    with pytest.raises(ModelError):
        weight_set.remove_criterion("C1")


def test_set_ahp_switches_method() -> None:
    weight_set = WeightSet("W1", "Base", {"C1": 0.5, "C2": 0.3, "C3": 0.2})
    weight_set.set_ahp(_matrix(), 0.05)
    assert weight_set.method is WeightingMethod.AHP
    assert weight_set.consistency_ratio == 0.05


def test_set_ahp_refuses_other_criteria_or_bad_ratio() -> None:
    weight_set = WeightSet("W1", "Base", {"C1": 1})
    with pytest.raises(ModelError):
        weight_set.set_ahp(_matrix(), 0.05)
    with pytest.raises(ModelError):
        weight_set.set_ahp(PairwiseMatrix(["C1"]), float("nan"))


@pytest.mark.parametrize("change", ["add", "remove"])
def test_criterion_change_invalidates_known_consistency(change: str) -> None:
    weight_set = WeightSet("W1", "Base", {"C1": 0.5, "C2": 0.3, "C3": 0.2})
    weight_set.set_ahp(_matrix(), 0.05)
    if change == "add":
        weight_set.add_criterion("C4")
        assert "C4" in weight_set.ahp_matrix.criterion_ids
    else:
        weight_set.remove_criterion("C3")
        assert "C3" not in weight_set.ahp_matrix.criterion_ids
    assert weight_set.consistency_ratio is None


def test_copy_is_independent() -> None:
    weight_set = WeightSet("W1", "Base", {"C1": 0.5, "C2": 0.3, "C3": 0.2})
    weight_set.set_ahp(_matrix(), 0.05)
    duplicate = weight_set.copy("W2", "Scénario")
    duplicate.set_weight("C1", 0.9)
    duplicate.ahp_matrix.set("C1", "C2", 7)
    assert weight_set.weights["C1"] == 0.5
    assert weight_set.ahp_matrix.get("C1", "C2") == 3
    assert duplicate.consistency_ratio == 0.05


def test_round_trip_keeps_method_and_ahp_data() -> None:
    weight_set = WeightSet("W1", "Base", {"C1": 0.5, "C2": 0.3, "C3": 0.2})
    weight_set.set_ahp(_matrix(), 0.05)
    assert WeightSet.from_dict(weight_set.to_dict()).to_dict() == weight_set.to_dict()

    entropy = WeightSet("W2", "Objectif", {"C1": 1}, WeightingMethod.ENTROPY)
    assert WeightSet.from_dict(entropy.to_dict()).method is WeightingMethod.ENTROPY


def test_from_dict_rejects_non_numeric_weight() -> None:
    data = WeightSet("W1", "Base", {"C1": 1}).to_dict()
    data["weights"]["C1"] = "un"
    with pytest.raises(SchemaError):
        WeightSet.from_dict(data)
