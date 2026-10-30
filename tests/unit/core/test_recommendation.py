"""Recommandation : section 7.11."""

from __future__ import annotations

import pytest

from decidia.core.analysis import (
    Aggregation,
    ComparisonEngine,
    CriticalThreshold,
    RecommendationEngine,
    confidence_level,
)
from decidia.models.results import ConfidenceLevel, MethodResult

IDS = ("A1", "A2", "A3")
NAMES = ("F1", "F2", "F3")


def _comparison(*rankings: tuple[int, ...]):
    return ComparisonEngine().compare(
        [
            MethodResult(f"m{index}", f"M{index}", IDS, NAMES, tuple(float(-r) for r in ranks), ranks)
            for index, ranks in enumerate(rankings)
        ]
    )


CRITICAL = CriticalThreshold("C1", "Prix", 0.3, 0.42, "A1", "F1")


@pytest.mark.parametrize(
    ("agreement", "stability", "expected"),
    [
        (1.0, 1.0, ConfidenceLevel.STRONG),
        (0.8, 0.8, ConfidenceLevel.STRONG),
        (0.8, 0.79, ConfidenceLevel.MODERATE),
        (0.79, 0.8, ConfidenceLevel.MODERATE),
        (0.6, 0.6, ConfidenceLevel.MODERATE),
        (0.6, 0.59, ConfidenceLevel.WEAK),
        (0.59, 1.0, ConfidenceLevel.WEAK),
        (0.0, 0.0, ConfidenceLevel.WEAK),
    ],
)
def test_confidence_levels(agreement: float, stability: float, expected: ConfidenceLevel) -> None:
    assert confidence_level(agreement, stability) is expected


def test_text_follows_the_example_of_the_specification() -> None:
    comparison = _comparison(*[(2, 3, 1)] * 4, (1, 2, 3))
    result = RecommendationEngine().recommend(comparison, 0.87, CRITICAL, "Fournisseur")
    assert result.alternative_id == "A3"
    assert result.confidence is ConfidenceLevel.STRONG
    assert result.method_agreement == pytest.approx(0.8)
    assert result.justification == (
        "Recommandation : Fournisseur F3. En tête pour 4 méthodes sur 5 et stable dans 87 % "
        "des simulations. Confiance forte. La décision bascule vers F1 si le poids du critère "
        "Prix dépasse 0,42."
    )
    assert result.competitor_id == "A1"
    assert result.critical_criterion_id == "C1"


def test_threshold_downwards_uses_the_right_verb() -> None:
    comparison = _comparison((1, 2, 3))
    critical = CriticalThreshold("C1", "Prix", 0.5, 0.3, "A2", "F2")
    text = RecommendationEngine().recommend(comparison, 1.0, critical, "Option").justification
    assert "si le poids du critère Prix descend sous 0,30." in text


def test_weak_recommendation_cites_the_competitor_even_without_threshold() -> None:
    comparison = _comparison((1, 2, 3), (2, 1, 3), (2, 1, 3), (1, 2, 3), (1, 3, 2))
    result = RecommendationEngine().recommend(comparison, 0.3, None, "Projet")
    assert result.confidence is ConfidenceLevel.WEAK
    assert "Alternative concurrente : F2." in result.justification
    assert result.competitor_id == "A2"


def test_no_threshold_is_stated() -> None:
    result = RecommendationEngine().recommend(_comparison((1, 2, 3)), 1.0, None, "Projet")
    assert "Aucune variation" in result.justification
    assert "1 méthode sur 1" in result.justification


def test_global_ties_are_stated() -> None:
    comparison = _comparison((1, 2, 3), (2, 1, 3))
    text = RecommendationEngine().recommend(comparison, 0.5, None, "Projet").justification
    assert "Ex aequo au classement global avec F2." in text


def test_aggregation_can_be_chosen() -> None:
    # Condorcet : A1 ; Borda : A2 (voir test_comparison).
    comparison = _comparison(*[(1, 2, 3)] * 3, *[(3, 1, 2)] * 2)
    engine = RecommendationEngine()
    assert engine.recommend(comparison, 1.0, None, "X").alternative_id == "A2"
    majority = engine.recommend(comparison, 1.0, None, "X", Aggregation.MAJORITY)
    assert majority.alternative_id == "A1"


def test_single_alternative_has_no_competitor() -> None:
    comparison = ComparisonEngine().compare(
        [MethodResult("m", "M", ("A1",), ("F1",), (1.0,), (1,))]
    )
    result = RecommendationEngine().recommend(comparison, 1.0, None, "Projet")
    assert result.competitor_id is None
    assert result.to_dict()["confidence"] == "Forte"
