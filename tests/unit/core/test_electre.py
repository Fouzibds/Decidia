"""ELECTRE I : Roy (1968), section 7.5 ; référence : calcul manuel détaillé ci-dessous.

Données : A1 (10, 0), A2 (5, 10), A3 (0, 5), deux critères à maximiser, poids 0,6 et 0,4.
Min-max : r = (1, 0), (0,5 ; 1), (0 ; 0,5).
C(1,2) = 0,6  C(2,1) = 0,4  C(1,3) = 0,6  C(3,1) = 0,4  C(2,3) = 1    C(3,2) = 0
D(1,2) = 1    D(2,1) = 0,5  D(1,3) = 0,5  D(3,1) = 1    D(2,3) = 0    D(3,2) = 0,5
"""

from __future__ import annotations

import numpy as np
import pytest

from decidia.core.mcda import ELECTREMethod
from decidia.core.problem import DecisionProblem
from decidia.models import MethodConfig, NormalizationTechnique

PROBLEM = DecisionProblem.from_arrays([[10, 0], [5, 10], [0, 5]], [True, True])
WEIGHTS = np.array([0.6, 0.4])


def _table(result, title: str):
    return next(table for table in result.tables if table.title == title)


def test_concordance_by_hand() -> None:
    result = ELECTREMethod().run(PROBLEM, WEIGHTS)
    rows = _table(result, "Matrice de concordance").rows
    assert rows[0] == pytest.approx((0, 0.6, 0.6))
    assert rows[1] == pytest.approx((0.4, 0, 1))
    assert rows[2] == pytest.approx((0.4, 0, 0))


def test_discordance_by_hand() -> None:
    result = ELECTREMethod().run(PROBLEM, WEIGHTS)
    rows = _table(result, "Matrice de discordance").rows
    assert rows[0] == pytest.approx((0, 1, 0.5))
    assert rows[1] == pytest.approx((0.5, 0, 0))
    assert rows[2] == pytest.approx((1, 0.5, 0))


def test_default_thresholds_by_hand() -> None:
    # c = 0,7 ; d = 0,3 : seul A2 surclasse A3. Noyau : A1 et A2.
    result = ELECTREMethod().run(PROBLEM, WEIGHTS)
    assert _table(result, "Matrice de surclassement").rows[1] == (0, 0, 1)
    assert result.scores == (0, 1, -1)
    assert result.ranks == (2, 1, 3)
    assert [row[1] for row in _table(result, "Noyau").rows] == ["Oui", "Oui", "Non"]


def test_custom_thresholds_by_hand() -> None:
    # c = 0,5 ; d = 0,5 : A1 et A2 surclassent A3 ; ils sont ex aequo.
    config = MethodConfig("electre", params={"c": 0.5, "d": 0.5})
    result = ELECTREMethod().run(PROBLEM, WEIGHTS, config)
    assert result.scores == (1, 1, -2)
    assert result.ranks == (1, 1, 3)


def test_net_score_table() -> None:
    result = ELECTREMethod().run(PROBLEM, WEIGHTS)
    assert _table(result, "Score net").rows[1] == (1, 0, 1)


def test_cost_criteria_are_oriented() -> None:
    # Même problème avec C1 inversé et à minimiser.
    problem = DecisionProblem.from_arrays([[0, 0], [5, 10], [10, 5]], [False, True])
    assert ELECTREMethod().run(problem, WEIGHTS).scores == (0, 1, -1)


def test_vector_normalization_is_oriented_too() -> None:
    problem = DecisionProblem.from_arrays([[1, 9], [2, 1]], [False, True])
    config = MethodConfig("electre", NormalizationTechnique.VECTOR)
    assert ELECTREMethod().run(problem, np.array([0.5, 0.5]), config).ranks == (1, 2)


def test_threshold_limits_are_inclusive() -> None:
    config = MethodConfig("electre", params={"c": 0.6, "d": 0.5})
    assert ELECTREMethod().run(PROBLEM, WEIGHTS, config).scores[0] == 1


def test_constant_criterion_never_discords() -> None:
    problem = DecisionProblem.from_arrays([[1, 5], [2, 5]], [True, True])
    result = ELECTREMethod().run(problem, np.array([0.5, 0.5]))
    assert _table(result, "Matrice de discordance").rows[0][1] == 1
    assert _table(result, "Matrice de discordance").rows[1][0] == 0


def test_default_config() -> None:
    assert ELECTREMethod().default_config().params == {"c": 0.70, "d": 0.30}
