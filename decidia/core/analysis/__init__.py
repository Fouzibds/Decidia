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
from decidia.core.analysis.monte_carlo import (
    DEFAULT_PERTURBATION,
    DEFAULT_SEED,
    DEFAULT_SIMULATIONS,
    MonteCarloResult,
    MonteCarloSimulator,
    SimulationCancelled,
)
from decidia.core.analysis.recommendation import RecommendationEngine, confidence_level
from decidia.core.analysis.sensitivity import (
    CriticalThreshold,
    ParameterSweep,
    Ranker,
    SensitivityAnalyzer,
    WeightSweep,
    adjusted_weights,
    sweep_hurwicz,
    sweep_method_parameter,
    sweep_normalization,
)

__all__ = [
    "AGGREGATION_LABELS",
    "DEFAULT_PERTURBATION",
    "DEFAULT_SEED",
    "DEFAULT_SIMULATIONS",
    "AggregatedRanking",
    "Aggregation",
    "ComparisonEngine",
    "ComparisonResult",
    "CriticalThreshold",
    "MethodAdvisor",
    "MethodSuggestion",
    "MonteCarloResult",
    "MonteCarloSimulator",
    "ParameterSweep",
    "RankAggregator",
    "Ranker",
    "RecommendationEngine",
    "SensitivityAnalyzer",
    "SimulationCancelled",
    "WeightSweep",
    "adjusted_weights",
    "confidence_level",
    "spearman",
    "sweep_hurwicz",
    "sweep_method_parameter",
    "sweep_normalization",
]
