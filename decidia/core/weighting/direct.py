"""Poids saisis directement, en décimales ou en pourcentages."""

from __future__ import annotations

from collections.abc import Mapping

from decidia.core.weighting.base import WeightingResult, WeightingStrategy
from decidia.models import WeightingMethod


class DirectWeighting(WeightingStrategy):
    """Reprend les valeurs saisies ; leur somme n'est jamais corrigée en silence."""

    method = WeightingMethod.DIRECT

    def __init__(self, percent: bool = False) -> None:
        self._divisor = 100.0 if percent else 1.0

    def compute(self, source: Mapping[str, float]) -> WeightingResult:
        weights = {key: float(value) / self._divisor for key, value in source.items()}
        return WeightingResult(weights, self.method)
