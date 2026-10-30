"""Comparaison des méthodes, sensibilité, robustesse et recommandation."""

from decidia.core.analysis.advisor import MethodAdvisor, MethodSuggestion
from decidia.core.analysis.comparison import (
    AGGREGATION_LABELS,
    AggregatedRanking,
    Aggregation,
    ComparisonEngine,
    ComparisonResult,
    RankAggregator,
    spearman,
)

__all__ = [
    "AGGREGATION_LABELS",
    "AggregatedRanking",
    "Aggregation",
    "ComparisonEngine",
    "ComparisonResult",
    "MethodAdvisor",
    "MethodSuggestion",
    "RankAggregator",
    "spearman",
]
