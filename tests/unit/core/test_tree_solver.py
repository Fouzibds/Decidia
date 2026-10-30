"""Arbre de décision : induction arrière, exemple calculé à la main."""

from __future__ import annotations

import pytest

from decidia.core.errors import ComputationError
from decidia.core.uncertainty import TreeSolver
from decidia.models import DecisionTree, Node, NodeKind


def _leaf(node_id: str, payoff: float | None, probability: float | None = None) -> Node:
    return Node(node_id, NodeKind.TERMINAL, node_id, payoff, probability)


def _tree() -> DecisionTree:
    # Lancer : 0,6 × 100 + 0,4 × (−50) = 40. Renoncer : 10. Décision : lancer, valeur 40.
    market = Node(
        "market",
        NodeKind.CHANCE,
        "Marché",
        children=[_leaf("up", 100, 0.6), _leaf("down", -50, 0.4)],
    )
    return DecisionTree(
        Node("root", NodeKind.DECISION, "Choix", children=[market, _leaf("stop", 10)])
    )


def test_backward_induction_by_hand() -> None:
    solution = TreeSolver().solve(_tree())
    assert solution.value == pytest.approx(40)
    assert solution.node_values["market"] == pytest.approx(40)
    assert solution.node_values["stop"] == 10
    assert solution.decisions == {"root": "market"}


def test_optimal_path_keeps_every_chance_branch() -> None:
    assert TreeSolver().solve(_tree()).optimal_nodes == ("root", "market", "up", "down")


def test_nested_decisions_by_hand() -> None:
    # Hasard (0,5/0,5) vers deux décisions : max(4, 8) = 8 et max(2, 0) = 2 ; espérance 5.
    tree = DecisionTree(
        Node(
            "root",
            NodeKind.CHANCE,
            children=[
                Node(
                    "d1",
                    NodeKind.DECISION,
                    probability=0.5,
                    children=[_leaf("a", 4), _leaf("b", 8)],
                ),
                Node(
                    "d2",
                    NodeKind.DECISION,
                    probability=0.5,
                    children=[_leaf("c", 2), _leaf("d", 0)],
                ),
            ],
        )
    )
    solution = TreeSolver().solve(tree)
    assert solution.value == pytest.approx(5)
    assert solution.decisions == {"d1": "b", "d2": "c"}
    assert solution.optimal_nodes == ("root", "d1", "b", "d2", "c")


def test_single_terminal_node() -> None:
    assert TreeSolver().solve(DecisionTree(_leaf("end", 7))).value == 7


def test_zero_probability_branch_counts_for_nothing() -> None:
    tree = DecisionTree(
        Node(
            "root",
            NodeKind.CHANCE,
            children=[_leaf("a", 100, 0.0), _leaf("b", 3, 1.0)],
        )
    )
    assert TreeSolver().solve(tree).value == 3


@pytest.mark.parametrize(
    "tree",
    [
        DecisionTree(),
        DecisionTree(_leaf("end", None)),
        DecisionTree(Node("root", NodeKind.DECISION)),
        DecisionTree(Node("root", NodeKind.CHANCE, children=[_leaf("a", 1)])),
    ],
)
def test_incomplete_trees_are_refused(tree: DecisionTree) -> None:
    with pytest.raises(ComputationError):
        TreeSolver().solve(tree)
