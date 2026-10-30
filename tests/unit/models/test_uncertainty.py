from __future__ import annotations

import pytest

from decidia.models import (
    DecisionTree,
    MethodConfig,
    ModelError,
    Node,
    NodeKind,
    NormalizationTechnique,
    PayoffKind,
    PayoffMatrix,
    SchemaError,
)


@pytest.mark.parametrize(
    "arguments",
    [
        (["A1"], ["E1"], []),
        (["A1"], ["E1"], [[1.0, 2.0]]),
        (["A1"], ["E1"], [[1.0]], PayoffKind.GAIN, [0.5, 0.5]),
    ],
)
def test_payoff_shape_is_checked(arguments: tuple) -> None:
    with pytest.raises(ModelError):
        PayoffMatrix(*arguments)


def test_payoff_round_trip() -> None:
    matrix = PayoffMatrix(["A1"], ["E1", "E2"], [[1.0, None]], PayoffKind.COST, [0.4, 0.6])
    assert PayoffMatrix.from_dict(matrix.to_dict()) == matrix


def test_remove_unknown_alternative_changes_nothing() -> None:
    matrix = PayoffMatrix(["A1"], ["E1"], [[1.0]])
    matrix.remove_alternative("A9")
    assert matrix.alternative_ids == ["A1"]


@pytest.mark.parametrize(
    "change",
    [
        {"values": [["x"]]},
        {"probabilities": ["x"]},
        {"probabilities": [0.5, 0.5]},
    ],
)
def test_payoff_from_dict_rejects_bad_content(change: dict) -> None:
    data = {**PayoffMatrix(["A1"], ["E1"], [[1.0]]).to_dict(), **change}
    with pytest.raises(ModelError):
        PayoffMatrix.from_dict(data)


def _tree() -> DecisionTree:
    return DecisionTree(
        Node(
            "N1",
            NodeKind.DECISION,
            "Choix",
            children=[
                Node(
                    "N2",
                    NodeKind.CHANCE,
                    "Marché",
                    children=[
                        Node("N3", NodeKind.TERMINAL, "Haut", payoff=10, probability=0.5),
                        Node("N4", NodeKind.TERMINAL, "Bas", payoff=-2, probability=0.5),
                    ],
                ),
                Node("N5", NodeKind.TERMINAL, "Renoncer", payoff=0),
            ],
        )
    )


def test_tree_walks_depth_first() -> None:
    assert [node.id for node in _tree().nodes()] == ["N1", "N2", "N3", "N4", "N5"]
    assert list(DecisionTree().nodes()) == []


def test_tree_round_trip() -> None:
    assert DecisionTree.from_dict(_tree().to_dict()) == _tree()
    assert DecisionTree.from_dict(DecisionTree().to_dict()) == DecisionTree()


def test_tree_from_dict_rejects_duplicate_ids() -> None:
    data = _tree().to_dict()
    data["root"]["children"][1]["id"] = "N2"
    with pytest.raises(SchemaError):
        DecisionTree.from_dict(data)


def test_method_config_round_trip_keeps_unknown_params() -> None:
    config = MethodConfig(
        "promethee",
        NormalizationTechnique.MIN_MAX,
        {"q": 1, "p": 2, "preference": "linear"},
    )
    assert MethodConfig.from_dict(config.to_dict()) == config
    assert MethodConfig.from_dict(MethodConfig("saw").to_dict()) == MethodConfig("saw")


def test_method_config_from_dict_rejects_bad_params() -> None:
    with pytest.raises(SchemaError):
        MethodConfig.from_dict({"method": "saw", "params": []})
