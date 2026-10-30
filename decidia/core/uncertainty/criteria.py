"""Décision sous incertitude et sous risque (sections 7.7 et 7.8)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar

import numpy as np

from decidia.core.errors import ComputationError
from decidia.core.problem import FloatArray
from decidia.core.ranking import competition_ranks
from decidia.models import PayoffKind, PayoffMatrix


@dataclass(frozen=True, slots=True, eq=False)
class UncertaintyResult:
    """Valeur retenue par alternative, rangs et alternatives choisies.

    Les valeurs sont exprimées dans l'unité de la matrice : des coûts restent
    des coûts. ``regrets`` n'est rempli que par Savage.
    """

    criterion: str
    label: str
    alternative_ids: tuple[str, ...]
    values: tuple[float, ...]
    ranks: tuple[int, ...]
    chosen: tuple[str, ...]
    regrets: FloatArray | None = None


def payoff_array(matrix: PayoffMatrix) -> FloatArray:
    """Renvoie les valeurs numériques ; lève ``ComputationError`` s'il en manque."""
    if any(value is None for row in matrix.values for value in row):
        raise ComputationError("La matrice des gains contient une valeur manquante.")
    if not matrix.values or not matrix.state_names:
        raise ComputationError("La matrice des gains est vide.")
    return np.array(matrix.values, dtype=np.float64)


def _as_gains(matrix: PayoffMatrix) -> tuple[FloatArray, float]:
    """Ramène la matrice à des gains : des coûts sont simplement opposés."""
    sign = -1.0 if matrix.kind is PayoffKind.COST else 1.0
    return sign * payoff_array(matrix), sign


class UncertaintyCriterion(ABC):
    """Stratégie de décision ; toutes raisonnent sur une matrice de gains."""

    key: ClassVar[str]
    label: ClassVar[str]
    attitude: ClassVar[str]

    @abstractmethod
    def _gain_values(self, gains: FloatArray) -> FloatArray:
        """Renvoie la valeur de chaque alternative, la plus grande étant la meilleure."""

    def _displayed(self, values: FloatArray, sign: float) -> FloatArray:
        return sign * values

    def _regrets(self, gains: FloatArray) -> FloatArray | None:
        return None

    def evaluate(self, matrix: PayoffMatrix) -> UncertaintyResult:
        """Applique le critère à une matrice de gains ou de coûts."""
        gains, sign = _as_gains(matrix)
        values = self._gain_values(gains)
        ranks = competition_ranks(values)
        return UncertaintyResult(
            self.key,
            self.label,
            tuple(matrix.alternative_ids),
            tuple(float(item) for item in self._displayed(values, sign)),
            tuple(int(item) for item in ranks),
            tuple(
                item
                for item, rank in zip(matrix.alternative_ids, ranks, strict=True)
                if rank == 1
            ),
            self._regrets(gains),
        )


class WaldCriterion(UncertaintyCriterion):
    """max_i min_j a_ij."""

    key = "wald"
    label = "Wald"
    attitude = "Pessimiste"

    def _gain_values(self, gains: FloatArray) -> FloatArray:
        return gains.min(axis=1)


class MaximaxCriterion(UncertaintyCriterion):
    """max_i max_j a_ij."""

    key = "maximax"
    label = "Maximax"
    attitude = "Optimiste"

    def _gain_values(self, gains: FloatArray) -> FloatArray:
        return gains.max(axis=1)


class LaplaceCriterion(UncertaintyCriterion):
    """max_i moyenne_j a_ij."""

    key = "laplace"
    label = "Laplace"
    attitude = "États équiprobables"

    def _gain_values(self, gains: FloatArray) -> FloatArray:
        return gains.mean(axis=1)


class HurwiczCriterion(UncertaintyCriterion):
    """max_i [α max_j a_ij + (1 − α) min_j a_ij]."""

    key = "hurwicz"
    label = "Hurwicz"
    attitude = "Optimisme réglable"

    def __init__(self, alpha: float = 0.5) -> None:
        if not 0 <= alpha <= 1:
            raise ComputationError("α doit être compris entre 0 et 1.")
        self._alpha = alpha

    def _gain_values(self, gains: FloatArray) -> FloatArray:
        return self._alpha * gains.max(axis=1) + (1 - self._alpha) * gains.min(axis=1)


class SavageCriterion(UncertaintyCriterion):
    """Regrets r_ij = max_k a_kj − a_ij, puis min_i max_j r_ij."""

    key = "savage"
    label = "Savage"
    attitude = "Minimiser le regret"

    def _gain_values(self, gains: FloatArray) -> FloatArray:
        return -self._regrets(gains).max(axis=1)

    def _regrets(self, gains: FloatArray) -> FloatArray:
        return gains.max(axis=0) - gains

    def _displayed(self, values: FloatArray, sign: float) -> FloatArray:
        return -values


class ExpectedValueCriterion(UncertaintyCriterion):
    """E_i = Σ p_j a_ij, le meilleur étant le plus grand gain ou le plus petit coût."""

    key = "expected_value"
    label = "Espérance"
    attitude = "Neutre au risque"

    def __init__(self, probabilities: list[float]) -> None:
        self._probabilities = np.asarray(probabilities, dtype=np.float64)

    def _gain_values(self, gains: FloatArray) -> FloatArray:
        if self._probabilities.size != gains.shape[1]:
            raise ComputationError("Il faut une probabilité par état de la nature.")
        return gains @ self._probabilities


def wald(matrix: PayoffMatrix) -> UncertaintyResult:
    """Critère pessimiste de Wald."""
    return WaldCriterion().evaluate(matrix)


def maximax(matrix: PayoffMatrix) -> UncertaintyResult:
    """Critère optimiste."""
    return MaximaxCriterion().evaluate(matrix)


def laplace(matrix: PayoffMatrix) -> UncertaintyResult:
    """Critère des états équiprobables."""
    return LaplaceCriterion().evaluate(matrix)


def hurwicz(matrix: PayoffMatrix, alpha: float) -> UncertaintyResult:
    """Critère d'optimisme réglable."""
    return HurwiczCriterion(alpha).evaluate(matrix)


def savage(matrix: PayoffMatrix) -> UncertaintyResult:
    """Critère du regret minimal."""
    return SavageCriterion().evaluate(matrix)


def expected_value(
    matrix: PayoffMatrix,
    probabilities: list[float] | None = None,
) -> UncertaintyResult:
    """Espérance mathématique, avec les probabilités fournies ou celles de la matrice."""
    values = probabilities if probabilities is not None else matrix.probabilities
    if values is None:
        raise ComputationError("L'espérance exige des probabilités.")
    return ExpectedValueCriterion(values).evaluate(matrix)


def expected_value_of_perfect_information(
    matrix: PayoffMatrix,
    probabilities: list[float] | None = None,
) -> float:
    """EVPI : gain espéré à connaître l'état avant de décider, toujours positif ou nul."""
    values = probabilities if probabilities is not None else matrix.probabilities
    if values is None:
        raise ComputationError("L'EVPI exige des probabilités.")
    gains, _ = _as_gains(matrix)
    weights = np.asarray(values, dtype=np.float64)
    return float(gains.max(axis=0) @ weights - (gains @ weights).max())


def all_criteria(alpha: float = 0.5) -> tuple[UncertaintyCriterion, ...]:
    """Renvoie les cinq critères d'incertitude."""
    return (
        WaldCriterion(),
        MaximaxCriterion(),
        LaplaceCriterion(),
        HurwiczCriterion(alpha),
        SavageCriterion(),
    )
