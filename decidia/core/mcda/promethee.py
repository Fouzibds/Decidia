"""PROMETHEE II : flux nets et classement complet (section 7.6)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from decidia.core.mcda.base import MCDAMethod, Scorer, matrix_table
from decidia.core.mcda.preference import build_preference
from decidia.core.problem import DecisionProblem, FloatArray
from decidia.models import MethodConfig
from decidia.models.results import ResultTable


@dataclass(frozen=True, slots=True)
class _Flows:
    aggregated: FloatArray
    leaving: FloatArray
    entering: FloatArray
    net: FloatArray


def _flows(preferences: FloatArray, weights: FloatArray) -> _Flows:
    aggregated = preferences @ weights
    others = max(preferences.shape[0] - 1, 1)
    leaving = aggregated.sum(axis=1) / others
    entering = aggregated.sum(axis=0) / others
    return _Flows(aggregated, leaving, entering, leaving - entering)


class PROMETHEEMethod(MCDAMethod):
    """Classe par flux net φ = φ⁺ − φ⁻.

    Chaque critère a sa fonction de préférence, lue dans
    ``params["criteria"][id_critère]`` ; la fonction usuelle est celle par défaut.
    La méthode travaille sur les écarts bruts, sans normalisation.
    """

    key = "promethee"
    label = "PROMETHEE II"
    summary = "Compare les alternatives deux à deux, avec une fonction de préférence par critère."
    uses_criterion_settings = True

    def default_config(self) -> MethodConfig:
        return MethodConfig(self.key, None, {"criteria": {}})

    @staticmethod
    def _preferences(problem: DecisionProblem, config: MethodConfig | None) -> FloatArray:
        """Renvoie P_j(a, b) pour chaque couple et chaque critère (tableau m × m × n)."""
        settings = (config.params if config else {}).get("criteria") or {}
        orientation = np.where(problem.maximize, 1.0, -1.0)
        gaps = (problem.values[:, None, :] - problem.values[None, :, :]) * orientation
        result = np.empty_like(gaps)
        for column, criterion_id in enumerate(problem.criterion_ids):
            function = build_preference(settings.get(criterion_id))
            result[:, :, column] = function(gaps[:, :, column])
        return result

    def prepare(self, problem: DecisionProblem, config: MethodConfig | None = None) -> Scorer:
        preferences = self._preferences(problem, config)
        return lambda weights: _flows(preferences, weights).net

    def tables(
        self,
        problem: DecisionProblem,
        weights: FloatArray,
        config: MethodConfig | None = None,
    ) -> list[ResultTable]:
        flows = _flows(self._preferences(problem, config), weights)
        names = problem.alternative_names
        return [
            matrix_table("Indices de préférence agrégés π(a, b)", names, names, flows.aggregated),
            matrix_table(
                "Flux",
                names,
                ("φ⁺", "φ⁻", "φ"),
                np.column_stack((flows.leaving, flows.entering, flows.net)),
            ),
        ]
