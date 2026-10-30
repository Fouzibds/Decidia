from __future__ import annotations

import numpy as np
import pytest

from decidia.models import (
    CellValueError,
    Criterion,
    DecisionMatrix,
    ModelError,
    SchemaError,
)


@pytest.fixture
def matrix() -> DecisionMatrix:
    return DecisionMatrix(["A1", "A2"], ["C1", "C2"])


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (5, 5.0),
        (np.float64(1.5), 1.5),
        ("abc", "abc"),
        ("", None),
        ("   ", None),
        (None, None),
        (float("nan"), None),
        (float("inf"), "inf"),
        (True, "True"),
    ],
)
def test_set_keeps_raw_input_in_a_json_safe_form(
    matrix: DecisionMatrix, value: object, expected: object
) -> None:
    matrix.set("A1", "C1", value)
    assert matrix.get("A1", "C1") == expected


def test_clearing_a_cell(matrix: DecisionMatrix) -> None:
    matrix.set("A1", "C1", 5)
    matrix.set("A1", "C1", None)
    assert matrix.get("A1", "C1") is None


def test_unknown_ids_are_refused(matrix: DecisionMatrix) -> None:
    with pytest.raises(ModelError):
        matrix.get("A9", "C1")
    with pytest.raises(ModelError):
        matrix.set("A1", "C9", 1)
    with pytest.raises(ModelError):
        matrix.remove_alternative("A9")
    with pytest.raises(ModelError):
        matrix.remove_criterion("C9")


def test_duplicates_are_refused(matrix: DecisionMatrix) -> None:
    with pytest.raises(ModelError):
        matrix.add_alternative("A1")
    with pytest.raises(ModelError):
        matrix.add_criterion("C1")


def test_matrix_adapts_to_rows_and_columns(matrix: DecisionMatrix) -> None:
    matrix.set("A1", "C1", 1)
    matrix.set("A2", "C2", 2)
    matrix.add_alternative("A3")
    matrix.add_criterion("C3")
    assert matrix.get("A3", "C3") is None
    matrix.remove_alternative("A1")
    matrix.remove_criterion("C2")
    assert matrix.alternative_ids == ("A2", "A3")
    assert matrix.criterion_ids == ("C1", "C3")
    matrix.add_alternative("A1")
    assert matrix.get("A1", "C1") is None


def test_to_numeric(matrix: DecisionMatrix) -> None:
    for alternative, criterion, value in [
        ("A1", "C1", 1),
        ("A1", "C2", "2,5"),
        ("A2", "C1", 3),
        ("A2", "C2", 4),
    ]:
        matrix.set(alternative, criterion, value)
    result = matrix.to_numeric(["A2", "A1"], [Criterion("C2", "b"), Criterion("C1", "a")])
    np.testing.assert_array_equal(result, [[4, 3], [2.5, 1]])


def test_to_numeric_refuses_incomplete_data(matrix: DecisionMatrix) -> None:
    with pytest.raises(CellValueError, match="A1 × C1"):
        matrix.to_numeric(["A1"], [Criterion("C1", "a")])


def test_round_trip_keeps_invalid_input(matrix: DecisionMatrix) -> None:
    matrix.set("A1", "C1", "abc")
    matrix.set("A2", "C2", 2.5)
    assert DecisionMatrix.from_dict(matrix.to_dict()).to_dict() == matrix.to_dict()


@pytest.mark.parametrize(
    "values",
    [[[1, 2]], [[1], [2]], [[1, 2], [3, True]], [[1, 2], [3, [4]]], "x", ["x", "y"]],
)
def test_from_dict_rejects_bad_values(values: object) -> None:
    data = {"alternatives": ["A1", "A2"], "criteria": ["C1", "C2"], "values": values}
    with pytest.raises(SchemaError):
        DecisionMatrix.from_dict(data)
