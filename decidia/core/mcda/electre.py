"""ELECTRE I : surclassement, noyau et score net (section 7.5)."""

from __future__ import annotations

from typing import ClassVar, Final

import numpy as np
from numpy.typing import NDArray

from decidia.core.mcda.base import (
    MCDAMethod,
    ParameterSpec,
    Scorer,
    matrix_table,
    row_table,
)
from decidia.core.normalization import oriented_matrix
from decidia.core.problem import DecisionProblem, FloatArray
from decidia.models import MethodConfig, NormalizationTechnique
from decidia.models.results import ResultTable

_EPSILON: Final = 1e-12


def _concordant(matrix: FloatArray) -> NDArray[np.float64]:
    """Renvoie, pour chaque couple (a, b), 1 sur les critères où a vaut au moins b."""
    differences = matrix[:, None, :] - matrix[None, :, :]
    return (differences >= -_EPSILON).astype(np.float64)


def _discordance(matrix: FloatArray) -> FloatArray:
    """D(a, b) : plus grand écart en faveur de b, rapporté à l'étendue du critère."""
    extent = matrix.max(axis=0) - matrix.min(axis=0)
    gaps = matrix[None, :, :] - matrix[:, None, :]
    relative = np.divide(gaps, extent, out=np.zeros_like(gaps), where=extent > 0)
    result = np.clip(relative, 0.0, None).max(axis=2)
    np.fill_diagonal(result, 0.0)
    return result


def _outranks(
    concordance: FloatArray,
    discordance: FloatArray,
    c: float,
    d: float,
) -> NDArray[np.bool_]:
    relation = (concordance >= c - _EPSILON) & (discordance <= d + _EPSILON)
    np.fill_diagonal(relation, False)
    return relation


class ELECTREMethod(MCDAMethod):
    """a surclasse b si C(a, b) ≥ c et D(a, b) ≤ d.

    ELECTRE I ne classe pas complètement : le rang vient du score net, soit le
    nombre d'alternatives surclassées moins le nombre de celles qui surclassent.
    """

    key = "electre"
    label = "ELECTRE I"
    summary = "Surclassement : un très mauvais score sur un critère n'est pas compensé."
    default_normalization: ClassVar[NormalizationTechnique] = NormalizationTechnique.MIN_MAX
    parameters = (
        ParameterSpec(
            "c",
            "Seuil de concordance c",
            0.70,
            0.0,
            1.0,
            help="Part minimale du poids des critères qui doit approuver le surclassement.",
        ),
        ParameterSpec(
            "d",
            "Seuil de discordance d",
            0.30,
            0.0,
            1.0,
            help="Plus grand désaccord toléré, rapporté à l'étendue du critère.",
        ),
    )

    def _matrix(self, problem: DecisionProblem, config: MethodConfig | None) -> FloatArray:
        return oriented_matrix(problem.values, problem.maximize, self.technique(config))

    def prepare(self, problem: DecisionProblem, config: MethodConfig | None = None) -> Scorer:
        matrix = self._matrix(problem, config)
        concordant = _concordant(matrix)
        discordance = _discordance(matrix)
        c, d = self.parameter(config, "c"), self.parameter(config, "d")

        def score(weights: FloatArray) -> FloatArray:
            relation = _outranks(concordant @ weights, discordance, c, d)
            return (relation.sum(axis=1) - relation.sum(axis=0)).astype(np.float64)

        return score

    def tables(
        self,
        problem: DecisionProblem,
        weights: FloatArray,
        config: MethodConfig | None = None,
    ) -> list[ResultTable]:
        matrix = self._matrix(problem, config)
        names = problem.alternative_names
        concordance = _concordant(matrix) @ weights
        np.fill_diagonal(concordance, 0.0)
        discordance = _discordance(matrix)
        relation = _outranks(
            concordance,
            discordance,
            self.parameter(config, "c"),
            self.parameter(config, "d"),
        )
        beaten, beaten_by = relation.sum(axis=1), relation.sum(axis=0)
        kernel = [
            [name, "Oui" if count == 0 else "Non"]
            for name, count in zip(names, beaten_by, strict=True)
        ]
        return [
            matrix_table("Matrice normalisée", names, problem.criterion_names, matrix),
            matrix_table("Matrice de concordance", names, names, concordance),
            matrix_table("Matrice de discordance", names, names, discordance),
            matrix_table("Matrice de surclassement", names, names, relation.astype(np.float64)),
            matrix_table(
                "Score net",
                names,
                ("Surclassées", "La surclassent", "Score net"),
                np.column_stack((beaten, beaten_by, beaten - beaten_by)).astype(np.float64),
            ),
            row_table("Noyau", names, ("Alternative", "Non surclassée"), kernel),
        ]
