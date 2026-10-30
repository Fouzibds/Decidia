"""Robustesse par simulation de Monte-Carlo (section 7.10)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Final

import numpy as np

from decidia.core.analysis.sensitivity import Ranker
from decidia.core.errors import ComputationError
from decidia.core.problem import FloatArray

DEFAULT_SIMULATIONS: Final = 1000
DEFAULT_PERTURBATION: Final = 0.20
DEFAULT_SEED: Final = 42
_PROGRESS_INTERVAL: Final = 25


class SimulationCancelled(Exception):
    """L'utilisateur a interrompu la simulation."""


@dataclass(frozen=True, slots=True, eq=False)
class MonteCarloResult:
    """Stabilité de l'alternative 1re et matrice d'acceptabilité.

    ``acceptability[i, r]`` est la probabilité que l'alternative i occupe le rang
    r + 1. Des ex aequo partagent leur rang : un tirage où la référence est 1re
    à égalité compte comme stable.
    """

    simulations: int
    perturbation: float
    seed: int
    reference_index: int
    stability: float
    acceptability: FloatArray


class MonteCarloSimulator:
    """Tire des poids perturbés de ± ``perturbation``, puis les renormalise."""

    def __init__(
        self,
        simulations: int = DEFAULT_SIMULATIONS,
        perturbation: float = DEFAULT_PERTURBATION,
        seed: int = DEFAULT_SEED,
    ) -> None:
        if simulations < 1:
            raise ComputationError("Il faut au moins une simulation.")
        if not 0 <= perturbation < 1:
            raise ComputationError("La perturbation doit être comprise entre 0 et 1 exclu.")
        self._simulations = simulations
        self._perturbation = perturbation
        self._seed = seed

    def sample(self, weights: FloatArray) -> FloatArray:
        """Renvoie les tirages de poids (simulations × critères)."""
        generator = np.random.default_rng(self._seed)
        factors = generator.uniform(
            1 - self._perturbation,
            1 + self._perturbation,
            size=(self._simulations, weights.size),
        )
        drawn = weights * factors
        return drawn / drawn.sum(axis=1, keepdims=True)

    def run(
        self,
        ranker: Ranker,
        weights: FloatArray,
        progress: Callable[[int, int], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> MonteCarloResult:
        """Lance la simulation ; le résultat est reproductible pour une graine donnée."""
        vector = np.asarray(weights, dtype=np.float64)
        if vector.sum() <= 0:
            raise ComputationError("La somme des poids doit être positive.")
        reference = ranker.winner(vector)
        size = ranker.problem.shape[0]
        counts = np.zeros((size, size), dtype=np.int64)
        rows = np.arange(size)
        for index, drawn in enumerate(self.sample(vector), start=1):
            counts[rows, ranker.ranks(drawn) - 1] += 1
            if index % _PROGRESS_INTERVAL == 0:
                if cancelled is not None and cancelled():
                    raise SimulationCancelled
                if progress is not None:
                    progress(index, self._simulations)
        if progress is not None:
            progress(self._simulations, self._simulations)
        acceptability = counts / self._simulations
        return MonteCarloResult(
            self._simulations,
            self._perturbation,
            self._seed,
            reference,
            float(acceptability[reference, 0]),
            acceptability,
        )
