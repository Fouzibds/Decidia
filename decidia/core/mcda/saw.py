"""SAW : somme pondérée (section 7.2)."""

from __future__ import annotations

from typing import ClassVar

from decidia.core.mcda.base import MCDAMethod, Scorer, matrix_table
from decidia.core.normalization import get_normalizer, oriented_matrix
from decidia.core.problem import DecisionProblem, FloatArray
from decidia.models import MethodConfig, NormalizationTechnique
from decidia.models.results import ResultTable


class SAWMethod(MCDAMethod):
    """S_i = Σ w_j r_ij, classement par score décroissant."""

    key = "saw"
    label = "SAW"
    summary = "Somme pondérée : simple et lisible, mais un point faible peut être compensé."
    default_normalization: ClassVar[NormalizationTechnique] = NormalizationTechnique.MIN_MAX

    def prepare(self, problem: DecisionProblem, config: MethodConfig | None = None) -> Scorer:
        matrix = oriented_matrix(problem.values, problem.maximize, self.technique(config))
        return lambda weights: matrix @ weights

    def tables(
        self,
        problem: DecisionProblem,
        weights: FloatArray,
        config: MethodConfig | None = None,
    ) -> list[ResultTable]:
        technique = self.technique(config)
        matrix = oriented_matrix(problem.values, problem.maximize, technique)
        label = get_normalizer(technique).label
        return [
            matrix_table(
                f"Matrice normalisée ({label})",
                problem.alternative_names,
                problem.criterion_names,
                matrix,
            ),
            matrix_table(
                "Matrice pondérée",
                problem.alternative_names,
                problem.criterion_names,
                matrix * weights,
            ),
        ]
