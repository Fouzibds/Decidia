"""Pondération : directe, AHP (Saaty, 1980), entropie (Shannon) et ROC (Barron et Barrett, 1996)."""

from __future__ import annotations

from math import log

import numpy as np
import pytest

from decidia.core.errors import ComputationError
from decidia.core.problem import DecisionProblem
from decidia.core.weighting import (
    AHPWeighting,
    DirectWeighting,
    EntropyWeighting,
    ROCWeighting,
    consistency,
    eigenvector_priorities,
    geometric_priorities,
    pair_deviations,
    random_index,
    to_array,
)
from decidia.models import PairwiseMatrix, WeightingMethod


def _pairwise(*judgements: float) -> PairwiseMatrix:
    """Crée une matrice 3 × 3 à partir de a12, a13, a23."""
    matrix = PairwiseMatrix(["C1", "C2", "C3"])
    for (row, column), value in zip(
        (("C1", "C2"), ("C1", "C3"), ("C2", "C3")), judgements, strict=True
    ):
        matrix.set(row, column, value)
    return matrix


def test_direct_keeps_values() -> None:
    result = DirectWeighting().compute({"C1": 0.7, "C2": 0.5})
    assert result.weights == {"C1": 0.7, "C2": 0.5}
    assert result.method is WeightingMethod.DIRECT


def test_direct_reads_percentages() -> None:
    assert DirectWeighting(percent=True).compute({"C1": 25}).weights == {"C1": 0.25}


def test_ahp_consistent_matrix_by_hand() -> None:
    # a12 = 2, a13 = 4, a23 = 2 : parfaitement cohérente, w = (4/7, 2/7, 1/7), λ = 3.
    result = AHPWeighting().compute(_pairwise(2, 4, 2))
    assert list(result.weights.values()) == pytest.approx([4 / 7, 2 / 7, 1 / 7], abs=1e-9)
    assert result.lambda_max == pytest.approx(3, abs=1e-9)
    assert result.consistency_index == pytest.approx(0, abs=1e-9)
    assert result.consistency_ratio == pytest.approx(0, abs=1e-9)
    assert result.inconsistent_pairs == ()


def test_ahp_three_by_three_closed_form() -> None:
    # Pour n = 3, le polynôme caractéristique donne λ_max = 1 + x + 1/x avec
    # x = (a12 a23 / a13)^(1/3), et le vecteur propre égale les moyennes géométriques.
    a12, a13, a23 = 3.0, 5.0, 3.0
    x = (a12 * a23 / a13) ** (1 / 3)
    expected_lambda = 1 + x + 1 / x
    expected_cr = (expected_lambda - 3) / 2 / 0.58
    means = np.array([(a12 * a13) ** (1 / 3), (a23 / a12) ** (1 / 3), (1 / (a13 * a23)) ** (1 / 3)])
    result = AHPWeighting().compute(_pairwise(a12, a13, a23))
    assert result.lambda_max == pytest.approx(expected_lambda, abs=1e-6)
    assert result.consistency_ratio == pytest.approx(expected_cr, abs=1e-6)
    assert list(result.weights.values()) == pytest.approx(list(means / means.sum()), abs=1e-6)


def test_ahp_geometric_option_on_a_three_by_three() -> None:
    eigen = AHPWeighting().compute(_pairwise(3, 5, 3))
    geometric = AHPWeighting(geometric_mean=True).compute(_pairwise(3, 5, 3))
    assert list(geometric.weights.values()) == pytest.approx(list(eigen.weights.values()), abs=1e-9)
    assert geometric.lambda_max == pytest.approx(eigen.lambda_max, abs=1e-9)


def test_ahp_weights_sum_to_one_on_a_large_matrix() -> None:
    ids = [f"C{index}" for index in range(20)]
    matrix = PairwiseMatrix(ids)
    rng = np.random.default_rng(1)
    for index, row in enumerate(ids):
        for column in ids[index + 1 :]:
            matrix.set(row, column, float(rng.integers(1, 10)))
    result = AHPWeighting().compute(matrix)
    assert sum(result.weights.values()) == pytest.approx(1)
    assert all(weight > 0 for weight in result.weights.values())


@pytest.mark.parametrize(
    ("judgements", "inconsistent"),
    [((2, 3, 2), False), ((3, 5, 3), False), ((3, 1, 3), True), ((5, 1 / 5, 5), True)],
)
def test_ahp_consistency_threshold(judgements: tuple[float, ...], inconsistent: bool) -> None:
    result = AHPWeighting().compute(_pairwise(*judgements))
    assert (result.consistency_ratio > 0.10) is inconsistent
    assert bool(result.inconsistent_pairs) is inconsistent


def test_ahp_cr_just_around_the_limit() -> None:
    # CR = (x + 1/x − 2) / 2 / 0,58 avec x = (a12 a23 / a13)^(1/3).
    # (3 ; 3,5 ; 3) : x ≈ 1,370, CR ≈ 0,086. (3 ; 3 ; 3) : x ≈ 1,442, CR ≈ 0,117.
    below = AHPWeighting().compute(_pairwise(3, 3.5, 3))
    above = AHPWeighting().compute(_pairwise(3, 3, 3))
    assert below.consistency_ratio == pytest.approx(0.0862, abs=1e-3)
    assert above.consistency_ratio == pytest.approx(0.1169, abs=1e-3)
    assert below.inconsistent_pairs == ()
    assert above.inconsistent_pairs != ()


def test_two_criteria_are_always_consistent() -> None:
    matrix = PairwiseMatrix(["C1", "C2"])
    matrix.set("C1", "C2", 9)
    result = AHPWeighting().compute(matrix)
    assert list(result.weights.values()) == pytest.approx([0.9, 0.1])
    assert result.consistency_ratio == 0


def test_a_single_criterion_gets_all_the_weight() -> None:
    result = AHPWeighting().compute(PairwiseMatrix(["C1"]))
    assert result.weights == {"C1": pytest.approx(1)}


@pytest.mark.parametrize(
    ("size", "expected"),
    [(3, 0.58), (4, 0.90), (5, 1.12), (6, 1.24), (7, 1.32), (8, 1.41), (9, 1.45), (10, 1.49)],
)
def test_saaty_random_index(size: int, expected: float) -> None:
    assert random_index(size) == expected


def test_random_index_beyond_the_table_is_plausible() -> None:
    assert 1.59 <= random_index(16) <= random_index(20) < 1.7


def test_consistency_never_goes_negative() -> None:
    assert consistency(2.9999999, 3) == (0, 0)


def test_priorities_helpers_agree_on_a_consistent_matrix() -> None:
    matrix = to_array(_pairwise(2, 4, 2))
    assert eigenvector_priorities(matrix)[0] == pytest.approx(geometric_priorities(matrix)[0])


def test_to_array_can_restrict_the_ids() -> None:
    assert to_array(_pairwise(2, 4, 2), ["C3", "C1"]) == pytest.approx(
        np.array([[1, 1 / 4], [4, 1]])
    )


def test_pair_deviations_ignore_unusable_pairs() -> None:
    matrix = _pairwise(2, 4, 2)
    deviations = pair_deviations(matrix, {"C1": 0.5, "C2": 0.5, "C3": 0})
    assert [item[:2] for item in deviations] == [("C1", "C2")]
    assert deviations[0][2] == pytest.approx(2)


def test_entropy_by_hand() -> None:
    # C1 constant : e = 1, d = 0. C2 : p = (1/4, 3/4),
    # e = −(¼ ln ¼ + ¾ ln ¾) / ln 2 ≈ 0,8113 ; seul C2 distingue : w = (0, 1).
    problem = DecisionProblem.from_arrays([[5, 1], [5, 3]], [True, True])
    assert EntropyWeighting().compute(problem).weights == pytest.approx({"C1": 0, "C2": 1})


def test_entropy_two_informative_criteria_by_hand() -> None:
    entropy = -(0.25 * log(0.25) + 0.75 * log(0.75)) / log(2)
    other = -(0.5 * log(0.5) + 0.5 * log(0.5)) / log(2)
    assert other == pytest.approx(1)
    problem = DecisionProblem.from_arrays([[1, 1, 1], [3, 0, 1]], [True, True, True])
    result = EntropyWeighting().compute(problem).weights
    d1, d2 = 1 - entropy, 1.0
    assert result["C1"] == pytest.approx(d1 / (d1 + d2))
    assert result["C2"] == pytest.approx(d2 / (d1 + d2))
    assert result["C3"] == pytest.approx(0)


def test_entropy_without_any_information_gives_equal_weights() -> None:
    problem = DecisionProblem.from_arrays([[5, 2], [5, 2]], [True, True])
    assert EntropyWeighting().compute(problem).weights == pytest.approx({"C1": 0.5, "C2": 0.5})


def test_entropy_all_zero_column() -> None:
    problem = DecisionProblem.from_arrays([[0, 1], [0, 3]], [True, True])
    assert EntropyWeighting().compute(problem).weights == pytest.approx({"C1": 0, "C2": 1})


def test_entropy_with_a_single_alternative() -> None:
    problem = DecisionProblem.from_arrays([[1, 2]], [True, True])
    assert EntropyWeighting().compute(problem).weights == pytest.approx({"C1": 0.5, "C2": 0.5})


def test_entropy_refuses_negative_values() -> None:
    problem = DecisionProblem.from_arrays([[-1, 2], [1, 2]], [True, True])
    with pytest.raises(ComputationError):
        EntropyWeighting().compute(problem)


def test_roc_reference_values() -> None:
    # Barron et Barrett (1996) : n = 3 → 0,6111 ; 0,2778 ; 0,1111.
    result = ROCWeighting().compute({"C1": 2, "C2": 1, "C3": 3})
    assert result.weights == pytest.approx({"C1": 5 / 18, "C2": 11 / 18, "C3": 2 / 18})
    assert result.method is WeightingMethod.ROC


def test_roc_ties_share_their_weights() -> None:
    result = ROCWeighting().compute({"C1": 1, "C2": 1, "C3": 3})
    assert result.weights["C1"] == result.weights["C2"]
    assert sum(result.weights.values()) == pytest.approx(1)
