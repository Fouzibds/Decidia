"""Résolution d'un arbre de décision par induction arrière (section 7.8)."""

from __future__ import annotations

from dataclasses import dataclass

from decidia.core.errors import ComputationError
from decidia.models import DecisionTree, Node, NodeKind


@dataclass(frozen=True, slots=True)
class TreeSolution:
    """Valeur de chaque nœud, branches choisies et nœuds du chemin optimal.

    Le chemin garde toutes les branches d'un nœud de hasard, puisque c'est le
    sort et non le décideur qui les départage.
    """

    value: float
    node_values: dict[str, float]
    decisions: dict[str, str]
    optimal_nodes: tuple[str, ...]


class TreeSolver:
    """Évalue un arbre complet (E17) des feuilles vers la racine."""

    def solve(self, tree: DecisionTree) -> TreeSolution:
        """Renvoie la solution de l'arbre."""
        if tree.root is None:
            raise ComputationError("L'arbre de décision est vide.")
        values: dict[str, float] = {}
        decisions: dict[str, str] = {}
        self._evaluate(tree.root, values, decisions)
        path = self._optimal_nodes(tree.root, decisions)
        return TreeSolution(values[tree.root.id], values, decisions, tuple(path))

    def _evaluate(
        self,
        node: Node,
        values: dict[str, float],
        decisions: dict[str, str],
    ) -> float:
        if node.kind is NodeKind.TERMINAL:
            if node.payoff is None:
                raise ComputationError(f"La branche {node.id} n'a pas de gain.")
            result = node.payoff
        elif not node.children:
            raise ComputationError(f"Le nœud {node.id} n'a aucune branche.")
        else:
            branches = [self._evaluate(child, values, decisions) for child in node.children]
            if node.kind is NodeKind.CHANCE:
                result = self._expectation(node, branches)
            else:
                best = max(range(len(branches)), key=branches.__getitem__)
                decisions[node.id] = node.children[best].id
                result = branches[best]
        values[node.id] = result
        return result

    @staticmethod
    def _expectation(node: Node, branches: list[float]) -> float:
        total = 0.0
        for child, value in zip(node.children, branches, strict=True):
            if child.probability is None:
                raise ComputationError(f"Une branche du nœud {node.id} n'a pas de probabilité.")
            total += child.probability * value
        return total

    def _optimal_nodes(self, node: Node, decisions: dict[str, str]) -> list[str]:
        path = [node.id]
        for child in node.children:
            if node.kind is not NodeKind.DECISION or decisions[node.id] == child.id:
                path.extend(self._optimal_nodes(child, decisions))
        return path
