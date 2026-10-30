"""Normalisation : formules de la section 7.1, exemples calculés à la main."""

from __future__ import annotations

import numpy as np
import pytest

from decidia.core.errors import ComputationError
from decidia.core.normalization import (
    MaxNormalizer,
    MinMaxNormalizer,
    SumNormalizer,
    VectorNormalizer,
    all_normalizers,
    get_normalizer,
    oriented_matrix,
)
from decidia.models import NormalizationTechnique

# Colonne 1 à maximiser, colonne 2 à minimiser.
VALUES = np.array([[1.0, 2.0], [2.0, 4.0], [2.0, 4.0]])
MAXIMIZE = np.array([True, False])


def test_vector_by_hand() -> None:
    # √(1 + 4 + 4) = 3 ; √(4 + 16 + 16) = 6 ; le sens n'est pas traité ici.
    expected = [[1 / 3, 1 / 3], [2 / 3, 2 / 3], [2 / 3, 2 / 3]]
    assert VectorNormalizer().normalize(VALUES, MAXIMIZE) == pytest.approx(np.array(expected))


def test_min_max_by_hand() -> None:
    # Bénéfice : (x − 1) / 1. Coût : (4 − x) / 2.
    expected = [[0, 1], [1, 0], [1, 0]]
    assert MinMaxNormalizer().normalize(VALUES, MAXIMIZE) == pytest.approx(np.array(expected))


def test_max_by_hand() -> None:
    # Bénéfice : x / 2. Coût : 2 / x.
    expected = [[0.5, 1], [1, 0.5], [1, 0.5]]
    assert MaxNormalizer().normalize(VALUES, MAXIMIZE) == pytest.approx(np.array(expected))


def test_sum_by_hand() -> None:
    # Bénéfice : x / 5. Coût : (1/x) / (1/2 + 1/4 + 1/4) = (1/x) / 1.
    expected = [[0.2, 0.5], [0.4, 0.25], [0.4, 0.25]]
    assert SumNormalizer().normalize(VALUES, MAXIMIZE) == pytest.approx(np.array(expected))


@pytest.mark.parametrize("normalizer", all_normalizers(), ids=lambda item: item.label)
def test_a_constant_column_stays_finite(normalizer) -> None:
    values = np.array([[5.0, 1.0], [5.0, 2.0]])
    result = normalizer.normalize(values, np.array([True, True]))
    assert result[0, 0] == result[1, 0]
    assert np.isfinite(result).all()


def test_min_max_gives_one_to_a_constant_column() -> None:
    values = np.array([[5.0], [5.0]])
    assert MinMaxNormalizer().normalize(values, np.array([False])).tolist() == [[1], [1]]


@pytest.mark.parametrize("normalizer", [VectorNormalizer(), SumNormalizer(), MaxNormalizer()])
def test_an_all_zero_benefit_column_gives_one(normalizer) -> None:
    values = np.array([[0.0], [0.0]])
    assert normalizer.normalize(values, np.array([True])).tolist() == [[1], [1]]


@pytest.mark.parametrize("normalizer", [MaxNormalizer(), SumNormalizer()])
@pytest.mark.parametrize("value", [0.0, -1.0])
def test_reciprocal_techniques_refuse_zero_on_a_cost(normalizer, value: float) -> None:
    values = np.array([[value], [2.0]])
    with pytest.raises(ComputationError):
        normalizer.normalize(values, np.array([False]))


@pytest.mark.parametrize("normalizer", [MaxNormalizer(), SumNormalizer()])
def test_zero_on_a_benefit_is_accepted(normalizer) -> None:
    values = np.array([[0.0], [2.0]])
    result = normalizer.normalize(values, np.array([True]))
    assert result.tolist() == [[0], [1]]


@pytest.mark.parametrize("technique", NormalizationTechnique)
def test_oriented_matrix_rewards_the_best_value_on_each_side(technique) -> None:
    values = np.array([[1.0, 2.0], [3.0, 4.0]])
    result = oriented_matrix(values, MAXIMIZE, technique)
    assert result[1, 0] > result[0, 0]
    assert result[0, 1] > result[1, 1]


def test_oriented_matrix_flips_vector_costs() -> None:
    values = np.array([[3.0], [4.0]])
    result = oriented_matrix(values, np.array([False]), NormalizationTechnique.VECTOR)
    assert result == pytest.approx(np.array([[0.4], [0.2]]))


def test_technique_lookup() -> None:
    for technique in NormalizationTechnique:
        assert get_normalizer(technique).technique is technique


@pytest.mark.parametrize("scale", [1e9, 1e-9])
@pytest.mark.parametrize("normalizer", all_normalizers(), ids=lambda item: item.label)
def test_extreme_magnitudes_change_nothing(normalizer, scale: float) -> None:
    base = np.array([[1.0, 2.0], [3.0, 4.0]])
    expected = normalizer.normalize(base, MAXIMIZE)
    assert normalizer.normalize(base * scale, MAXIMIZE) == pytest.approx(expected)
