"""Comparaison des méthodes et classement global (section 7.9)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

import numpy as np
from numpy.typing import NDArray

from decidia.core.errors import ComputationError
from decidia.core.problem import FloatArray
from decidia.core.ranking import average_ranks, competition_ranks
from decidia.models.results import MethodResult


class Aggregation(Enum):
    """Façons de réconcilier plusieurs classements."""

    MEAN_RANK = "mean_rank"
    BORDA = "borda"
    MAJORITY = "majority"
    MEAN_SCORE = "mean_score"


AGGREGATION_LABELS: dict[Aggregation, str] = {
    Aggregation.MEAN_RANK: "Rang moyen",
    Aggregation.BORDA: "Borda",
    Aggregation.MAJORITY: "Vote majoritaire",
    Aggregation.MEAN_SCORE: "Moyenne des scores normalisés",
}


@dataclass(frozen=True, slots=True, eq=False)
class AggregatedRanking:
    """Classement global : un score par alternative et son rang."""

    aggregation: Aggregation
    scores: FloatArray
    ranks: NDArray[np.int64]


def spearman(first: NDArray[np.int64], second: NDArray[np.int64]) -> float:
    """Corrélation de rang de Spearman, ex aequo traités par rangs moyens.

    Si un classement met tout le monde à égalité, ρ n'est pas défini : on renvoie
    1 pour deux classements identiques et 0 sinon.
    """
    x, y = average_ranks(first), average_ranks(second)
    dx, dy = x - x.mean(), y - y.mean()
    denominator = float(np.sqrt((dx**2).sum() * (dy**2).sum()))
    if denominator == 0:
        return 1.0 if np.array_equal(x, y) else 0.0
    return float((dx * dy).sum() / denominator)


def _lexicographic_ranks(primary: FloatArray, secondary: FloatArray) -> NDArray[np.int64]:
    """Classe sur ``primary``, puis départage les égalités sur ``secondary``."""
    pairs = [
        (round(float(a), 9), round(float(b), 9))
        for a, b in zip(primary, secondary, strict=True)
    ]
    ordered = sorted(pairs, reverse=True)
    return np.array([ordered.index(pair) + 1 for pair in pairs], dtype=np.int64)


class RankAggregator:
    """Réconcilie une matrice de rangs (alternatives × méthodes)."""

    def borda(self, ranks: NDArray[np.int64]) -> AggregatedRanking:
        """Chaque méthode attribue m − rang points ; le plus grand total gagne."""
        points = (ranks.shape[0] - ranks).sum(axis=1).astype(np.float64)
        return AggregatedRanking(Aggregation.BORDA, points, competition_ranks(points))

    def mean_rank(self, ranks: NDArray[np.int64]) -> AggregatedRanking:
        """Moyenne des rangs ; la plus petite gagne."""
        means = ranks.mean(axis=1)
        return AggregatedRanking(Aggregation.MEAN_RANK, means, competition_ranks(-means))

    def majority(self, ranks: NDArray[np.int64]) -> AggregatedRanking:
        """a précède b si une majorité de méthodes le classe devant (Condorcet).

        Les cycles de Condorcet sont possibles : le score est donc celui de
        Copeland (victoires − défaites), qui met le vainqueur de Condorcet en
        tête quand il existe. Les égalités sont départagées par Borda.
        """
        ahead = (ranks[:, None, :] < ranks[None, :, :]).sum(axis=2)
        wins = ahead > ahead.T
        copeland = (wins.sum(axis=1) - wins.sum(axis=0)).astype(np.float64)
        order = _lexicographic_ranks(copeland, self.borda(ranks).scores)
        return AggregatedRanking(Aggregation.MAJORITY, copeland, order)

    def mean_score(self, scores: FloatArray) -> AggregatedRanking:
        """Moyenne des scores ramenés entre 0 et 1 pour chaque méthode."""
        lowest = scores.min(axis=0)
        extent = scores.max(axis=0) - lowest
        scaled = np.divide(
            scores - lowest, extent, out=np.ones_like(scores), where=extent > 0
        )
        means = scaled.mean(axis=1)
        return AggregatedRanking(Aggregation.MEAN_SCORE, means, competition_ranks(means))


@dataclass(frozen=True, slots=True, eq=False)
class ComparisonResult:
    """Tableau des rangs, accord entre méthodes et classements globaux."""

    alternative_ids: tuple[str, ...]
    alternative_names: tuple[str, ...]
    methods: tuple[str, ...]
    method_labels: tuple[str, ...]
    ranks: NDArray[np.int64]
    scores: FloatArray
    correlations: FloatArray
    aggregations: dict[Aggregation, AggregatedRanking]

    def global_ranking(self, aggregation: Aggregation = Aggregation.BORDA) -> AggregatedRanking:
        """Renvoie un classement global."""
        return self.aggregations[aggregation]

    @property
    def mean_correlation(self) -> float:
        """Accord moyen entre méthodes, hors diagonale ; 1 pour une seule méthode."""
        size = self.correlations.shape[0]
        if size < 2:
            return 1.0
        return float((self.correlations.sum() - size) / (size * (size - 1)))

    def first_rank_share(self, alternative_index: int) -> float:
        """Part des méthodes qui classent cette alternative 1re."""
        return float((self.ranks[alternative_index] == 1).mean())


class ComparisonEngine:
    """Rassemble les résultats de plusieurs méthodes."""

    def __init__(self, aggregator: RankAggregator | None = None) -> None:
        self._aggregator = aggregator or RankAggregator()

    def compare(self, results: Sequence[MethodResult]) -> ComparisonResult:
        """Compare des résultats portant sur les mêmes alternatives."""
        if not results:
            raise ComputationError("Aucun résultat à comparer.")
        reference = results[0]
        if any(item.alternative_ids != reference.alternative_ids for item in results):
            raise ComputationError("Les résultats ne portent pas sur les mêmes alternatives.")
        ranks = np.array([item.ranks for item in results], dtype=np.int64).T
        scores = np.array([item.scores for item in results], dtype=np.float64).T
        size = len(results)
        correlations = np.eye(size)
        for first in range(size):
            for second in range(first + 1, size):
                value = spearman(ranks[:, first], ranks[:, second])
                correlations[first, second] = correlations[second, first] = value
        aggregator = self._aggregator
        return ComparisonResult(
            reference.alternative_ids,
            reference.alternative_names,
            tuple(item.method for item in results),
            tuple(item.label for item in results),
            ranks,
            scores,
            correlations,
            {
                Aggregation.MEAN_RANK: aggregator.mean_rank(ranks),
                Aggregation.BORDA: aggregator.borda(ranks),
                Aggregation.MAJORITY: aggregator.majority(ranks),
                Aggregation.MEAN_SCORE: aggregator.mean_score(scores),
            },
        )
