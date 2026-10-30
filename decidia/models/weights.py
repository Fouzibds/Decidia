"""Jeux de poids : la seule source de vérité des poids d'un projet."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from enum import Enum
from types import MappingProxyType
from typing import Any

from decidia.models._fields import (
    as_list,
    as_mapping,
    is_number,
    optional_number,
    require_str,
)
from decidia.models.errors import ModelError, SchemaError


class WeightingMethod(Enum):
    """Méthode d'obtention d'un jeu de poids."""

    DIRECT = "direct"
    AHP = "ahp"
    ENTROPY = "entropy"
    ROC = "roc"


class PairwiseMatrix:
    """Comparaisons AHP par paires de critères.

    Seule la moitié supérieure est saisie : ``(i, j)`` avec ``i`` avant ``j``
    dans l'ordre des critères. La réciproque est déduite, et une paire jamais
    renseignée vaut 1 (importance égale).
    """

    def __init__(self, criterion_ids: Iterable[str]) -> None:
        self._criterion_ids = list(criterion_ids)
        if len(set(self._criterion_ids)) != len(self._criterion_ids):
            raise ModelError("Un critère apparaît deux fois dans la matrice AHP.")
        self._values: dict[tuple[str, str], float] = {}

    @property
    def criterion_ids(self) -> tuple[str, ...]:
        """Identifiants des critères comparés, dans l'ordre."""
        return tuple(self._criterion_ids)

    def set(self, row: str, column: str, value: float) -> None:
        """Enregistre un jugement de la moitié supérieure, même hors échelle."""
        if self._position(row) >= self._position(column):
            raise ModelError("Seule la moitié supérieure de la matrice AHP se saisit.")
        if not math.isfinite(value):
            raise ModelError("Une comparaison AHP doit être un nombre fini.")
        self._values[(row, column)] = float(value)

    def get(self, row: str, column: str) -> float:
        """Renvoie la comparaison de ``row`` à ``column``, réciproque comprise."""
        start, end = self._position(row), self._position(column)
        if start == end:
            return 1.0
        if start < end:
            return self._values.get((row, column), 1.0)
        value = self._values.get((column, row), 1.0)
        if value <= 0:
            raise ModelError("La réciproque d'une comparaison nulle ou négative n'existe pas.")
        return 1.0 / value

    def judgements(self) -> tuple[tuple[str, str, float], ...]:
        """Renvoie chaque paire de la moitié supérieure : ``(ligne, colonne, valeur)``."""
        ids = self._criterion_ids
        return tuple(
            (row, column, self._values.get((row, column), 1.0))
            for index, row in enumerate(ids)
            for column in ids[index + 1:]
        )

    def add_criterion(self, criterion_id: str) -> None:
        """Ajoute un critère, à égalité avec les autres."""
        if criterion_id in self._criterion_ids:
            raise ModelError(f"Critère déjà présent dans la matrice AHP : {criterion_id}")
        self._criterion_ids.append(criterion_id)

    def remove_criterion(self, criterion_id: str) -> None:
        """Retire un critère et ses comparaisons ; les autres jugements sont conservés."""
        self._position(criterion_id)
        self._criterion_ids.remove(criterion_id)
        self._values = {
            pair: value for pair, value in self._values.items() if criterion_id not in pair
        }

    def copy(self) -> PairwiseMatrix:
        """Renvoie une copie indépendante."""
        duplicate = PairwiseMatrix(self._criterion_ids)
        duplicate._values = dict(self._values)
        return duplicate

    def to_dict(self) -> dict[str, Any]:
        """Renvoie la forme JSON de la matrice."""
        return {
            "criteria": list(self._criterion_ids),
            "judgements": [
                {"row": row, "column": column, "value": value}
                for (row, column), value in self._values.items()
            ],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> PairwiseMatrix:
        """Reconstruit une matrice depuis sa forme JSON."""
        matrix = cls(as_list(data["criteria"], "Critères de la matrice AHP"))
        for item in as_list(data["judgements"], "Jugements AHP"):
            entry = as_mapping(item, "Jugement AHP")
            value = optional_number(entry, "value")
            if value is None:
                raise SchemaError("Un jugement AHP n'a pas de valeur.")
            matrix.set(require_str(entry, "row"), require_str(entry, "column"), value)
        return matrix

    def _position(self, criterion_id: str) -> int:
        try:
            return self._criterion_ids.index(criterion_id)
        except ValueError:
            raise ModelError(f"Critère absent de la matrice AHP : {criterion_id}") from None


class WeightSet:
    """Jeu de poids nommé : poids par critère, méthode, et données AHP le cas échéant.

    Un poids négatif ou une somme différente de 1 restent possibles en saisie :
    c'est le validateur qui les signale.
    """

    def __init__(
        self,
        weight_set_id: str,
        name: str,
        weights: Mapping[str, float],
        method: WeightingMethod = WeightingMethod.DIRECT,
    ) -> None:
        self._id = weight_set_id
        self._name = name
        self._weights: dict[str, float] = {}
        self._method = method
        self._ahp_matrix: PairwiseMatrix | None = None
        self._consistency_ratio: float | None = None
        for criterion_id, weight in weights.items():
            self._weights[criterion_id] = self._checked(weight)

    @property
    def id(self) -> str:
        """Identifiant du jeu de poids."""
        return self._id

    @property
    def name(self) -> str:
        """Nom affiché, par exemple celui d'un scénario."""
        return self._name

    @property
    def method(self) -> WeightingMethod:
        """Méthode d'obtention des poids."""
        return self._method

    @property
    def weights(self) -> Mapping[str, float]:
        """Poids par identifiant de critère, en lecture seule."""
        return MappingProxyType(self._weights)

    @property
    def ahp_matrix(self) -> PairwiseMatrix | None:
        """Matrice de comparaisons, si les poids viennent d'AHP."""
        return self._ahp_matrix

    @property
    def consistency_ratio(self) -> float | None:
        """Ratio de cohérence AHP, ``None`` s'il est inconnu."""
        return self._consistency_ratio

    @property
    def total(self) -> float:
        """Somme des poids."""
        return math.fsum(self._weights.values())

    def set_weight(self, criterion_id: str, weight: float) -> None:
        """Modifie le poids d'un critère du jeu."""
        if criterion_id not in self._weights:
            raise ModelError(f"Critère absent du jeu de poids : {criterion_id}")
        self._weights[criterion_id] = self._checked(weight)

    def set_ahp(self, matrix: PairwiseMatrix, consistency_ratio: float | None) -> None:
        """Rattache les données AHP et passe le jeu en méthode AHP."""
        if set(matrix.criterion_ids) != set(self._weights):
            raise ModelError("La matrice AHP ne porte pas sur les critères du jeu de poids.")
        if consistency_ratio is not None and not math.isfinite(consistency_ratio):
            raise ModelError("Le ratio de cohérence doit être un nombre fini.")
        self._ahp_matrix = matrix
        self._consistency_ratio = consistency_ratio
        self._method = WeightingMethod.AHP

    def add_criterion(self, criterion_id: str) -> None:
        """Ajoute un critère de poids 0 ; le CR connu n'est plus valable."""
        if criterion_id in self._weights:
            raise ModelError(f"Critère déjà présent dans le jeu de poids : {criterion_id}")
        self._weights[criterion_id] = 0.0
        if self._ahp_matrix is not None:
            self._ahp_matrix.add_criterion(criterion_id)
            self._consistency_ratio = None

    def remove_criterion(self, criterion_id: str) -> None:
        """Retire un critère et son poids ; le CR connu n'est plus valable."""
        if criterion_id not in self._weights:
            raise ModelError(f"Critère absent du jeu de poids : {criterion_id}")
        del self._weights[criterion_id]
        if self._ahp_matrix is not None:
            self._ahp_matrix.remove_criterion(criterion_id)
            self._consistency_ratio = None

    def normalized(self) -> WeightSet:
        """Renvoie une copie dont les poids ont pour somme 1."""
        if any(weight < 0 for weight in self._weights.values()):
            raise ModelError("Impossible de normaliser des poids négatifs.")
        total = self.total
        if total <= 0:
            raise ModelError("Impossible de normaliser des poids de somme nulle.")
        duplicate = self.copy(self._id, self._name)
        duplicate._weights = {key: value / total for key, value in self._weights.items()}
        return duplicate

    def copy(self, weight_set_id: str, name: str) -> WeightSet:
        """Renvoie une copie indépendante sous un autre identifiant et un autre nom."""
        duplicate = WeightSet(weight_set_id, name, self._weights, self._method)
        duplicate._ahp_matrix = self._ahp_matrix.copy() if self._ahp_matrix else None
        duplicate._consistency_ratio = self._consistency_ratio
        return duplicate

    def to_dict(self) -> dict[str, Any]:
        """Renvoie la forme JSON du jeu de poids."""
        return {
            "id": self._id,
            "name": self._name,
            "method": self._method.value,
            "weights": dict(self._weights),
            "ahp_matrix": self._ahp_matrix.to_dict() if self._ahp_matrix else None,
            "consistency_ratio": self._consistency_ratio,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> WeightSet:
        """Reconstruit un jeu de poids depuis sa forme JSON."""
        weights = as_mapping(data["weights"], "Poids")
        if not all(is_number(weight) for weight in weights.values()):
            raise SchemaError("Tous les poids doivent être des nombres.")
        result = cls(
            require_str(data, "id"),
            require_str(data, "name"),
            weights,
            WeightingMethod(data["method"]),
        )
        matrix = data.get("ahp_matrix")
        if matrix is not None:
            method = result._method
            result.set_ahp(
                PairwiseMatrix.from_dict(as_mapping(matrix, "Matrice AHP")),
                optional_number(data, "consistency_ratio"),
            )
            result._method = method
        return result

    @staticmethod
    def _checked(weight: float) -> float:
        value = float(weight)
        if not math.isfinite(value):
            raise ModelError("Un poids doit être un nombre fini.")
        return value
