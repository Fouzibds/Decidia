from __future__ import annotations

import pytest

from decidia.models import (
    CellValueError,
    Criterion,
    CriterionKind,
    Direction,
    ModelError,
    QualitativeScale,
    SchemaError,
)
from decidia.models.criterion import parse_number

SCALE = QualitativeScale.from_pairs([("Mauvais", 1), ("Moyen", 2), ("Bon", 3)])


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("12", 12.0),
        ("12,5", 12.5),
        ("1 234,5", 1234.5),
        ("2 180", 2180.0),
        ("−2", -2.0),
        ("1e3", 1000.0),
        (".5", 0.5),
    ],
)
def test_parse_number_accepts_french_input(text: str, expected: float) -> None:
    assert parse_number(text) == expected


@pytest.mark.parametrize("text", ["abc", "", "nan", "inf", "1_000", "1e999", "1,2,3"])
def test_parse_number_rejects_everything_else(text: str) -> None:
    with pytest.raises(CellValueError):
        parse_number(text)


def test_scale_converts_both_ways_ignoring_case() -> None:
    assert SCALE.value_of(" bon ") == 3
    assert SCALE.value_of("Inconnu") is None
    assert SCALE.label_of(2) == "Moyen"
    assert SCALE.label_of(9) is None


@pytest.mark.parametrize(
    "pairs",
    [
        [("Bon", 1), ("bon", 2)],
        [("A", 1), ("B", 1)],
        [(" ", 1)],
        [("A", float("inf"))],
    ],
)
def test_scale_rejects_ambiguous_levels(pairs: list[tuple[str, float]]) -> None:
    with pytest.raises(ModelError):
        QualitativeScale.from_pairs(pairs)


def test_scale_round_trip() -> None:
    assert QualitativeScale.from_dict(SCALE.to_dict()) == SCALE


@pytest.mark.parametrize("data", ["x", [{"label": "A"}], [{"value": 1}], [3]])
def test_scale_from_dict_rejects_bad_shapes(data: object) -> None:
    with pytest.raises(SchemaError):
        QualitativeScale.from_dict(data)


def test_quantitative_cell_conversion() -> None:
    criterion = Criterion("C1", "Note")
    assert criterion.to_number(4.0) == 4.0
    assert criterion.to_number("4,5") == 4.5
    with pytest.raises(CellValueError):
        criterion.to_number(None)
    with pytest.raises(CellValueError):
        criterion.to_number("abc")


def test_qualitative_cell_conversion() -> None:
    criterion = Criterion("C1", "Note", kind=CriterionKind.QUALITATIVE, scale=SCALE)
    assert criterion.to_number("Bon") == 3
    assert criterion.to_number(2.0) == 2
    assert criterion.to_number("2") == 2
    with pytest.raises(CellValueError):
        criterion.to_number("Génial")
    with pytest.raises(CellValueError):
        criterion.to_number(7.0)


def test_qualitative_criterion_without_scale_rejects_values() -> None:
    criterion = Criterion("C1", "Note", kind=CriterionKind.QUALITATIVE)
    with pytest.raises(CellValueError):
        criterion.to_number("Bon")


def test_bounds() -> None:
    criterion = Criterion("C1", "Note", lower_bound=0, upper_bound=100)
    assert criterion.in_bounds(0)
    assert criterion.in_bounds(100)
    assert not criterion.in_bounds(-0.1)
    assert not criterion.in_bounds(100.1)
    assert Criterion("C2", "Libre").in_bounds(1e12)


@pytest.mark.parametrize(
    "bounds",
    [
        {"lower_bound": 2, "upper_bound": 1},
        {"lower_bound": float("-inf")},
        {"upper_bound": float("nan")},
    ],
)
def test_invalid_bounds_are_refused(bounds: dict[str, float]) -> None:
    with pytest.raises(ModelError):
        Criterion("C1", "Note", **bounds)


def test_criterion_round_trip() -> None:
    criterion = Criterion(
        "C1",
        "Note",
        unit="pts",
        direction=Direction.MAXIMIZE,
        kind=CriterionKind.QUALITATIVE,
        scale=SCALE,
        lower_bound=1,
        upper_bound=3,
        description="Évaluation",
    )
    assert Criterion.from_dict(criterion.to_dict()) == criterion


def test_criterion_has_no_weight_field() -> None:
    assert "weight" not in Criterion("C1", "Note").to_dict()
