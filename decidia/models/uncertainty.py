"""Données des décisions sous incertitude et sous risque, sans aucun calcul."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from decidia.models._fields import (
    as_list,
    as_mapping,
    is_number,
    optional_number,
    optional_str,
    require_str,
)
from decidia.models.errors import ModelError, SchemaError


class PayoffKind(Enum):
    """Nature des valeurs d'une matrice : gains ou coûts."""

    GAIN = "gain"
    COST = "cost"


class NodeKind(Enum):
    """Type d'un nœud d'arbre de décision."""

    DECISION = "decision"
    CHANCE = "chance"
    TERMINAL = "terminal"


@dataclass(slots=True)
class PayoffMatrix:
    """Matrice alternatives × états de la nature, avec probabilités facultatives."""

    alternative_ids: list[str]
    state_names: list[str]
    values: list[list[float | None]]
    kind: PayoffKind = PayoffKind.GAIN
    probabilities: list[float] | None = None

    def __post_init__(self) -> None:
        if len(self.values) != len(self.alternative_ids):
            raise ModelError("La matrice des gains n'a pas le bon nombre de lignes.")
        if any(len(row) != len(self.state_names) for row in self.values):
            raise ModelError("La matrice des gains n'a pas le bon nombre de colonnes.")
        if self.probabilities is not None and len(self.probabilities) != len(self.state_names):
            raise ModelError("Il faut une probabilité par état de la nature.")

    def remove_alternative(self, alternative_id: str) -> None:
        """Retire la ligne d'une alternative, si elle en a une."""
        if alternative_id in self.alternative_ids:
            index = self.alternative_ids.index(alternative_id)
            del self.alternative_ids[index]
            del self.values[index]

    def to_dict(self) -> dict[str, Any]:
        """Renvoie la forme JSON de la matrice."""
        return {
            "alternatives": list(self.alternative_ids),
            "states": list(self.state_names),
            "values": [list(row) for row in self.values],
            "kind": self.kind.value,
            "probabilities": list(self.probabilities) if self.probabilities is not None else None,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> PayoffMatrix:
        """Reconstruit une matrice depuis sa forme JSON."""
        rows = [list(as_list(row, "Ligne de gains")) for row in as_list(data["values"], "Gains")]
        for row in rows:
            if not all(value is None or is_number(value) for value in row):
                raise SchemaError("Les gains doivent être des nombres.")
        probabilities = data.get("probabilities")
        if probabilities is not None:
            probabilities = as_list(probabilities, "Probabilités")
            if not all(is_number(value) for value in probabilities):
                raise SchemaError("Les probabilités doivent être des nombres.")
        return cls(
            alternative_ids=list(as_list(data["alternatives"], "Alternatives des gains")),
            state_names=list(as_list(data["states"], "États de la nature")),
            values=rows,
            kind=PayoffKind(data.get("kind", PayoffKind.GAIN.value)),
            probabilities=probabilities,
        )


@dataclass(slots=True)
class Node:
    """Nœud d'arbre.

    ``payoff`` concerne un nœud terminal. ``probability`` est celle de la
    branche qui mène à ce nœud depuis un parent de hasard.
    """

    id: str
    kind: NodeKind
    label: str = ""
    payoff: float | None = None
    probability: float | None = None
    children: list[Node] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Renvoie la forme JSON du sous-arbre."""
        return {
            "id": self.id,
            "kind": self.kind.value,
            "label": self.label,
            "payoff": self.payoff,
            "probability": self.probability,
            "children": [child.to_dict() for child in self.children],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Node:
        """Reconstruit un sous-arbre depuis sa forme JSON."""
        children = as_list(data.get("children", []), "Branches d'un nœud")
        return cls(
            id=require_str(data, "id"),
            kind=NodeKind(data["kind"]),
            label=optional_str(data, "label"),
            payoff=optional_number(data, "payoff"),
            probability=optional_number(data, "probability"),
            children=[cls.from_dict(as_mapping(child, "Nœud")) for child in children],
        )


@dataclass(slots=True)
class DecisionTree:
    """Arbre de décision ; ``root`` vaut ``None`` tant qu'il est vide."""

    root: Node | None = None

    def nodes(self) -> Iterator[Node]:
        """Parcourt les nœuds en profondeur, racine d'abord."""
        pending = [self.root] if self.root is not None else []
        while pending:
            node = pending.pop()
            yield node
            pending.extend(reversed(node.children))

    def to_dict(self) -> dict[str, Any]:
        """Renvoie la forme JSON de l'arbre."""
        return {"root": self.root.to_dict() if self.root is not None else None}

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DecisionTree:
        """Reconstruit un arbre depuis sa forme JSON."""
        root = data.get("root")
        tree = cls(Node.from_dict(as_mapping(root, "Racine")) if root is not None else None)
        ids = [node.id for node in tree.nodes()]
        if len(set(ids)) != len(ids):
            raise SchemaError("Deux nœuds de l'arbre portent le même identifiant.")
        return tree
