"""Forme numérique d'un problème, seule entrée des méthodes de calcul."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from decidia.models import DecisionProject, Direction, WeightSet

FloatArray = NDArray[np.float64]


@dataclass(frozen=True, slots=True, eq=False)
class DecisionProblem:
    """Matrice m × n validée, sens des critères et libellés.

    Le projet doit avoir passé la validation : les données sont ici déjà
    numériques et complètes, et seules les alternatives actives sont présentes.
    """

    alternative_ids: tuple[str, ...]
    alternative_names: tuple[str, ...]
    criterion_ids: tuple[str, ...]
    criterion_names: tuple[str, ...]
    values: FloatArray
    maximize: NDArray[np.bool_]

    @classmethod
    def from_project(cls, project: DecisionProject) -> DecisionProblem:
        """Construit le problème à partir des alternatives actives d'un projet."""
        alternatives = project.active_alternatives
        criteria = project.criteria
        return cls(
            tuple(item.id for item in alternatives),
            tuple(item.name for item in alternatives),
            tuple(item.id for item in criteria),
            tuple(item.name for item in criteria),
            project.numeric_matrix(),
            np.array([item.direction is Direction.MAXIMIZE for item in criteria], dtype=bool),
        )

    @classmethod
    def from_arrays(
        cls,
        values: Sequence[Sequence[float]],
        maximize: Sequence[bool],
    ) -> DecisionProblem:
        """Construit un problème directement depuis des tableaux."""
        matrix = np.asarray(values, dtype=np.float64)
        rows, columns = matrix.shape
        return cls(
            tuple(f"A{index + 1}" for index in range(rows)),
            tuple(f"A{index + 1}" for index in range(rows)),
            tuple(f"C{index + 1}" for index in range(columns)),
            tuple(f"C{index + 1}" for index in range(columns)),
            matrix,
            np.asarray(maximize, dtype=bool),
        )

    @property
    def shape(self) -> tuple[int, int]:
        """Nombre d'alternatives et de critères."""
        rows, columns = self.values.shape
        return rows, columns

    def weight_vector(self, weight_set: WeightSet) -> FloatArray:
        """Aligne un jeu de poids sur l'ordre des critères."""
        return np.array([weight_set.weights[item] for item in self.criterion_ids], dtype=np.float64)
