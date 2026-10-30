"""TOPSIS : étapes de Hwang et Yoon (1981) ; référence : calcul manuel détaillé ci-dessous."""

from __future__ import annotations

from math import sqrt

import numpy as np
import pytest

from decidia.core.mcda import TOPSISMethod
from decidia.core.problem import DecisionProblem
from decidia.models import MethodConfig, NormalizationTechnique

# C1 à maximiser, C2 à minimiser, poids 0,5 chacun.
PROBLEM = DecisionProblem.from_arrays([[1, 2], [2, 1], [2, 2]], [True, False])
WEIGHTS = np.array([0.5, 0.5])


def test_reference_by_hand() -> None:
    # Normes : 3 et 3. v = (1/6, 1/3) ; (1/3, 1/6) ; (1/3, 1/3).
    # A⁺ = (1/3, 1/6), A⁻ = (1/6, 1/3).
    # A1 : D⁺ = √2/6, D⁻ = 0 → C = 0. A2 : D⁺ = 0, D⁻ = √2/6 → C = 1.
    # A3 : D⁺ = 1/6, D⁻ = 1/6 → C = 0,5.
    result = TOPSISMethod().run(PROBLEM, WEIGHTS)
    assert result.scores == pytest.approx((0, 1, 0.5), abs=1e-6)
    assert result.ranks == (3, 1, 2)


def test_intermediate_tables() -> None:
    result = TOPSISMethod().run(PROBLEM, WEIGHTS)
    titles = [table.title for table in result.tables]
    assert titles == [
        "Matrice normalisée",
        "Matrice pondérée",
        "Solutions idéales",
        "Distances et proximité",
    ]
    ideal, anti_ideal = result.tables[2].rows
    assert ideal == pytest.approx((1 / 3, 1 / 6))
    assert anti_ideal == pytest.approx((1 / 6, 1 / 3))
    assert result.tables[3].rows[0] == pytest.approx((sqrt(2) / 6, 0, 0))


@pytest.mark.parametrize("technique", NormalizationTechnique)
def test_every_normalization_respects_directions(technique: NormalizationTechnique) -> None:
    config = MethodConfig("topsis", technique)
    assert TOPSISMethod().run(PROBLEM, WEIGHTS, config).ranks == (3, 1, 2)


def test_identical_alternatives_are_tied_at_the_middle() -> None:
    problem = DecisionProblem.from_arrays([[1, 2], [1, 2]], [True, False])
    result = TOPSISMethod().run(problem, WEIGHTS)
    assert result.scores == pytest.approx((0.5, 0.5))
    assert result.ranks == (1, 1)
