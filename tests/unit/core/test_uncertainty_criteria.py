"""Critères d'incertitude et de risque : sections 7.7 et 7.8.

Référence : exemple calculé à la main sur la matrice
A1 (100, 50, −20), A2 (60, 60, 10), A3 (30, 30, 30).
"""

from __future__ import annotations

import pytest

from decidia.core.errors import ComputationError
from decidia.core.uncertainty import (
    all_criteria,
    expected_value,
    expected_value_of_perfect_information,
    hurwicz,
    laplace,
    maximax,
    payoff_array,
    savage,
    wald,
)
from decidia.models import PayoffKind, PayoffMatrix

ROWS = [[100.0, 50.0, -20.0], [60.0, 60.0, 10.0], [30.0, 30.0, 30.0]]
PROBABILITIES = [0.5, 0.3, 0.2]


def _matrix(rows: list[list[float | None]] = ROWS, **options: object) -> PayoffMatrix:
    return PayoffMatrix(
        [f"A{index + 1}" for index in range(len(rows))],
        [f"E{index + 1}" for index in range(len(rows[0]))],
        [list(row) for row in rows],
        **options,
    )


def _costs() -> PayoffMatrix:
    return _matrix([[-value for value in row] for row in ROWS], kind=PayoffKind.COST)


def test_wald_by_hand() -> None:
    # Pires cas : −20, 10, 30.
    result = wald(_matrix())
    assert result.values == (-20, 10, 30)
    assert result.chosen == ("A3",)
    assert result.ranks == (3, 2, 1)


def test_maximax_by_hand() -> None:
    result = maximax(_matrix())
    assert result.values == (100, 60, 30)
    assert result.chosen == ("A1",)


def test_laplace_by_hand_with_a_tie() -> None:
    # Moyennes : 130/3, 130/3, 30.
    result = laplace(_matrix())
    assert result.values == pytest.approx((130 / 3, 130 / 3, 30))
    assert result.chosen == ("A1", "A2")
    assert result.ranks == (1, 1, 3)


@pytest.mark.parametrize(
    ("alpha", "values", "chosen"),
    [
        (0.5, (40, 35, 30), "A1"),  # 0,5 × max + 0,5 × min
        (0.25, (10, 22.5, 30), "A3"),  # 0,25 × max + 0,75 × min
    ],
)
def test_hurwicz_by_hand(alpha: float, values: tuple, chosen: str) -> None:
    result = hurwicz(_matrix(), alpha)
    assert result.values == pytest.approx(values)
    assert result.chosen == (chosen,)


def test_savage_by_hand() -> None:
    # Meilleurs par état : 100, 60, 30.
    # Regrets : (0, 10, 50), (40, 0, 20), (70, 30, 0) ; maxima 50, 40, 70.
    result = savage(_matrix())
    assert result.values == (50, 40, 70)
    assert result.chosen == ("A2",)
    assert result.ranks == (2, 1, 3)
    assert result.regrets.tolist() == [[0, 10, 50], [40, 0, 20], [70, 30, 0]]


def test_expected_value_by_hand() -> None:
    # E = 50 + 15 − 4 ; 30 + 18 + 2 ; 15 + 9 + 6.
    result = expected_value(_matrix(), PROBABILITIES)
    assert result.values == pytest.approx((61, 50, 30))
    assert result.chosen == ("A1",)


def test_expected_value_reads_the_probabilities_of_the_matrix() -> None:
    assert expected_value(_matrix(probabilities=PROBABILITIES)).chosen == ("A1",)


def test_evpi_by_hand() -> None:
    # E[meilleur par état] = 50 + 18 + 6 = 74 ; meilleure espérance = 61.
    assert expected_value_of_perfect_information(_matrix(), PROBABILITIES) == pytest.approx(13)


def test_evpi_reads_the_probabilities_of_the_matrix_and_is_never_negative() -> None:
    matrix = _matrix(probabilities=[1 / 3, 1 / 3, 1 / 3])
    assert expected_value_of_perfect_information(matrix) >= 0


def test_evpi_on_costs_equals_evpi_on_opposite_gains() -> None:
    assert expected_value_of_perfect_information(_costs(), PROBABILITIES) == pytest.approx(13)


@pytest.mark.parametrize(
    "call",
    [
        lambda m: wald(m),
        lambda m: maximax(m),
        lambda m: laplace(m),
        lambda m: hurwicz(m, 0.3),
        lambda m: savage(m),
        lambda m: expected_value(m, PROBABILITIES),
    ],
)
def test_costs_invert_the_direction(call) -> None:
    gains, costs = call(_matrix()), call(_costs())
    assert costs.chosen == gains.chosen
    assert costs.ranks == gains.ranks


def test_costs_stay_expressed_in_costs() -> None:
    assert wald(_costs()).values == (20, -10, -30)
    assert savage(_costs()).values == (50, 40, 70)
    assert expected_value(_costs(), PROBABILITIES).values == pytest.approx((-61, -50, -30))


def test_alpha_zero_is_wald_and_alpha_one_is_maximax() -> None:
    assert hurwicz(_matrix(), 0).values == wald(_matrix()).values
    assert hurwicz(_matrix(), 1).values == maximax(_matrix()).values


def test_equiprobable_states_give_laplace() -> None:
    assert expected_value(_matrix(), [1 / 3] * 3).values == pytest.approx(laplace(_matrix()).values)


def test_zero_probability_ignores_the_state() -> None:
    assert expected_value(_matrix(), [1.0, 0.0, 0.0]).values == (100, 60, 30)


@pytest.mark.parametrize("alpha", [-0.1, 1.1])
def test_hurwicz_refuses_invalid_alpha(alpha: float) -> None:
    with pytest.raises(ComputationError):
        hurwicz(_matrix(), alpha)


def test_missing_payoff_is_refused() -> None:
    with pytest.raises(ComputationError, match="manquante"):
        wald(_matrix([[1.0, None]]))


def test_empty_matrix_is_refused() -> None:
    with pytest.raises(ComputationError, match="vide"):
        payoff_array(PayoffMatrix([], ["E1"], []))


def test_expected_value_needs_probabilities() -> None:
    with pytest.raises(ComputationError):
        expected_value(_matrix())
    with pytest.raises(ComputationError):
        expected_value_of_perfect_information(_matrix())
    with pytest.raises(ComputationError):
        expected_value(_matrix(), [1.0])


def test_all_criteria_are_listed_with_their_attitude() -> None:
    criteria = all_criteria(0.4)
    assert [item.key for item in criteria] == ["wald", "maximax", "laplace", "hurwicz", "savage"]
    assert all(item.attitude for item in criteria)
    assert criteria[3].evaluate(_matrix()).values == hurwicz(_matrix(), 0.4).values
