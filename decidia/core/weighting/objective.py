"""Poids objectifs par entropie et poids déduits d'un classement (ROC)."""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np

from decidia.core.errors import ComputationError
from decidia.core.problem import DecisionProblem
from decidia.core.weighting.base import WeightingResult, WeightingStrategy
from decidia.models import WeightingMethod


class EntropyWeighting(WeightingStrategy):
    """Entropie de Shannon : un critère qui distingue davantage pèse davantage.

    Si aucun critère ne distingue les alternatives, les poids sont égaux.
    """

    method = WeightingMethod.ENTROPY

    def compute(self, source: DecisionProblem) -> WeightingResult:
        values = source.values
        if (values < 0).any():
            raise ComputationError("L'entropie exige des valeurs positives ou nulles.")
        rows, columns = source.shape
        totals = values.sum(axis=0, keepdims=True)
        shares = np.divide(
            values, totals, out=np.full_like(values, 1 / rows), where=totals != 0
        )
        logarithms = np.log(shares, out=np.zeros_like(shares), where=shares > 0)
        entropy = -(shares * logarithms).sum(axis=0) / np.log(rows) if rows > 1 else np.ones(columns)
        diversity = np.clip(1 - entropy, 0.0, None)
        total = diversity.sum()
        vector = diversity / total if total > 1e-12 else np.full(columns, 1 / columns)
        weights = dict(zip(source.criterion_ids, (float(item) for item in vector), strict=True))
        return WeightingResult(weights, self.method)


class ROCWeighting(WeightingStrategy):
    """Rank Order Centroid (Barron et Barrett, 1996) : w_r = (1/n) Σ_{k≥r} 1/k.

    Des critères ex aequo partagent la moyenne des poids de leurs places.
    """

    method = WeightingMethod.ROC

    def compute(self, source: Mapping[str, int]) -> WeightingResult:
        size = len(source)
        centroids = [
            sum(1 / position for position in range(rank, size + 1)) / size
            for rank in range(1, size + 1)
        ]
        ordered = sorted(source, key=lambda key: source[key])
        weights: dict[str, float] = {}
        for key in ordered:
            tied = [index for index, other in enumerate(ordered) if source[other] == source[key]]
            weights[key] = sum(centroids[index] for index in tied) / len(tied)
        return WeightingResult({key: weights[key] for key in source}, self.method)
