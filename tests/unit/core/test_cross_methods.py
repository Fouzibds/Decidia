"""Cas limites de la section 13, appliqués à toutes les méthodes du catalogue."""

from __future__ import annotations

import time

import numpy as np
import pytest

from decidia.core.mcda import MCDAMethod
from decidia.core.problem import DecisionProblem
from decidia.core.registry import MethodRegistry, default_registry
from decidia.models import MethodConfig

METHODS = default_registry().methods
each_method = pytest.mark.parametrize("method", METHODS, ids=lambda item: item.key)


def test_catalogue_contains_the_five_methods() -> None:
    assert default_registry().keys == ("saw", "topsis", "ahp", "electre", "promethee")


def test_registry_refuses_duplicates_and_unknown_keys() -> None:
    registry = default_registry()
    with pytest.raises(ValueError):
        registry.register(METHODS[0])
    with pytest.raises(ValueError):
        registry.get("inconnue")
    assert "saw" in registry


def test_adding_a_method_needs_only_a_class() -> None:
    class ConstantMethod(MCDAMethod):
        key = "constant"
        label = "Constante"
        summary = "Exemple"

        def prepare(self, problem, config=None):
            return lambda weights: np.zeros(problem.shape[0])

        def tables(self, problem, weights, config=None):
            return []

    registry = MethodRegistry([ConstantMethod()])
    result = registry.get("constant").run(
        DecisionProblem.from_arrays([[1], [2]], [True]),
        np.array([1.0]),
    )
    assert result.ranks == (1, 1)


@each_method
def test_two_alternatives_two_criteria(method: MCDAMethod) -> None:
    problem = DecisionProblem.from_arrays([[1, 2], [3, 1]], [True, False])
    result = method.run(problem, np.array([0.5, 0.5]))
    assert result.ranks in ((1, 2), (2, 1), (1, 1))
    assert all(np.isfinite(result.scores))


@each_method
def test_large_problem_stays_fast(method: MCDAMethod) -> None:
    rng = np.random.default_rng(3)
    values = rng.uniform(1, 100, size=(50, 20))
    problem = DecisionProblem.from_arrays(values, [index % 2 == 0 for index in range(20)])
    start = time.perf_counter()
    result = method.run(problem, np.full(20, 1 / 20))
    assert time.perf_counter() - start < 2
    assert sorted(set(result.ranks))[0] == 1


@each_method
def test_identical_alternatives_are_tied(method: MCDAMethod) -> None:
    problem = DecisionProblem.from_arrays([[3, 5], [3, 5], [1, 9]], [True, False])
    result = method.run(problem, np.array([0.5, 0.5]))
    assert result.scores[0] == pytest.approx(result.scores[1])
    assert result.ranks[0] == result.ranks[1]


@each_method
@pytest.mark.parametrize("weights", [[0.5, 0.5], [1.0, 0.0], [0.0, 1.0], [0.9, 0.1]])
def test_a_dominant_alternative_is_first_everywhere(
    method: MCDAMethod, weights: list[float]
) -> None:
    problem = DecisionProblem.from_arrays([[9, 1], [5, 4], [2, 6], [3, 5]], [True, False])
    assert method.run(problem, np.array(weights)).ranks[0] == 1


@each_method
def test_constant_criterion_does_not_crash(method: MCDAMethod) -> None:
    problem = DecisionProblem.from_arrays([[1, 7], [2, 7], [3, 7]], [True, False])
    result = method.run(problem, np.array([0.6, 0.4]))
    assert all(np.isfinite(result.scores))
    assert result.ranks[2] == 1


@each_method
def test_zero_weight_removes_the_influence_of_a_criterion(method: MCDAMethod) -> None:
    first = DecisionProblem.from_arrays([[1, 7], [2, 1], [3, 4]], [True, True])
    second = DecisionProblem.from_arrays([[1, 2], [2, 8], [3, 1]], [True, True])
    weights = np.array([1.0, 0.0])
    if method.key == "electre":
        pytest.skip("La discordance de ELECTRE compte aussi les critères de poids nul.")
    assert method.run(first, weights).ranks == method.run(second, weights).ranks


@each_method
def test_one_weight_at_one_follows_that_criterion(method: MCDAMethod) -> None:
    problem = DecisionProblem.from_arrays([[1, 7], [2, 1], [3, 4]], [True, True])
    assert method.run(problem, np.array([1.0, 0.0])).ranks[2] == 1


@each_method
@pytest.mark.parametrize("scale", [1e9, 1e-9])
def test_extreme_magnitudes_keep_the_ranking(method: MCDAMethod, scale: float) -> None:
    values = np.array([[1.0, 8.0], [2.0, 4.0], [3.0, 2.0]])
    weights = np.array([0.5, 0.5])
    base = method.run(DecisionProblem.from_arrays(values, [True, False]), weights)
    scaled = method.run(DecisionProblem.from_arrays(values * scale, [True, False]), weights)
    assert scaled.ranks == base.ranks
    assert all(np.isfinite(scaled.scores))


@pytest.mark.parametrize("method", [METHODS[0], METHODS[1], METHODS[3], METHODS[4]], ids=str)
def test_zero_on_a_cost_is_fine_with_default_techniques(method: MCDAMethod) -> None:
    problem = DecisionProblem.from_arrays([[0, 2], [1, 1]], [False, True])
    assert all(np.isfinite(method.run(problem, np.array([0.5, 0.5])).scores))


@each_method
def test_scorer_matches_the_full_run(method: MCDAMethod) -> None:
    problem = DecisionProblem.from_arrays([[1, 8, 3], [2, 4, 9], [3, 2, 1]], [True, False, True])
    weights = np.array([0.5, 0.3, 0.2])
    scorer = method.prepare(problem, method.default_config())
    assert tuple(scorer(weights)) == pytest.approx(method.run(problem, weights).scores)


@each_method
def test_every_result_is_transparent(method: MCDAMethod) -> None:
    problem = DecisionProblem.from_arrays([[1, 8], [2, 4]], [True, False])
    result = method.run(problem, np.array([0.5, 0.5]), method.default_config())
    assert result.tables
    assert isinstance(method.default_config(), MethodConfig)
    assert method.summary
