"""Monte-Carlo : section 7.10 et exigence de performance ENF-06."""

from __future__ import annotations

import time

import numpy as np
import pytest

from decidia.core.analysis import (
    MonteCarloSimulator,
    Ranker,
    SimulationCancelled,
)
from decidia.core.errors import ComputationError
from decidia.core.mcda import SAWMethod
from decidia.core.problem import DecisionProblem
from decidia.core.registry import default_registry

BALANCED = DecisionProblem.from_arrays([[10, 0], [0, 10]], [True, True])


def test_sampling_is_bounded_and_normalized() -> None:
    weights = np.array([0.5, 0.3, 0.2])
    samples = MonteCarloSimulator(500, 0.2).sample(weights)
    assert samples.shape == (500, 3)
    assert samples.sum(axis=1) == pytest.approx(np.ones(500))
    # Rapport maximal entre deux poids perturbés de ± 20 % : 1,2 / 0,8.
    assert (samples[:, 0] / samples[:, 1]).max() <= 0.5 / 0.3 * 1.5 + 1e-9


def test_same_seed_gives_the_same_result() -> None:
    ranker = Ranker(BALANCED, [SAWMethod()])
    weights = np.array([0.55, 0.45])
    first = MonteCarloSimulator(200, seed=7).run(ranker, weights)
    second = MonteCarloSimulator(200, seed=7).run(ranker, weights)
    assert first.stability == second.stability
    assert np.array_equal(first.acceptability, second.acceptability)


def test_different_seeds_are_independent() -> None:
    weights = np.array([0.5, 0.3, 0.2])
    first, second = MonteCarloSimulator(10, seed=1), MonteCarloSimulator(10, seed=2)
    assert not np.array_equal(first.sample(weights), second.sample(weights))


def test_dominant_alternative_is_fully_stable() -> None:
    problem = DecisionProblem.from_arrays([[9, 9], [1, 1]], [True, True])
    result = MonteCarloSimulator(100).run(Ranker(problem, [SAWMethod()]), np.array([0.5, 0.5]))
    assert result.stability == 1
    assert result.reference_index == 0
    assert result.acceptability.tolist() == [[1, 0], [0, 1]]


def test_stability_of_a_close_decision_by_hand() -> None:
    # S1 = w1, S2 = w2 avec w = (0,55 ; 0,45) perturbés de ± 20 %.
    # A1 perd si 0,55 u < 0,45 v, avec u, v uniformes sur [0,8 ; 1,2], soit u < (9/11) v.
    # Cette zone est un triangle d'aire (1,2 − 0,9778) × (0,9818 − 0,8) / 2 = 0,0202,
    # sur un carré d'aire 0,16 : la stabilité vaut 1 − 0,0202 / 0,16 ≈ 0,8737.
    ranker = Ranker(BALANCED, [SAWMethod()])
    result = MonteCarloSimulator(20000, seed=1).run(ranker, np.array([0.55, 0.45]))
    assert result.stability == pytest.approx(0.8737, abs=0.01)


def test_acceptability_rows_sum_to_one() -> None:
    problem = DecisionProblem.from_arrays([[1, 8], [5, 2], [3, 3]], [True, False])
    result = MonteCarloSimulator(100).run(Ranker(problem, [SAWMethod()]), np.array([0.5, 0.5]))
    assert result.acceptability.sum(axis=1) == pytest.approx(np.ones(3))


def test_zero_perturbation_keeps_the_reference() -> None:
    result = MonteCarloSimulator(10, 0.0).run(Ranker(BALANCED, [SAWMethod()]), np.array([0.6, 0.4]))
    assert result.stability == 1


def test_progress_is_reported_up_to_the_end() -> None:
    calls: list[tuple[int, int]] = []
    MonteCarloSimulator(60).run(
        Ranker(BALANCED, [SAWMethod()]),
        np.array([0.6, 0.4]),
        progress=lambda done, total: calls.append((done, total)),
    )
    assert calls[0] == (25, 60)
    assert calls[-1] == (60, 60)


def test_simulation_can_be_cancelled() -> None:
    with pytest.raises(SimulationCancelled):
        MonteCarloSimulator(100).run(
            Ranker(BALANCED, [SAWMethod()]),
            np.array([0.6, 0.4]),
            cancelled=lambda: True,
        )


@pytest.mark.parametrize(
    ("simulations", "perturbation"),
    [(0, 0.2), (10, -0.1), (10, 1.0)],
)
def test_invalid_settings_are_refused(simulations: int, perturbation: float) -> None:
    with pytest.raises(ComputationError):
        MonteCarloSimulator(simulations, perturbation)


def test_zero_weights_are_refused() -> None:
    with pytest.raises(ComputationError):
        MonteCarloSimulator(10).run(Ranker(BALANCED, [SAWMethod()]), np.array([0.0, 0.0]))


def test_all_methods_on_the_largest_problem_meet_the_time_budget() -> None:
    rng = np.random.default_rng(3)
    problem = DecisionProblem.from_arrays(
        rng.uniform(1, 100, size=(50, 20)),
        [index % 2 == 0 for index in range(20)],
    )
    ranker = Ranker(problem, default_registry().methods)
    start = time.perf_counter()
    result = MonteCarloSimulator(1000).run(ranker, np.full(20, 1 / 20))
    assert time.perf_counter() - start < 10
    assert 0 <= result.stability <= 1
