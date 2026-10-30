"""SAW : formule de la section 7.2 ; référence : calculs manuels détaillés ci-dessous."""

from __future__ import annotations

import numpy as np
import pytest

from decidia.core.mcda import SAWMethod
from decidia.core.problem import DecisionProblem
from decidia.models import MethodConfig, NormalizationTechnique

# C1 à minimiser, C2 à maximiser, poids 0,6 et 0,4.
PROBLEM = DecisionProblem.from_arrays([[200, 3], [250, 5], [300, 9]], [False, True])
WEIGHTS = np.array([0.6, 0.4])


def test_min_max_reference() -> None:
    # r1 = (300 − x) / 100 = 1 ; 0,5 ; 0. r2 = (x − 3) / 6 = 0 ; 1/3 ; 1.
    # S = 0,6 ; 0,3 + 0,4/3 ; 0,4.
    result = SAWMethod().run(PROBLEM, WEIGHTS)
    assert result.scores == pytest.approx((0.6, 0.3 + 0.4 / 3, 0.4), abs=1e-6)
    assert result.ranks == (1, 2, 3)


def test_max_technique_reference() -> None:
    # r1 = 200 / x = 1 ; 0,8 ; 2/3. r2 = x / 9 = 1/3 ; 5/9 ; 1.
    # S = 0,6 + 0,4/3 ; 0,48 + 0,4 × 5/9 ; 0,4 + 0,4.
    config = MethodConfig("saw", NormalizationTechnique.MAX)
    result = SAWMethod().run(PROBLEM, WEIGHTS, config)
    expected = (0.6 + 0.4 / 3, 0.48 + 0.4 * 5 / 9, 0.8)
    assert result.scores == pytest.approx(expected, abs=1e-6)
    assert result.ranks == (2, 3, 1)


def test_tables_show_the_intermediate_steps() -> None:
    result = SAWMethod().run(PROBLEM, WEIGHTS)
    normalized, weighted = result.tables
    assert "Min-max" in normalized.title
    assert normalized.rows[1][1] == pytest.approx(1 / 3)
    assert weighted.rows[1][1] == pytest.approx(0.4 / 3)
    assert normalized.row_labels == ("A1", "A2", "A3")
    assert normalized.column_labels == ("C1", "C2")


def test_result_metadata() -> None:
    result = SAWMethod().run(PROBLEM, WEIGHTS)
    assert result.method == "saw"
    assert result.winners == ("A1",)
    assert result.parameters["normalization"] == "min_max"
    assert result.to_dict()["ranks"] == [1, 2, 3]
    assert result.to_dict()["tables"][0]["columns"] == ["C1", "C2"]
