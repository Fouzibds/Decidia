"""Comparaison et agrégation : section 7.9, exemples calculés à la main."""

from __future__ import annotations

import numpy as np
import pytest

from decidia.core.analysis import (
    Aggregation,
    ComparisonEngine,
    MethodAdvisor,
    RankAggregator,
    spearman,
)
from decidia.core.errors import ComputationError
from decidia.core.mcda import SAWMethod, TOPSISMethod
from decidia.core.problem import DecisionProblem
from decidia.models import (
    CriterionKind,
    DecisionProject,
    Direction,
    PayoffMatrix,
    QualitativeScale,
)
from decidia.models.results import MethodResult


def _result(method: str, ranks: tuple[int, ...], scores: tuple[float, ...] | None = None):
    ids = tuple(f"A{index + 1}" for index in range(len(ranks)))
    return MethodResult(
        method,
        method.upper(),
        ids,
        ids,
        scores if scores is not None else tuple(float(-rank) for rank in ranks),
        ranks,
    )


def test_spearman_without_ties_matches_the_textbook_formula() -> None:
    # ρ = 1 − 6 Σ d² / (n (n² − 1)) : d = (1, −1, 1, −1), Σ d² = 4, n = 4 → 1 − 24/60 = 0,6.
    first, second = np.array([1, 2, 3, 4]), np.array([2, 1, 4, 3])
    assert spearman(first, second) == pytest.approx(0.6)


def test_spearman_limits() -> None:
    ranks = np.array([1, 2, 3])
    assert spearman(ranks, ranks) == pytest.approx(1)
    assert spearman(ranks, ranks[::-1]) == pytest.approx(-1)


def test_spearman_with_ties_by_hand() -> None:
    # Rangs moyens x = (1, 2,5, 2,5), y = (1, 2, 3).
    # Centrés : (−1, 0,5, 0,5) et (−1, 0, 1). Covariance 1,5 ; normes √1,5 et √2.
    expected = 1.5 / (1.5**0.5 * 2**0.5)
    assert spearman(np.array([1, 2, 2]), np.array([1, 2, 3])) == pytest.approx(expected)


def test_spearman_when_undefined() -> None:
    assert spearman(np.array([1, 1]), np.array([1, 1])) == 1
    assert spearman(np.array([1, 1]), np.array([1, 2])) == 0


RANKS = np.array([[1, 2, 1], [2, 1, 3], [3, 3, 2]])  # alternatives × méthodes


def test_borda_by_hand() -> None:
    # Points m − rang, m = 3 : A1 = 2 + 1 + 2 ; A2 = 1 + 2 + 0 ; A3 = 0 + 0 + 1.
    result = RankAggregator().borda(RANKS)
    assert result.scores.tolist() == [5, 3, 1]
    assert result.ranks.tolist() == [1, 2, 3]


def test_mean_rank_by_hand() -> None:
    result = RankAggregator().mean_rank(RANKS)
    assert result.scores == pytest.approx(np.array([4 / 3, 2, 8 / 3]))
    assert result.ranks.tolist() == [1, 2, 3]


def test_majority_by_hand() -> None:
    # A1 bat A2 (2 voix contre 1) et A3 (3 contre 0) ; A2 bat A3 (2 contre 1).
    result = RankAggregator().majority(RANKS)
    assert result.scores.tolist() == [2, 0, -2]
    assert result.ranks.tolist() == [1, 2, 3]


def test_condorcet_winner_comes_first_even_against_borda() -> None:
    # 3 méthodes sur 5 : A1 > A2 > A3 ; 2 méthodes sur 5 : A2 > A3 > A1.
    # Condorcet : A1 (3 voix contre 2 face à chacun). Borda : A2 (1×3 + 2×2 = 7 contre 6).
    ranks = np.array([[1, 1, 1, 3, 3], [2, 2, 2, 1, 1], [3, 3, 3, 2, 2]])
    aggregator = RankAggregator()
    assert aggregator.majority(ranks).ranks[0] == 1
    assert aggregator.borda(ranks).ranks[1] == 1


def test_condorcet_cycle_is_settled_by_borda_without_crashing() -> None:
    # Cycle : A1 > A2 > A3 > A1 ; tout le monde a 0 en Copeland et le même Borda.
    ranks = np.array([[1, 3, 2], [2, 1, 3], [3, 2, 1]])
    assert RankAggregator().majority(ranks).ranks.tolist() == [1, 1, 1]


def test_majority_ties_are_broken_by_borda() -> None:
    # A1 et A2 à égalité entre eux (2 voix chacun) et tous deux vainqueurs de A3 : Copeland 1 et 1.
    # Borda : A1 = 2 + 2 + 1 + 1 = 6 ; A2 = 1 + 0 + 2 + 2 = 5. A1 passe donc devant.
    ranks = np.array([[1, 1, 2, 2], [2, 3, 1, 1], [3, 2, 3, 3]])
    result = RankAggregator().majority(ranks)
    assert result.scores.tolist() == [1, 1, -2]
    assert result.ranks.tolist() == [1, 2, 3]


def test_majority_full_tie_stays_a_tie() -> None:
    ranks = np.array([[1, 2], [2, 1], [3, 3]])
    assert RankAggregator().majority(ranks).ranks.tolist() == [1, 1, 3]


def test_mean_score_by_hand() -> None:
    # Méthode 1 : (10, 20, 30) → (0 ; 0,5 ; 1). Méthode 2 : (1, 1, 1) → (1, 1, 1).
    scores = np.array([[10.0, 1.0], [20.0, 1.0], [30.0, 1.0]])
    result = RankAggregator().mean_score(scores)
    assert result.scores == pytest.approx(np.array([0.5, 0.75, 1]))
    assert result.ranks.tolist() == [3, 2, 1]


def test_comparison_table() -> None:
    results = [
        _result("m1", (1, 2, 3)),
        _result("m2", (2, 1, 3)),
        _result("m3", (1, 3, 2)),
    ]
    comparison = ComparisonEngine().compare(results)
    assert comparison.ranks.tolist() == [[1, 2, 1], [2, 1, 3], [3, 3, 2]]
    assert comparison.method_labels == ("M1", "M2", "M3")
    assert comparison.global_ranking().aggregation is Aggregation.BORDA
    assert set(comparison.aggregations) == set(Aggregation)
    assert comparison.first_rank_share(0) == pytest.approx(2 / 3)
    assert comparison.correlations[0, 0] == 1
    assert comparison.correlations[0, 1] == pytest.approx(0.5)
    assert comparison.correlations[1, 0] == comparison.correlations[0, 1]


def test_mean_correlation() -> None:
    same = ComparisonEngine().compare([_result("m1", (1, 2)), _result("m2", (1, 2))])
    assert same.mean_correlation == pytest.approx(1)
    alone = ComparisonEngine().compare([_result("m1", (1, 2))])
    assert alone.mean_correlation == 1


def test_compare_with_real_methods() -> None:
    problem = DecisionProblem.from_arrays([[1, 8], [5, 2]], [True, False])
    weights = np.array([0.5, 0.5])
    results = [SAWMethod().run(problem, weights), TOPSISMethod().run(problem, weights)]
    assert ComparisonEngine().compare(results).global_ranking().ranks.tolist() == [2, 1]


def test_compare_refuses_inconsistent_inputs() -> None:
    with pytest.raises(ComputationError):
        ComparisonEngine().compare([])
    with pytest.raises(ComputationError):
        ComparisonEngine().compare([_result("m1", (1, 2)), _result("m2", (1, 2, 3))])


def _advisor_project(values: list[list[float]]) -> DecisionProject:
    project = DecisionProject()
    for name in ("a", "b"):
        project.add_alternative(name)
    for index in range(len(values[0])):
        project.add_criterion(f"c{index}", direction=Direction.MAXIMIZE)
    for row, alternative in zip(values, project.alternatives, strict=True):
        for value, criterion in zip(row, project.criteria, strict=True):
            project.set_cell(alternative.id, criterion.id, value)
    return project


def _suggested(project: DecisionProject) -> set[str]:
    return {key for item in MethodAdvisor().suggest(project) for key in item.methods}


def test_advisor_quantitative_and_homogeneous() -> None:
    suggestions = MethodAdvisor().suggest(_advisor_project([[1, 2], [3, 4]]))
    assert suggestions[0].methods == ("saw", "topsis")
    assert suggestions[1].methods == ("ahp",)


def test_advisor_heterogeneous_scales_prefer_outranking() -> None:
    suggestions = MethodAdvisor().suggest(_advisor_project([[1, 20000], [3, 40000]]))
    assert suggestions[0].methods == ("ahp",)
    assert "hétérogènes" in suggestions[1].reason


def test_advisor_qualitative_criteria_prefer_outranking() -> None:
    project = _advisor_project([[1, 2], [3, 4]])
    scale = QualitativeScale.from_pairs([("Bas", 1), ("Haut", 2)])
    project.update_criterion("C1", kind=CriterionKind.QUALITATIVE, scale=scale)
    assert "saw" not in _suggested(project)


def test_advisor_many_criteria_exclude_ahp() -> None:
    project = _advisor_project([[1] * 8, [2] * 8])
    assert "ahp" not in _suggested(project)


def test_advisor_uncertainty_branches() -> None:
    project = _advisor_project([[1, 2], [3, 4]])
    project.set_payoff_matrix(PayoffMatrix(["A1"], ["E1"], [[1.0]]))
    assert "wald" in _suggested(project)
    project.set_payoff_matrix(PayoffMatrix(["A1"], ["E1"], [[1.0]], probabilities=[1.0]))
    assert "expected_value" in _suggested(project)


def test_advisor_tolerates_incomplete_data() -> None:
    project = DecisionProject()
    project.add_alternative("a")
    project.add_criterion("c")
    project.set_cell("A1", "C1", "abc")
    assert MethodAdvisor().suggest(project)
