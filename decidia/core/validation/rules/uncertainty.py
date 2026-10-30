"""Règles sur les données d'incertitude et de risque : E14 et E17."""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator
from typing import Final

from decidia.core.validation.formatting import format_fixed, format_total
from decidia.core.validation.issue import Severity, ValidationIssue
from decidia.core.validation.rules.base import ValidationRule
from decidia.models import DecisionProject, Node, NodeKind

TOTAL_TOLERANCE: Final = 1e-6


class ProbabilityRule(ValidationRule):
    """E14 : probabilité négative ou somme différente de 1."""

    code = "E14"
    severity = Severity.BLOCKING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        matrix = project.payoff_matrix
        if matrix is None or matrix.probabilities is None:
            return
        for state, probability in zip(matrix.state_names, matrix.probabilities, strict=True):
            if probability < 0:
                yield self.issue(
                    f'La probabilité de l\'état "{state}" est négative : '
                    f"{format_fixed(probability)}."
                )
        total = math.fsum(matrix.probabilities)
        if abs(total - 1) > TOTAL_TOLERANCE:
            yield self.issue(f"La somme des probabilités vaut {format_total(total)}.")


class DecisionTreeRule(ValidationRule):
    """E17 : arbre incomplet (branche sans gain, probabilités d'un nœud ≠ 1)."""

    code = "E17"
    severity = Severity.BLOCKING

    def check(self, project: DecisionProject) -> Iterable[ValidationIssue]:
        tree = project.decision_tree
        if tree is None:
            return
        if tree.root is None:
            yield self.issue("L'arbre de décision est vide.")
            return
        for node in tree.nodes():
            yield from self._check_node(node)

    def _check_node(self, node: Node) -> Iterator[ValidationIssue]:
        name = node.label or node.id
        if node.kind is NodeKind.TERMINAL:
            if node.payoff is None:
                yield self.issue(f'La branche "{name}" n\'a pas de gain.', node_id=node.id)
            return
        if not node.children:
            yield self.issue(f'Le nœud "{name}" n\'a aucune branche.', node_id=node.id)
        elif node.kind is NodeKind.CHANCE:
            yield from self._check_chance_node(node, name)

    def _check_chance_node(self, node: Node, name: str) -> Iterator[ValidationIssue]:
        probabilities = [child.probability for child in node.children]
        if None in probabilities:
            yield self.issue(f'Le nœud "{name}" a une branche sans probabilité.', node_id=node.id)
            return
        if any(probability < 0 for probability in probabilities):
            yield self.issue(f'Le nœud "{name}" a une probabilité négative.', node_id=node.id)
            return
        total = math.fsum(probabilities)
        if abs(total - 1) > TOTAL_TOLERANCE:
            yield self.issue(
                f'Le nœud "{name}" a des probabilités de somme {format_total(total)}.',
                node_id=node.id,
            )
