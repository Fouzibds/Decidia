"""Projet de décision : point d'entrée unique du modèle."""

from __future__ import annotations

import re
import uuid
from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import datetime
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from decidia.models._fields import as_list, as_mapping, optional_str, require_str
from decidia.models.alternative import Alternative
from decidia.models.criterion import (
    CellValue,
    Criterion,
    CriterionKind,
    Direction,
    QualitativeScale,
)
from decidia.models.decision_matrix import DecisionMatrix
from decidia.models.errors import ModelError, SchemaError
from decidia.models.method_config import MethodConfig
from decidia.models.uncertainty import DecisionTree, PayoffMatrix
from decidia.models.weights import WeightSet

_DEFAULT_WEIGHT_SET_NAME: Final = "Poids principaux"


def _now() -> datetime:
    return datetime.now().astimezone()


def _next_id(prefix: str, existing: Iterable[str]) -> str:
    pattern = re.compile(re.escape(prefix) + r"(\d+)")
    numbers = [int(match[1]) for item in existing if (match := pattern.fullmatch(item))]
    return f"{prefix}{max(numbers, default=0) + 1}"


class DecisionProject:
    """Regroupe tout ce qui décrit un problème de décision.

    Toutes les modifications passent par cette classe : elle garde la matrice
    et les jeux de poids alignés sur les alternatives et les critères.
    """

    def __init__(
        self,
        name: str = "",
        description: str = "",
        decision_maker: str = "",
        alternative_label: str = "Alternative",
    ) -> None:
        now = _now()
        self._id = uuid.uuid4().hex
        self._name = name
        self._description = description
        self._decision_maker = decision_maker
        self._alternative_label = alternative_label
        self._created_at = now
        self._modified_at = now
        self._alternatives: list[Alternative] = []
        self._criteria: list[Criterion] = []
        self._matrix = DecisionMatrix()
        self._weight_sets = [WeightSet("W1", _DEFAULT_WEIGHT_SET_NAME, {})]
        self._active_weight_set_id = "W1"
        self._method_configs: list[MethodConfig] = []
        self._payoff_matrix: PayoffMatrix | None = None
        self._decision_tree: DecisionTree | None = None

    # Métadonnées

    @property
    def id(self) -> str:
        """Identifiant stable du projet."""
        return self._id

    @property
    def name(self) -> str:
        """Nom du problème."""
        return self._name

    @property
    def description(self) -> str:
        """Description libre."""
        return self._description

    @property
    def decision_maker(self) -> str:
        """Nom du décideur."""
        return self._decision_maker

    @property
    def alternative_label(self) -> str:
        """Mot affiché pour désigner une alternative dans ce projet."""
        return self._alternative_label

    @property
    def created_at(self) -> datetime:
        """Date de création."""
        return self._created_at

    @property
    def modified_at(self) -> datetime:
        """Date de la dernière modification."""
        return self._modified_at

    def update_metadata(
        self,
        name: str | None = None,
        description: str | None = None,
        decision_maker: str | None = None,
        alternative_label: str | None = None,
    ) -> None:
        """Modifie les métadonnées fournies."""
        if name is not None:
            self._name = name
        if description is not None:
            self._description = description
        if decision_maker is not None:
            self._decision_maker = decision_maker
        if alternative_label is not None:
            self._alternative_label = alternative_label
        self._touch()

    # Alternatives

    @property
    def alternatives(self) -> tuple[Alternative, ...]:
        """Toutes les alternatives, dans l'ordre."""
        return tuple(self._alternatives)

    @property
    def active_alternatives(self) -> tuple[Alternative, ...]:
        """Alternatives incluses dans les calculs."""
        return tuple(item for item in self._alternatives if item.active)

    def alternative(self, alternative_id: str) -> Alternative:
        """Renvoie une alternative par son identifiant."""
        return self._alternatives[self._alternative_index(alternative_id)]

    def add_alternative(
        self,
        name: str,
        description: str = "",
        active: bool = True,
    ) -> Alternative:
        """Ajoute une alternative et sa ligne vide dans la matrice."""
        new_id = _next_id("A", (item.id for item in self._alternatives))
        alternative = Alternative(new_id, name, description, active)
        self._alternatives.append(alternative)
        self._matrix.add_alternative(new_id)
        self._touch()
        return alternative

    def update_alternative(self, alternative_id: str, **changes: Any) -> Alternative:
        """Modifie les champs indiqués ; l'identifiant ne change jamais."""
        if "id" in changes:
            raise ModelError("L'identifiant d'une alternative ne change pas.")
        index = self._alternative_index(alternative_id)
        updated = replace(self._alternatives[index], **changes)
        self._alternatives[index] = updated
        self._touch()
        return updated

    def remove_alternative(self, alternative_id: str) -> None:
        """Supprime une alternative, sa ligne de matrice et sa ligne de gains."""
        del self._alternatives[self._alternative_index(alternative_id)]
        self._matrix.remove_alternative(alternative_id)
        if self._payoff_matrix is not None:
            self._payoff_matrix.remove_alternative(alternative_id)
        self._touch()

    # Critères

    @property
    def criteria(self) -> tuple[Criterion, ...]:
        """Tous les critères, dans l'ordre."""
        return tuple(self._criteria)

    def criterion(self, criterion_id: str) -> Criterion:
        """Renvoie un critère par son identifiant."""
        return self._criteria[self._criterion_index(criterion_id)]

    def add_criterion(
        self,
        name: str,
        unit: str = "",
        direction: Direction | None = None,
        kind: CriterionKind = CriterionKind.QUANTITATIVE,
        scale: QualitativeScale | None = None,
        lower_bound: float | None = None,
        upper_bound: float | None = None,
        description: str = "",
    ) -> Criterion:
        """Ajoute un critère, sa colonne vide et un poids 0 dans chaque jeu de poids."""
        new_id = _next_id("C", (item.id for item in self._criteria))
        criterion = Criterion(
            new_id, name, unit, direction, kind, scale, lower_bound, upper_bound, description
        )
        self._criteria.append(criterion)
        self._matrix.add_criterion(new_id)
        for weight_set in self._weight_sets:
            weight_set.add_criterion(new_id)
        self._touch()
        return criterion

    def update_criterion(self, criterion_id: str, **changes: Any) -> Criterion:
        """Modifie les champs indiqués ; l'identifiant ne change jamais."""
        if "id" in changes:
            raise ModelError("L'identifiant d'un critère ne change pas.")
        index = self._criterion_index(criterion_id)
        updated = replace(self._criteria[index], **changes)
        self._criteria[index] = updated
        self._touch()
        return updated

    def remove_criterion(self, criterion_id: str) -> None:
        """Supprime un critère, sa colonne et son poids dans tous les jeux de poids."""
        del self._criteria[self._criterion_index(criterion_id)]
        self._matrix.remove_criterion(criterion_id)
        for weight_set in self._weight_sets:
            weight_set.remove_criterion(criterion_id)
        self._method_configs = [
            config.without_criterion(criterion_id) for config in self._method_configs
        ]
        self._touch()

    # Matrice de décision

    @property
    def matrix(self) -> DecisionMatrix:
        """Matrice de décision ; la modifier passe par ``set_cell``."""
        return self._matrix

    def cell(self, alternative_id: str, criterion_id: str) -> CellValue:
        """Renvoie le contenu brut d'une cellule."""
        return self._matrix.get(alternative_id, criterion_id)

    def set_cell(self, alternative_id: str, criterion_id: str, value: object) -> None:
        """Enregistre une saisie, valide ou non."""
        self._matrix.set(alternative_id, criterion_id, value)
        self._touch()

    def numeric_matrix(self) -> NDArray[np.float64]:
        """Renvoie la matrice numérique des alternatives actives."""
        ids = [item.id for item in self.active_alternatives]
        return self._matrix.to_numeric(ids, self._criteria)

    # Jeux de poids

    @property
    def weight_sets(self) -> tuple[WeightSet, ...]:
        """Tous les jeux de poids, dont ceux des scénarios."""
        return tuple(self._weight_sets)

    @property
    def active_weight_set(self) -> WeightSet:
        """Jeu de poids utilisé par les calculs."""
        return self._weight_set(self._active_weight_set_id)

    def set_active_weight_set(self, weight_set_id: str) -> None:
        """Change le jeu de poids actif."""
        self._weight_set(weight_set_id)
        self._active_weight_set_id = weight_set_id
        self._touch()

    def add_weight_set(self, name: str) -> WeightSet:
        """Crée un jeu de poids en copiant le jeu actif."""
        new_id = _next_id("W", (item.id for item in self._weight_sets))
        weight_set = self.active_weight_set.copy(new_id, name)
        self._weight_sets.append(weight_set)
        self._touch()
        return weight_set

    def remove_weight_set(self, weight_set_id: str) -> None:
        """Supprime un jeu de poids, sauf le jeu actif."""
        if weight_set_id == self._active_weight_set_id:
            raise ModelError("Le jeu de poids actif ne peut pas être supprimé.")
        self._weight_sets.remove(self._weight_set(weight_set_id))
        self._touch()

    def set_weight(self, criterion_id: str, weight: float) -> None:
        """Modifie un poids du jeu actif."""
        self.active_weight_set.set_weight(criterion_id, weight)
        self._touch()

    def replace_active_weight_set(self, weight_set: WeightSet) -> None:
        """Remplace le contenu du jeu actif, à identifiant et critères identiques."""
        active = self.active_weight_set
        if weight_set.id != active.id or set(weight_set.weights) != set(active.weights):
            raise ModelError("Le jeu de remplacement ne correspond pas au jeu actif.")
        self._weight_sets[self._weight_sets.index(active)] = weight_set
        self._touch()

    def normalize_active_weights(self) -> None:
        """Ramène la somme du jeu actif à 1, à la demande de l'utilisateur."""
        active = self.active_weight_set
        self._weight_sets[self._weight_sets.index(active)] = active.normalized()
        self._touch()

    # Configurations de méthode

    @property
    def method_configs(self) -> tuple[MethodConfig, ...]:
        """Configurations enregistrées, une par méthode au plus."""
        return tuple(self._method_configs)

    def set_method_config(self, config: MethodConfig) -> None:
        """Ajoute une configuration, ou remplace celle de la même méthode."""
        self._method_configs = [
            item for item in self._method_configs if item.method != config.method
        ]
        self._method_configs.append(config)
        self._touch()

    def remove_method_config(self, method: str) -> None:
        """Retire la configuration d'une méthode, si elle existe."""
        self._method_configs = [item for item in self._method_configs if item.method != method]
        self._touch()

    # Incertitude et risque

    @property
    def payoff_matrix(self) -> PayoffMatrix | None:
        """Matrice des gains, si le projet en a une."""
        return self._payoff_matrix

    def set_payoff_matrix(self, matrix: PayoffMatrix | None) -> None:
        """Associe une matrice des gains portant sur des alternatives du projet."""
        if matrix is not None:
            known = {item.id for item in self._alternatives}
            if not set(matrix.alternative_ids) <= known:
                raise ModelError("La matrice des gains cite une alternative inconnue.")
        self._payoff_matrix = matrix
        self._touch()

    @property
    def decision_tree(self) -> DecisionTree | None:
        """Arbre de décision, si le projet en a un."""
        return self._decision_tree

    def set_decision_tree(self, tree: DecisionTree | None) -> None:
        """Associe un arbre de décision."""
        self._decision_tree = tree
        self._touch()

    # Sérialisation

    def to_dict(self) -> dict[str, Any]:
        """Renvoie la forme JSON du projet."""
        return {
            "id": self._id,
            "name": self._name,
            "description": self._description,
            "decision_maker": self._decision_maker,
            "alternative_label": self._alternative_label,
            "created_at": self._created_at.isoformat(),
            "modified_at": self._modified_at.isoformat(),
            "alternatives": [item.to_dict() for item in self._alternatives],
            "criteria": [item.to_dict() for item in self._criteria],
            "matrix": self._matrix.to_dict(),
            "weight_sets": [item.to_dict() for item in self._weight_sets],
            "active_weight_set": self._active_weight_set_id,
            "method_configs": [item.to_dict() for item in self._method_configs],
            "payoff_matrix": self._payoff_matrix.to_dict() if self._payoff_matrix else None,
            "decision_tree": self._decision_tree.to_dict() if self._decision_tree else None,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DecisionProject:
        """Reconstruit un projet et vérifie la cohérence de ses parties."""
        project = cls(
            name=require_str(data, "name"),
            description=optional_str(data, "description"),
            decision_maker=optional_str(data, "decision_maker"),
            alternative_label=require_str(data, "alternative_label"),
        )
        project._id = require_str(data, "id")
        project._created_at = datetime.fromisoformat(require_str(data, "created_at"))
        project._modified_at = datetime.fromisoformat(require_str(data, "modified_at"))
        project._alternatives = [
            Alternative.from_dict(as_mapping(item, "Alternative"))
            for item in as_list(data["alternatives"], "Alternatives")
        ]
        project._criteria = [
            Criterion.from_dict(as_mapping(item, "Critère"))
            for item in as_list(data["criteria"], "Critères")
        ]
        project._matrix = DecisionMatrix.from_dict(as_mapping(data["matrix"], "Matrice"))
        project._weight_sets = [
            WeightSet.from_dict(as_mapping(item, "Jeu de poids"))
            for item in as_list(data["weight_sets"], "Jeux de poids")
        ]
        project._active_weight_set_id = require_str(data, "active_weight_set")
        project._method_configs = [
            MethodConfig.from_dict(as_mapping(item, "Configuration de méthode"))
            for item in as_list(data.get("method_configs", []), "Configurations de méthode")
        ]
        payoff = data.get("payoff_matrix")
        if payoff is not None:
            project._payoff_matrix = PayoffMatrix.from_dict(as_mapping(payoff, "Matrice des gains"))
        tree = data.get("decision_tree")
        if tree is not None:
            project._decision_tree = DecisionTree.from_dict(as_mapping(tree, "Arbre de décision"))
        project._check_consistency()
        return project

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, DecisionProject):
            return NotImplemented
        return self.to_dict() == other.to_dict()

    def __repr__(self) -> str:
        return (
            f"DecisionProject(name={self._name!r}, alternatives={len(self._alternatives)}, "
            f"criteria={len(self._criteria)})"
        )

    def reset_identity(self) -> None:
        """Fait de ce projet un nouveau projet : autre identifiant, dates du jour."""
        now = _now()
        self._id = uuid.uuid4().hex
        self._created_at = now
        self._modified_at = now

    # Interne

    def _touch(self) -> None:
        self._modified_at = _now()

    def _alternative_index(self, alternative_id: str) -> int:
        for index, item in enumerate(self._alternatives):
            if item.id == alternative_id:
                return index
        raise ModelError(f"Alternative inconnue : {alternative_id}")

    def _criterion_index(self, criterion_id: str) -> int:
        for index, item in enumerate(self._criteria):
            if item.id == criterion_id:
                return index
        raise ModelError(f"Critère inconnu : {criterion_id}")

    def _weight_set(self, weight_set_id: str) -> WeightSet:
        for item in self._weight_sets:
            if item.id == weight_set_id:
                return item
        raise ModelError(f"Jeu de poids inconnu : {weight_set_id}")

    def _check_consistency(self) -> None:
        alternative_ids = [item.id for item in self._alternatives]
        criterion_ids = [item.id for item in self._criteria]
        weight_set_ids = [item.id for item in self._weight_sets]
        methods = [item.method for item in self._method_configs]
        for label, ids in (
            ("alternative", alternative_ids),
            ("critère", criterion_ids),
            ("jeu de poids", weight_set_ids),
            ("configuration de méthode", methods),
        ):
            if len(set(ids)) != len(ids):
                raise SchemaError(f"Identifiant en double ({label}).")
        if list(self._matrix.alternative_ids) != alternative_ids:
            raise SchemaError("Les lignes de la matrice ne correspondent pas aux alternatives.")
        if list(self._matrix.criterion_ids) != criterion_ids:
            raise SchemaError("Les colonnes de la matrice ne correspondent pas aux critères.")
        for weight_set in self._weight_sets:
            if set(weight_set.weights) != set(criterion_ids):
                raise SchemaError(f"Le jeu de poids {weight_set.id} ne couvre pas les critères.")
        if self._active_weight_set_id not in weight_set_ids:
            raise SchemaError("Le jeu de poids actif n'existe pas.")
        if self._payoff_matrix is not None and not set(
            self._payoff_matrix.alternative_ids
        ) <= set(alternative_ids):
            raise SchemaError("La matrice des gains cite une alternative inconnue.")
