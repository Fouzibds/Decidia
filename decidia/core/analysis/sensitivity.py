"""Analyse de sensibilité : poids, seuils et paramètres (section 7.10)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Final

import numpy as np
from numpy.typing import NDArray

from decidia.core.analysis.comparison import RankAggregator
from decidia.core.errors import ComputationError
from decidia.core.mcda import MCDAMethod
from decidia.core.problem import DecisionProblem, FloatArray
from decidia.core.ranking import competition_ranks
from decidia.core.uncertainty import HurwiczCriterion
from decidia.models import MethodConfig, NormalizationTechnique, PayoffMatrix

DEFAULT_STEP: Final = 0.01
_BISECTIONS: Final = 40


class Ranker:
    """Classe les alternatives pour un vecteur de poids.

    Avec une méthode, c'est son classement ; avec plusieurs, c'est Borda. Les
    calculs indépendants des poids ne sont faits qu'une fois.
    """

    def __init__(
        self,
        problem: DecisionProblem,
        methods: Sequence[MCDAMethod],
        configs: Mapping[str, MethodConfig] | None = None,
    ) -> None:
        if not methods:
            raise ComputationError("Aucune méthode sélectionnée.")
        settings = configs or {}
        self.problem = problem
        self._scorers = [
            method.prepare(problem, settings.get(method.key) or method.default_config())
            for method in methods
        ]
        self._aggregator = RankAggregator()

    def method_ranks(self, weights: FloatArray) -> NDArray[np.int64]:
        """Renvoie les rangs par méthode (alternatives × méthodes)."""
        return np.column_stack([competition_ranks(scorer(weights)) for scorer in self._scorers])

    def ranks(self, weights: FloatArray) -> NDArray[np.int64]:
        """Renvoie le classement retenu pour ces poids."""
        ranks = self.method_ranks(weights)
        return ranks[:, 0] if ranks.shape[1] == 1 else self._aggregator.borda(ranks).ranks

    def winner(self, weights: FloatArray) -> int:
        """Renvoie l'indice de la 1re alternative."""
        return int(np.argmin(self.ranks(weights)))


def adjusted_weights(weights: FloatArray, index: int, value: float) -> FloatArray:
    """Fixe w_k et réajuste les autres : w_j' = w_j (1 − w_k') / (1 − w_k).

    Si w_k vaut 1, les autres poids sont nuls : le reste est partagé également.
    """
    remaining = 1.0 - weights[index]
    size = weights.size
    if remaining > 1e-12:
        result = weights * (1.0 - value) / remaining
    else:
        result = np.full(size, (1.0 - value) / max(size - 1, 1))
    result[index] = value
    return result


@dataclass(frozen=True, slots=True, eq=False)
class WeightSweep:
    """Rang de chaque alternative selon la valeur d'un poids."""

    criterion_id: str
    criterion_name: str
    base_weight: float
    values: FloatArray
    ranks: NDArray[np.int64]


@dataclass(frozen=True, slots=True)
class CriticalThreshold:
    """Plus petite variation d'un poids qui change l'alternative classée 1re."""

    criterion_id: str
    criterion_name: str
    base_weight: float
    critical_weight: float
    competitor_id: str
    competitor_name: str

    @property
    def delta(self) -> float:
        """Variation nécessaire, en points de poids."""
        return self.critical_weight - self.base_weight

    @property
    def relative_delta(self) -> float | None:
        """Variation en pourcentage du poids initial ; inconnue pour un poids nul."""
        if self.base_weight == 0:
            return None
        return 100.0 * self.delta / self.base_weight

    @property
    def increases(self) -> bool:
        """Indique si le basculement vient d'une hausse du poids."""
        return self.delta > 0


class SensitivityAnalyzer:
    """Fait varier un poids à la fois."""

    def __init__(self, ranker: Ranker, weights: FloatArray) -> None:
        self._ranker = ranker
        self._problem = ranker.problem
        self._weights = np.asarray(weights, dtype=np.float64)

    def sweep(self, criterion_index: int, step: float = DEFAULT_STEP) -> WeightSweep:
        """Calcule les rangs pour chaque valeur du poids de 0 à 1."""
        values = np.linspace(0.0, 1.0, round(1 / step) + 1)
        ranks = np.array(
            [
                self._ranker.ranks(adjusted_weights(self._weights, criterion_index, value))
                for value in values
            ]
        )
        return WeightSweep(
            self._problem.criterion_ids[criterion_index],
            self._problem.criterion_names[criterion_index],
            float(self._weights[criterion_index]),
            values,
            ranks,
        )

    def critical_threshold(
        self,
        criterion_index: int,
        step: float = DEFAULT_STEP,
    ) -> CriticalThreshold | None:
        """Cherche le seuil le plus proche, vers le haut et vers le bas ; ``None`` s'il n'y en a pas."""
        leader = self._ranker.winner(self._weights)
        base = float(self._weights[criterion_index])
        candidates = [
            found
            for bound in (0.0, 1.0)
            if (found := self._first_change(criterion_index, leader, base, bound, step)) is not None
        ]
        if not candidates:
            return None
        critical = min(candidates, key=lambda value: abs(value - base))
        ranks = self._ranker.ranks(adjusted_weights(self._weights, criterion_index, critical))
        competitor = int(np.argmin(ranks))
        return CriticalThreshold(
            self._problem.criterion_ids[criterion_index],
            self._problem.criterion_names[criterion_index],
            base,
            critical,
            self._problem.alternative_ids[competitor],
            self._problem.alternative_names[competitor],
        )

    def most_critical(self, step: float = DEFAULT_STEP) -> CriticalThreshold | None:
        """Renvoie le poids dont la plus petite variation change l'alternative 1re."""
        thresholds = self.all_thresholds(step)
        return min(thresholds, key=lambda item: abs(item.delta), default=None)

    def all_thresholds(self, step: float = DEFAULT_STEP) -> list[CriticalThreshold]:
        """Renvoie le seuil de chaque critère qui en possède un."""
        thresholds = [
            self.critical_threshold(index, step) for index in range(self._weights.size)
        ]
        return [item for item in thresholds if item is not None]

    def _is_leader(self, criterion_index: int, value: float, leader: int) -> bool:
        ranks = self._ranker.ranks(adjusted_weights(self._weights, criterion_index, value))
        return bool(ranks[leader] == 1)

    def _first_change(
        self,
        criterion_index: int,
        leader: int,
        base: float,
        bound: float,
        step: float,
    ) -> float | None:
        """Parcourt la grille jusqu'à ``bound``, puis affine le seuil par dichotomie."""
        count = round(abs(bound - base) / step)
        grid = list(np.linspace(base, bound, count + 1)[1:]) if count else []
        if not grid or grid[-1] != bound:
            grid.append(bound)
        stable = base
        for value in grid:
            if not self._is_leader(criterion_index, float(value), leader):
                low, high = stable, float(value)
                for _ in range(_BISECTIONS):
                    middle = (low + high) / 2
                    if self._is_leader(criterion_index, middle, leader):
                        low = middle
                    else:
                        high = middle
                return high
            stable = float(value)
        return None


@dataclass(frozen=True, slots=True, eq=False)
class ParameterSweep:
    """Rang de chaque alternative selon la valeur d'un paramètre."""

    parameter: str
    labels: tuple[str, ...]
    ranks: NDArray[np.int64]
    skipped: tuple[str, ...] = ()


def sweep_method_parameter(
    method: MCDAMethod,
    problem: DecisionProblem,
    weights: FloatArray,
    config: MethodConfig | None,
    key: str,
    values: Sequence[Any],
) -> ParameterSweep:
    """Balaye un paramètre d'une méthode, par exemple c ou d pour ELECTRE."""
    base = config or method.default_config()
    ranks = [
        competition_ranks(
            method.prepare(problem, replace(base, params={**base.params, key: value}))(weights)
        )
        for value in values
    ]
    return ParameterSweep(key, tuple(str(value) for value in values), np.array(ranks))


def sweep_normalization(
    method: MCDAMethod,
    problem: DecisionProblem,
    weights: FloatArray,
    config: MethodConfig | None,
) -> ParameterSweep:
    """Compare les techniques de normalisation ; une technique impossible est écartée."""
    base = config or method.default_config()
    labels: list[str] = []
    skipped: list[str] = []
    ranks: list[NDArray[np.int64]] = []
    for technique in NormalizationTechnique:
        try:
            scorer = method.prepare(problem, replace(base, normalization=technique))
        except ComputationError:
            skipped.append(technique.value)
            continue
        labels.append(technique.value)
        ranks.append(competition_ranks(scorer(weights)))
    return ParameterSweep("normalization", tuple(labels), np.array(ranks), tuple(skipped))


def sweep_hurwicz(matrix: PayoffMatrix, alphas: Sequence[float]) -> ParameterSweep:
    """Balaye le coefficient α de Hurwicz."""
    ranks = [HurwiczCriterion(alpha).evaluate(matrix).ranks for alpha in alphas]
    return ParameterSweep("alpha", tuple(str(alpha) for alpha in alphas), np.array(ranks))
