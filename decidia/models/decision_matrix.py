"""Matrice de décision : performances des alternatives sur les critères."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from numbers import Real
from typing import Any

import numpy as np
from numpy.typing import NDArray

from decidia.models._fields import as_list
from decidia.models.criterion import CellValue, Criterion, is_cell_value
from decidia.models.errors import CellValueError, ModelError, SchemaError


def normalize_cell(value: object) -> CellValue:
    """Ramène une saisie à ``None`` (vide), un ``float`` ou un texte.

    Un texte invalide est conservé tel quel pour que le validateur puisse le
    citer. Un NaN compte comme une cellule vide ; un infini devient un texte,
    donc une erreur signalée, et reste enregistrable en JSON.
    """
    if value is None:
        return None
    if isinstance(value, str):
        return value if value.strip() else None
    if isinstance(value, Real) and not isinstance(value, bool):
        number = float(value)
        if math.isnan(number):
            return None
        return number if math.isfinite(number) else str(number)
    return str(value)


class DecisionMatrix:
    """Tableau alternatives × critères de valeurs brutes.

    Les valeurs manquantes ou invalides sont autorisées en saisie. Seul
    ``to_numeric`` les refuse : elles deviennent bloquantes au moment du calcul.
    """

    def __init__(
        self,
        alternative_ids: Iterable[str] = (),
        criterion_ids: Iterable[str] = (),
    ) -> None:
        self._alternative_ids = list(alternative_ids)
        self._criterion_ids = list(criterion_ids)
        self._cells: dict[tuple[str, str], CellValue] = {}

    @property
    def alternative_ids(self) -> tuple[str, ...]:
        """Identifiants des lignes, dans l'ordre."""
        return tuple(self._alternative_ids)

    @property
    def criterion_ids(self) -> tuple[str, ...]:
        """Identifiants des colonnes, dans l'ordre."""
        return tuple(self._criterion_ids)

    def add_alternative(self, alternative_id: str) -> None:
        """Ajoute une ligne vide."""
        self._add(self._alternative_ids, alternative_id)

    def add_criterion(self, criterion_id: str) -> None:
        """Ajoute une colonne vide."""
        self._add(self._criterion_ids, criterion_id)

    def remove_alternative(self, alternative_id: str) -> None:
        """Supprime une ligne et ses valeurs."""
        self._require(self._alternative_ids, alternative_id)
        self._alternative_ids.remove(alternative_id)
        self._cells = {key: v for key, v in self._cells.items() if key[0] != alternative_id}

    def remove_criterion(self, criterion_id: str) -> None:
        """Supprime une colonne et ses valeurs."""
        self._require(self._criterion_ids, criterion_id)
        self._criterion_ids.remove(criterion_id)
        self._cells = {key: v for key, v in self._cells.items() if key[1] != criterion_id}

    def get(self, alternative_id: str, criterion_id: str) -> CellValue:
        """Renvoie le contenu brut d'une cellule."""
        self._require(self._alternative_ids, alternative_id)
        self._require(self._criterion_ids, criterion_id)
        return self._cells.get((alternative_id, criterion_id))

    def set(self, alternative_id: str, criterion_id: str, value: object) -> None:
        """Enregistre une saisie, valide ou non."""
        self._require(self._alternative_ids, alternative_id)
        self._require(self._criterion_ids, criterion_id)
        cell = normalize_cell(value)
        if cell is None:
            self._cells.pop((alternative_id, criterion_id), None)
        else:
            self._cells[(alternative_id, criterion_id)] = cell

    def to_numeric(
        self,
        alternative_ids: Sequence[str],
        criteria: Sequence[Criterion],
    ) -> NDArray[np.float64]:
        """Renvoie la matrice numérique ; lève ``CellValueError`` si une cellule l'empêche."""
        result = np.empty((len(alternative_ids), len(criteria)), dtype=np.float64)
        for row, alternative_id in enumerate(alternative_ids):
            for column, criterion in enumerate(criteria):
                raw = self.get(alternative_id, criterion.id)
                try:
                    result[row, column] = criterion.to_number(raw)
                except CellValueError as error:
                    raise CellValueError(f"{alternative_id} × {criterion.id} : {error}") from error
        return result

    def to_dict(self) -> dict[str, Any]:
        """Renvoie la forme JSON de la matrice."""
        return {
            "alternatives": list(self._alternative_ids),
            "criteria": list(self._criterion_ids),
            "values": [
                [self._cells.get((row, column)) for column in self._criterion_ids]
                for row in self._alternative_ids
            ],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DecisionMatrix:
        """Reconstruit une matrice depuis sa forme JSON."""
        matrix = cls(
            as_list(data["alternatives"], "Lignes de la matrice"),
            as_list(data["criteria"], "Colonnes de la matrice"),
        )
        rows = as_list(data["values"], "Valeurs de la matrice")
        if len(rows) != len(matrix._alternative_ids):
            raise SchemaError("La matrice n'a pas le bon nombre de lignes.")
        for alternative_id, row in zip(matrix._alternative_ids, rows, strict=True):
            cells = as_list(row, "Ligne de la matrice")
            if len(cells) != len(matrix._criterion_ids):
                raise SchemaError("Une ligne de la matrice n'a pas le bon nombre de colonnes.")
            for criterion_id, cell in zip(matrix._criterion_ids, cells, strict=True):
                if not is_cell_value(cell):
                    raise SchemaError(f"Valeur de cellule invalide : {cell!r}.")
                matrix.set(alternative_id, criterion_id, cell)
        return matrix

    @staticmethod
    def _add(ids: list[str], new_id: str) -> None:
        if new_id in ids:
            raise ModelError(f"Identifiant déjà présent dans la matrice : {new_id}")
        ids.append(new_id)

    @staticmethod
    def _require(ids: list[str], wanted: str) -> None:
        if wanted not in ids:
            raise ModelError(f"Identifiant absent de la matrice : {wanted}")
