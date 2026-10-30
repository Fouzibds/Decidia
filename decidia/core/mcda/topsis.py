"""TOPSIS : proximité à la solution idéale (section 7.3)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

import numpy as np
from numpy.typing import NDArray

from decidia.core.mcda.base import MCDAMethod, Scorer, matrix_table
from decidia.core.normalization import get_normalizer
from decidia.core.problem import DecisionProblem, FloatArray
from decidia.models import MethodConfig, NormalizationTechnique
from decidia.models.results import ResultTable


@dataclass(frozen=True, slots=True)
class _Steps:
    weighted: FloatArray
    ideal: FloatArray
    anti_ideal: FloatArray
    distance_ideal: FloatArray
    distance_anti_ideal: FloatArray
    closeness: FloatArray


def _solve(matrix: FloatArray, benefit: NDArray[np.bool_], weights: FloatArray) -> _Steps:
    weighted = matrix * weights
    highest, lowest = weighted.max(axis=0), weighted.min(axis=0)
    ideal = np.where(benefit, highest, lowest)
    anti_ideal = np.where(benefit, lowest, highest)
    distance_ideal = np.sqrt(((weighted - ideal) ** 2).sum(axis=1))
    distance_anti_ideal = np.sqrt(((weighted - anti_ideal) ** 2).sum(axis=1))
    total = distance_ideal + distance_anti_ideal
    closeness = np.full_like(total, 0.5)
    np.divide(distance_anti_ideal, total, out=closeness, where=total > 0)
    return _Steps(weighted, ideal, anti_ideal, distance_ideal, distance_anti_ideal, closeness)


class TOPSISMethod(MCDAMethod):
    """Classe par coefficient de proximité C_i = D⁻ / (D⁺ + D⁻)."""

    key = "topsis"
    label = "TOPSIS"
    summary = "Retient l'alternative la plus proche de l'idéal et la plus éloignée du pire."
    default_normalization: ClassVar[NormalizationTechnique] = NormalizationTechnique.VECTOR

    def _normalized(
        self,
        problem: DecisionProblem,
        config: MethodConfig | None,
    ) -> tuple[FloatArray, NDArray[np.bool_]]:
        """Renvoie la matrice et les colonnes à traiter comme des bénéfices."""
        normalizer = get_normalizer(self.technique(config))
        matrix = normalizer.normalize(problem.values, problem.maximize)
        if normalizer.direction_aware:
            return matrix, np.ones(problem.shape[1], dtype=bool)
        return matrix, problem.maximize

    def prepare(self, problem: DecisionProblem, config: MethodConfig | None = None) -> Scorer:
        matrix, benefit = self._normalized(problem, config)
        return lambda weights: _solve(matrix, benefit, weights).closeness

    def tables(
        self,
        problem: DecisionProblem,
        weights: FloatArray,
        config: MethodConfig | None = None,
    ) -> list[ResultTable]:
        matrix, benefit = self._normalized(problem, config)
        steps = _solve(matrix, benefit, weights)
        rows, columns = problem.alternative_names, problem.criterion_names
        return [
            matrix_table("Matrice normalisée", rows, columns, matrix),
            matrix_table("Matrice pondérée", rows, columns, steps.weighted),
            matrix_table(
                "Solutions idéales",
                ("Idéal A⁺", "Anti-idéal A⁻"),
                columns,
                np.vstack((steps.ideal, steps.anti_ideal)),
            ),
            matrix_table(
                "Distances et proximité",
                rows,
                ("D⁺", "D⁻", "C"),
                np.column_stack(
                    (steps.distance_ideal, steps.distance_anti_ideal, steps.closeness)
                ),
            ),
        ]
