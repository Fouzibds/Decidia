"""Sensibilité : formules de la section 7.10, seuils calculés à la main."""

from __future__ import annotations

import numpy as np
import pytest

from decidia.core.analysis import (
    Ranker,
    SensitivityAnalyzer,
    adjusted_weights,
    sweep_hurwicz,
    sweep_method_parameter,
    sweep_normalization,
)
from decidia.core.errors import ComputationError
from decidia.core.mcda import ELECTREMethod, SAWMethod, TOPSISMethod
from decidia.core.problem import DecisionProblem
from decidia.core.registry import default_registry
from decidia.models import MethodConfig, NormalizationTechnique, PayoffMatrix

# Après min-max : A1 = (1, 0), A2 = (0, 1) ; donc S1 = w1 et S2 = w2.
CROSSING = DecisionProblem.from_arrays([[10, 0], [0, 10]], [True, True])


def test_adjusted_weights_formula_by_hand() -> None:
    # w = (0,5 ; 0,3 ; 0,2), w1' = 0,6 → w2' = 0,3 × 0,4 / 0,5 ; w3' = 0,2 × 0,4 / 0,5.
    result = adjusted_weights(np.array([0.5, 0.3, 0.2]), 0, 0.6)
    assert result == pytest.approx(np.array([0.6, 0.24, 0.16]))


def test_adjusted_weights_when_the_weight_was_one() -> None:
    result = adjusted_weights(np.array([1.0, 0.0, 0.0]), 0, 0.4)
    assert result == pytest.approx(np.array([0.4, 0.3, 0.3]))


@pytest.mark.parametrize("value", [0.0, 0.25, 1.0])
def test_adjusted_weights_always_sum_to_one(value: float) -> None:
    assert adjusted_weights(np.array([0.7, 0.2, 0.1]), 1, value).sum() == pytest.approx(1)


def test_ranker_single_method_keeps_its_ranks() -> None:
    ranker = Ranker(CROSSING, [SAWMethod()])
    assert ranker.ranks(np.array([0.7, 0.3])).tolist() == [1, 2]
    assert ranker.winner(np.array([0.3, 0.7])) == 1


def test_ranker_several_methods_use_borda() -> None:
    ranker = Ranker(CROSSING, [SAWMethod(), TOPSISMethod()])
    assert ranker.method_ranks(np.array([0.7, 0.3])).shape == (2, 2)
    assert ranker.ranks(np.array([0.7, 0.3])).tolist() == [1, 2]


def test_ranker_needs_a_method() -> None:
    with pytest.raises(ComputationError):
        Ranker(CROSSING, [])


def test_sweep_by_hand() -> None:
    analyzer = SensitivityAnalyzer(Ranker(CROSSING, [SAWMethod()]), np.array([0.7, 0.3]))
    sweep = analyzer.sweep(0, step=0.25)
    assert sweep.values.tolist() == [0, 0.25, 0.5, 0.75, 1]
    assert sweep.ranks[:, 0].tolist() == [2, 2, 1, 1, 1]
    assert sweep.criterion_name == "C1"
    assert sweep.base_weight == 0.7


def test_default_sweep_has_101_points() -> None:
    analyzer = SensitivityAnalyzer(Ranker(CROSSING, [SAWMethod()]), np.array([0.7, 0.3]))
    assert analyzer.sweep(0).values.size == 101


def test_critical_threshold_by_hand() -> None:
    # S1 = w1, S2 = 1 − w1 : A1 perd la tête quand w1 passe sous 0,5.
    analyzer = SensitivityAnalyzer(Ranker(CROSSING, [SAWMethod()]), np.array([0.7, 0.3]))
    threshold = analyzer.critical_threshold(0)
    assert threshold.critical_weight == pytest.approx(0.5, abs=1e-6)
    assert threshold.delta == pytest.approx(-0.2, abs=1e-6)
    assert threshold.relative_delta == pytest.approx(-100 * 0.2 / 0.7, abs=1e-4)
    assert threshold.competitor_id == "A2"
    assert not threshold.increases


def test_critical_threshold_upwards_by_hand() -> None:
    analyzer = SensitivityAnalyzer(Ranker(CROSSING, [SAWMethod()]), np.array([0.7, 0.3]))
    threshold = analyzer.critical_threshold(1)
    assert threshold.critical_weight == pytest.approx(0.5, abs=1e-6)
    assert threshold.increases


def test_critical_threshold_three_criteria_by_hand() -> None:
    # A1 = (1, 0, 0), A2 = (0, 1, 1) après min-max. w = (0,6 ; 0,3 ; 0,1).
    # En faisant varier w1 : S1 = w1, S2 = 1 − w1, seuil 0,5.
    # En faisant varier w2 : w1' = 0,6 (1 − w2') / 0,7. S1 = S2 ⇔ w1' = 0,5 ⇔ w2' = 5/12 ≈ 0,4167.
    problem = DecisionProblem.from_arrays([[1, 0, 0], [0, 1, 1]], [True, True, True])
    analyzer = SensitivityAnalyzer(Ranker(problem, [SAWMethod()]), np.array([0.6, 0.3, 0.1]))
    assert analyzer.critical_threshold(1).critical_weight == pytest.approx(5 / 12, abs=1e-6)
    assert analyzer.critical_threshold(0).critical_weight == pytest.approx(0.5, abs=1e-6)


def test_most_critical_picks_the_smallest_variation() -> None:
    problem = DecisionProblem.from_arrays([[1, 0, 0], [0, 1, 1]], [True, True, True])
    analyzer = SensitivityAnalyzer(Ranker(problem, [SAWMethod()]), np.array([0.6, 0.3, 0.1]))
    deltas = {item.criterion_id: abs(item.delta) for item in analyzer.all_thresholds()}
    assert analyzer.most_critical().criterion_id == min(deltas, key=deltas.get)


def test_a_dominant_alternative_has_no_threshold() -> None:
    problem = DecisionProblem.from_arrays([[9, 9], [1, 1]], [True, True])
    analyzer = SensitivityAnalyzer(Ranker(problem, [SAWMethod()]), np.array([0.5, 0.5]))
    assert analyzer.critical_threshold(0) is None
    assert analyzer.most_critical() is None


def test_relative_delta_of_a_zero_weight_is_unknown() -> None:
    analyzer = SensitivityAnalyzer(Ranker(CROSSING, [SAWMethod()]), np.array([1.0, 0.0]))
    threshold = analyzer.critical_threshold(1)
    assert threshold.critical_weight == pytest.approx(0.5, abs=1e-6)
    assert threshold.relative_delta is None


def test_a_weight_at_one_still_gets_a_threshold() -> None:
    analyzer = SensitivityAnalyzer(Ranker(CROSSING, [SAWMethod()]), np.array([1.0, 0.0]))
    assert analyzer.critical_threshold(0).critical_weight == pytest.approx(0.5, abs=1e-6)


@pytest.mark.parametrize("method", default_registry().methods, ids=lambda item: item.key)
def test_sweep_works_for_every_method(method) -> None:
    problem = DecisionProblem.from_arrays([[1, 8], [5, 2], [3, 3]], [True, False])
    analyzer = SensitivityAnalyzer(Ranker(problem, [method]), np.array([0.5, 0.5]))
    assert analyzer.sweep(0, step=0.1).ranks.shape == (11, 3)


def test_sweep_of_electre_thresholds_by_hand() -> None:
    # Voir test_electre : avec d = 0,3, seul A2 surclasse A3 ; avec c = 0,5 et d = 0,5, A1 aussi.
    problem = DecisionProblem.from_arrays([[10, 0], [5, 10], [0, 5]], [True, True])
    config = MethodConfig("electre", params={"c": 0.5, "d": 0.3})
    result = sweep_method_parameter(
        ELECTREMethod(), problem, np.array([0.6, 0.4]), config, "d", [0.3, 0.5]
    )
    assert result.ranks.tolist() == [[2, 1, 3], [1, 1, 3]]
    assert result.labels == ("0.3", "0.5")


def test_sweep_of_normalization_skips_impossible_techniques() -> None:
    problem = DecisionProblem.from_arrays([[0, 2], [1, 1]], [False, True])
    result = sweep_normalization(SAWMethod(), problem, np.array([0.5, 0.5]), None)
    assert result.labels == ("vector", "min_max")
    assert result.skipped == ("max", "sum")


def test_sweep_of_normalization_covers_all_techniques() -> None:
    problem = DecisionProblem.from_arrays([[1, 2], [2, 1]], [False, True])
    config = MethodConfig("topsis", NormalizationTechnique.MAX)
    result = sweep_normalization(TOPSISMethod(), problem, np.array([0.5, 0.5]), config)
    assert result.ranks.shape == (4, 2)


def test_sweep_of_hurwicz_by_hand() -> None:
    # Voir test_uncertainty_criteria : A3 pour α = 0,25 et A1 pour α = 0,5.
    matrix = PayoffMatrix(
        ["A1", "A2", "A3"],
        ["E1", "E2", "E3"],
        [[100.0, 50.0, -20.0], [60.0, 60.0, 10.0], [30.0, 30.0, 30.0]],
    )
    result = sweep_hurwicz(matrix, [0.25, 0.5])
    assert result.ranks[0].tolist() == [3, 2, 1]
    assert result.ranks[1].tolist() == [1, 2, 3]
