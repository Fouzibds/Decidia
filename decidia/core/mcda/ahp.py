"""AHP : classement des alternatives, modes notation et complet (section 7.4)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, ClassVar, Final

import numpy as np

from decidia.core.mcda.base import MCDAMethod, ParameterSpec, Scorer, matrix_table, row_table
from decidia.core.normalization import get_normalizer
from decidia.core.problem import DecisionProblem, FloatArray
from decidia.core.weighting import consistency, eigenvector_priorities, to_array
from decidia.models import MethodConfig, NormalizationTechnique, PairwiseMatrix
from decidia.models.results import ResultTable

MODE_SCORING: Final = "scoring"
MODE_COMPLETE: Final = "complete"


class AHPMethod(MCDAMethod):
    """Score final = Σ w_j p_ij.

    En mode notation, p vient de la matrice normalisée par la somme. En mode
    complet, chaque colonne est le vecteur propre des comparaisons d'alternatives
    du critère, lues dans ``params["alternative_matrices"][id_critère]`` (une
    paire non renseignée vaut 1).
    """

    key = "ahp"
    label = "AHP"
    summary = "Priorités issues de comparaisons par paires ; adapté à peu de critères."
    default_normalization: ClassVar[NormalizationTechnique] = NormalizationTechnique.SUM
    uses_alternative_comparisons = True
    parameters = (
        ParameterSpec(
            "mode",
            "Mode de classement",
            MODE_SCORING,
            choices=((MODE_SCORING, "Notation"), (MODE_COMPLETE, "Complet")),
            help="Complet : comparer les alternatives deux à deux, conseillé jusqu'à 7.",
        ),
    )

    def _priorities(
        self,
        problem: DecisionProblem,
        config: MethodConfig | None,
    ) -> tuple[FloatArray, list[float]]:
        """Renvoie la matrice p_ij et le CR de chaque critère (mode complet seulement)."""
        if self.parameter(config, "mode") != MODE_COMPLETE:
            normalizer = get_normalizer(self.technique(config))
            return normalizer.normalize(problem.values, problem.maximize), []
        stored: Mapping[str, Any] = (config.params if config else {}).get(
            "alternative_matrices", {}
        )
        columns: list[FloatArray] = []
        ratios: list[float] = []
        for criterion_id in problem.criterion_ids:
            matrix = self._comparisons(problem, stored.get(criterion_id))
            vector, lambda_max = eigenvector_priorities(to_array(matrix, problem.alternative_ids))
            columns.append(vector)
            ratios.append(consistency(lambda_max, problem.shape[0])[1])
        return np.column_stack(columns), ratios

    @staticmethod
    def _comparisons(
        problem: DecisionProblem,
        data: Mapping[str, Any] | None,
    ) -> PairwiseMatrix:
        """Lit les comparaisons des alternatives présentes ; les autres sont ignorées."""
        matrix = PairwiseMatrix(problem.alternative_ids)
        if data is None:
            return matrix
        order = {item: index for index, item in enumerate(problem.alternative_ids)}
        for row, column, value in PairwiseMatrix.from_dict(data).judgements():
            if row in order and column in order:
                first, second = sorted((row, column), key=order.__getitem__)
                matrix.set(first, second, value if first == row else 1 / value)
        return matrix

    def prepare(self, problem: DecisionProblem, config: MethodConfig | None = None) -> Scorer:
        priorities, _ = self._priorities(problem, config)
        return lambda weights: priorities @ weights

    def tables(
        self,
        problem: DecisionProblem,
        weights: FloatArray,
        config: MethodConfig | None = None,
    ) -> list[ResultTable]:
        priorities, ratios = self._priorities(problem, config)
        rows, columns = problem.alternative_names, problem.criterion_names
        tables = [
            matrix_table("Priorités des alternatives par critère", rows, columns, priorities),
            matrix_table("Priorités pondérées", rows, columns, priorities * weights),
            matrix_table("Poids des critères", ("Poids",), columns, weights),
        ]
        if ratios:
            tables.append(
                row_table(
                    "Cohérence des comparaisons d'alternatives",
                    ("CR",),
                    columns,
                    [ratios],
                )
            )
        return tables
