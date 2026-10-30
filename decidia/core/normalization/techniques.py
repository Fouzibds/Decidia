"""Les quatre techniques de normalisation de la section 7.1."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar

import numpy as np
from numpy.typing import NDArray

from decidia.core.errors import ComputationError
from decidia.core.problem import FloatArray
from decidia.models import NormalizationTechnique


def _safe_ratio(numerator: FloatArray, denominator: FloatArray) -> FloatArray:
    """Divise colonne par colonne ; un dénominateur nul donne 1 (colonne constante)."""
    result = np.ones_like(numerator, dtype=np.float64)
    usable = denominator != 0
    np.divide(numerator, denominator, out=result, where=usable)
    return result


class Normalizer(ABC):
    """Met les colonnes d'une matrice à la même échelle, sans unité."""

    technique: ClassVar[NormalizationTechnique]
    label: ClassVar[str]
    direction_aware: ClassVar[bool] = True

    @abstractmethod
    def normalize(self, values: FloatArray, maximize: NDArray[np.bool_]) -> FloatArray:
        """Renvoie la matrice normalisée ; ``maximize`` donne le sens de chaque colonne."""


class VectorNormalizer(Normalizer):
    """x / √(Σ x²). Le sens est traité plus tard, par la méthode qui l'utilise."""

    technique = NormalizationTechnique.VECTOR
    label = "Vectorielle"
    direction_aware = False

    def normalize(self, values: FloatArray, maximize: NDArray[np.bool_]) -> FloatArray:
        norms = np.sqrt((values**2).sum(axis=0, keepdims=True))
        return _safe_ratio(values, np.broadcast_to(norms, values.shape))


class MinMaxNormalizer(Normalizer):
    """(x − min) / étendue pour un bénéfice, (max − x) / étendue pour un coût."""

    technique = NormalizationTechnique.MIN_MAX
    label = "Min-max"

    def normalize(self, values: FloatArray, maximize: NDArray[np.bool_]) -> FloatArray:
        lowest = values.min(axis=0, keepdims=True)
        highest = values.max(axis=0, keepdims=True)
        gains = np.where(maximize, values - lowest, highest - values)
        return _safe_ratio(gains, np.broadcast_to(highest - lowest, values.shape))


class MaxNormalizer(Normalizer):
    """x / max pour un bénéfice, min / x pour un coût."""

    technique = NormalizationTechnique.MAX
    label = "Par le maximum"

    def normalize(self, values: FloatArray, maximize: NDArray[np.bool_]) -> FloatArray:
        if ((values <= 0) & ~maximize).any():
            raise ComputationError("Normalisation min/x impossible : valeur nulle ou négative.")
        highest = values.max(axis=0, keepdims=True)
        lowest = values.min(axis=0, keepdims=True)
        gains = _safe_ratio(values, np.broadcast_to(highest, values.shape))
        costs = _safe_ratio(np.broadcast_to(lowest, values.shape), values)
        return np.where(maximize, gains, costs)


class SumNormalizer(Normalizer):
    """x / Σ x pour un bénéfice, (1/x) / Σ (1/x) pour un coût."""

    technique = NormalizationTechnique.SUM
    label = "Par la somme"

    def normalize(self, values: FloatArray, maximize: NDArray[np.bool_]) -> FloatArray:
        if ((values <= 0) & ~maximize).any():
            raise ComputationError("Normalisation 1/x impossible : valeur nulle ou négative.")
        inverses = _safe_ratio(np.ones_like(values), values)
        oriented = np.where(maximize, values, inverses)
        totals = oriented.sum(axis=0, keepdims=True)
        return _safe_ratio(oriented, np.broadcast_to(totals, values.shape))


_NORMALIZERS: dict[NormalizationTechnique, Normalizer] = {
    item.technique: item
    for item in (VectorNormalizer(), MinMaxNormalizer(), MaxNormalizer(), SumNormalizer())
}


def get_normalizer(technique: NormalizationTechnique) -> Normalizer:
    """Renvoie le normaliseur d'une technique."""
    return _NORMALIZERS[technique]


def all_normalizers() -> tuple[Normalizer, ...]:
    """Renvoie les normaliseurs disponibles."""
    return tuple(_NORMALIZERS.values())


def oriented_matrix(
    values: FloatArray,
    maximize: NDArray[np.bool_],
    technique: NormalizationTechnique,
) -> FloatArray:
    """Normalise et garantit que « plus grand = meilleur » sur chaque colonne.

    Pour une technique qui ignore le sens, une colonne à minimiser devient 1 − r.
    """
    normalizer = get_normalizer(technique)
    matrix = normalizer.normalize(values, maximize)
    return matrix if normalizer.direction_aware else np.where(maximize, matrix, 1 - matrix)
