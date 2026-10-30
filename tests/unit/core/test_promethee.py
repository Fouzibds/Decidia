"""PROMETHEE II : Brans et Vincke (1985), section 7.6 ; référence : calculs manuels ci-dessous."""

from __future__ import annotations

from math import exp

import numpy as np
import pytest

from decidia.core.mcda import PROMETHEEMethod
from decidia.core.mcda.preference import (
    PREFERENCE_CLASSES,
    GaussianPreference,
    LevelPreference,
    LinearPreference,
    UShapePreference,
    UsualPreference,
    VShapePreference,
    build_preference,
)
from decidia.core.problem import DecisionProblem
from decidia.models import MethodConfig, PreferenceKind

PROBLEM = DecisionProblem.from_arrays([[10, 0], [5, 10], [0, 5]], [True, True])
WEIGHTS = np.array([0.6, 0.4])
GAPS = np.array([-1.0, 0.0, 1.0, 2.0, 3.0, 4.0])


def test_usual_function_by_hand() -> None:
    assert UsualPreference()(GAPS).tolist() == [0, 0, 1, 1, 1, 1]


def test_u_shape_function_by_hand() -> None:
    assert UShapePreference(2)(GAPS).tolist() == [0, 0, 0, 0, 1, 1]


def test_v_shape_function_by_hand() -> None:
    assert VShapePreference(2)(GAPS).tolist() == [0, 0, 0.5, 1, 1, 1]


def test_v_shape_with_zero_threshold_is_the_usual_function() -> None:
    assert VShapePreference(0)(GAPS).tolist() == UsualPreference()(GAPS).tolist()


def test_level_function_by_hand() -> None:
    assert LevelPreference(1, 3)(GAPS).tolist() == [0, 0, 0, 0.5, 0.5, 1]


def test_linear_function_by_hand() -> None:
    assert LinearPreference(1, 3)(GAPS).tolist() == [0, 0, 0, 0.5, 1, 1]


def test_linear_with_equal_thresholds_is_the_u_shape() -> None:
    assert LinearPreference(2, 2)(GAPS).tolist() == UShapePreference(2)(GAPS).tolist()


def test_gaussian_function_by_hand() -> None:
    # 1 − exp(−d² / 2s²) avec s = 1.
    expected = [0, 0, 1 - exp(-0.5), 1 - exp(-2), 1 - exp(-4.5), 1 - exp(-8)]
    assert GaussianPreference(1)(GAPS) == pytest.approx(np.array(expected))


def test_six_functions_exist() -> None:
    assert set(PREFERENCE_CLASSES) == set(PreferenceKind)


@pytest.mark.parametrize(
    ("settings", "expected"),
    [
        (None, UsualPreference),
        ({}, UsualPreference),
        ({"function": "usual"}, UsualPreference),
        ({"function": "u_shape", "q": 1}, UShapePreference),
        ({"function": "v_shape", "p": 1}, VShapePreference),
        ({"function": "level", "q": 1, "p": 2}, LevelPreference),
        ({"function": "linear", "q": 1, "p": 2}, LinearPreference),
        ({"function": "gaussian", "s": 1}, GaussianPreference),
    ],
)
def test_build_preference(settings: dict | None, expected: type) -> None:
    assert isinstance(build_preference(settings), expected)


def test_flows_by_hand() -> None:
    # Fonction usuelle : π(1,2) = 0,6 ; π(2,1) = 0,4 ; π(1,3) = 0,6 ; π(3,1) = 0,4 ;
    # π(2,3) = 1 ; π(3,2) = 0. Flux sortants 0,6 ; 0,7 ; 0,2. Entrants 0,4 ; 0,3 ; 0,8.
    result = PROMETHEEMethod().run(PROBLEM, WEIGHTS)
    assert result.scores == pytest.approx((0.2, 0.4, -0.6), abs=1e-6)
    assert result.ranks == (2, 1, 3)
    pi, flows = result.tables
    assert pi.rows[1] == pytest.approx((0.4, 0, 1))
    assert flows.rows[0] == pytest.approx((0.6, 0.4, 0.2))


def test_cost_direction_is_applied_by_hand() -> None:
    # Sur un seul critère à minimiser, la plus petite valeur l'emporte.
    problem = DecisionProblem.from_arrays([[1], [2]], [False])
    assert PROMETHEEMethod().run(problem, np.array([1.0])).scores == (1, -1)


def test_settings_apply_per_criterion_by_hand() -> None:
    # C1 en V (p = 10), C2 usuelle.
    # P1 : (1,2) = 0,5 ; (1,3) = 1 ; (2,3) = 0,5. P2 : (2,1) = (2,3) = (3,1) = 1.
    # π(1,2) = 0,3 ; π(2,1) = 0,4 ; π(1,3) = 0,6 ; π(3,1) = 0,4 ; π(2,3) = 0,7 ; π(3,2) = 0.
    # φ⁺ = 0,45 ; 0,55 ; 0,2. φ⁻ = 0,4 ; 0,15 ; 0,65.
    config = MethodConfig(
        "promethee",
        params={"criteria": {"C1": {"function": "v_shape", "p": 10}}},
    )
    result = PROMETHEEMethod().run(PROBLEM, WEIGHTS, config)
    assert result.scores == pytest.approx((0.05, 0.4, -0.45), abs=1e-6)


def test_net_flows_sum_to_zero() -> None:
    assert sum(PROMETHEEMethod().run(PROBLEM, WEIGHTS).scores) == pytest.approx(0)


def test_single_alternative_does_not_divide_by_zero() -> None:
    problem = DecisionProblem.from_arrays([[1, 2]], [True, True])
    assert PROMETHEEMethod().run(problem, WEIGHTS).scores == (0,)


def test_default_config_uses_the_usual_function() -> None:
    config = PROMETHEEMethod().default_config()
    assert config.params == {"criteria": {}}
    assert config.normalization is None
