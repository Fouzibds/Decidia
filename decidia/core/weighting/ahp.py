"""Poids AHP : comparaisons par paires et ratio de cohérence (section 7.4)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Final

import numpy as np

from decidia.core.problem import FloatArray
from decidia.core.weighting.base import WeightingResult, WeightingStrategy
from decidia.models import PairwiseMatrix, WeightingMethod

CONSISTENCY_LIMIT: Final = 0.10
_REPORTED_PAIRS: Final = 3
_SAATY_RANDOM_INDEX: Final[dict[int, float]] = {
    1: 0.0,
    2: 0.0,
    3: 0.58,
    4: 0.90,
    5: 1.12,
    6: 1.24,
    7: 1.32,
    8: 1.41,
    9: 1.45,
    10: 1.49,
    11: 1.51,
    12: 1.48,
    13: 1.56,
    14: 1.57,
    15: 1.59,
}


def random_index(size: int) -> float:
    """Renvoie l'indice aléatoire RI.

    Saaty jusqu'à 15 critères, puis l'approximation d'Alonso et Lamata (2006) :
    λ_max ≈ 2,7699 n − 4,3513, soit RI = (λ_max − n) / (n − 1).
    """
    if size in _SAATY_RANDOM_INDEX:
        return _SAATY_RANDOM_INDEX[size]
    return (1.7699 * size - 4.3513) / (size - 1)


def to_array(matrix: PairwiseMatrix, ids: Sequence[str] | None = None) -> FloatArray:
    """Renvoie la matrice complète, réciproques comprises, restreinte à ``ids``."""
    selected = tuple(ids) if ids is not None else matrix.criterion_ids
    return np.array([[matrix.get(row, column) for column in selected] for row in selected])


def eigenvector_priorities(matrix: FloatArray) -> tuple[FloatArray, float]:
    """Renvoie le vecteur propre principal normalisé et λ_max."""
    eigenvalues, eigenvectors = np.linalg.eig(matrix)
    index = int(np.argmax(eigenvalues.real))
    vector = np.abs(eigenvectors[:, index].real)
    return vector / vector.sum(), float(eigenvalues[index].real)


def geometric_priorities(matrix: FloatArray) -> tuple[FloatArray, float]:
    """Renvoie les priorités par moyenne géométrique des lignes, et λ_max estimé."""
    means = np.exp(np.log(matrix).mean(axis=1))
    vector = means / means.sum()
    return vector, float(((matrix @ vector) / vector).mean())


def consistency(lambda_max: float, size: int) -> tuple[float, float]:
    """Renvoie CI et CR ; une matrice de taille 2 ou moins est toujours cohérente."""
    if size < 3:
        return 0.0, 0.0
    index = max(lambda_max - size, 0.0) / (size - 1)
    return index, index / random_index(size)


def pair_deviations(
    matrix: PairwiseMatrix,
    weights: Mapping[str, float],
) -> list[tuple[str, str, float]]:
    """Classe les paires de la moins cohérente à la plus cohérente.

    L'écart compare un jugement a_ij au rapport des poids w_i / w_j. Une paire
    dont le jugement ou les poids ne sont pas strictement positifs est ignorée.
    """
    deviations = []
    for row, column, value in matrix.judgements():
        if value <= 0 or weights[row] <= 0 or weights[column] <= 0:
            continue
        ratio = value * weights[column] / weights[row]
        deviations.append((row, column, max(ratio, 1 / ratio)))
    return sorted(deviations, key=lambda item: item[2], reverse=True)


class AHPWeighting(WeightingStrategy):
    """Calcule les poids à partir d'une matrice de comparaisons validée (E13)."""

    method = WeightingMethod.AHP

    def __init__(self, geometric_mean: bool = False) -> None:
        self._priorities = geometric_priorities if geometric_mean else eigenvector_priorities

    def compute(self, source: PairwiseMatrix) -> WeightingResult:
        ids = source.criterion_ids
        vector, lambda_max = self._priorities(to_array(source))
        index, ratio = consistency(lambda_max, len(ids))
        weights = {key: float(value) for key, value in zip(ids, vector, strict=True)}
        pairs: tuple[tuple[str, str], ...] = ()
        if ratio > CONSISTENCY_LIMIT:
            worst = pair_deviations(source, weights)[:_REPORTED_PAIRS]
            pairs = tuple((row, column) for row, column, _ in worst)
        return WeightingResult(weights, self.method, lambda_max, index, ratio, pairs)
