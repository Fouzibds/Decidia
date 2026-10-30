"""Regroupement des résultats d'un projet, destiné aux rapports et aux exports."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from decidia.core.analysis import (
    AGGREGATION_LABELS,
    Aggregation,
    ComparisonResult,
    CriticalThreshold,
    MonteCarloResult,
)
from decidia.core.uncertainty import TreeSolution, UncertaintyResult
from decidia.models import DecisionProject
from decidia.models.results import MethodResult, Recommendation


@dataclass(frozen=True, slots=True)
class UncertaintyReport:
    """Résultats de la branche incertitude et risque."""

    criteria: tuple[UncertaintyResult, ...]
    expected: UncertaintyResult | None
    perfect_information: float | None


@dataclass(frozen=True, slots=True)
class AnalysisBundle:
    """Tout ce qu'un rapport peut afficher ; une partie peut manquer."""

    project: DecisionProject
    results: Mapping[str, MethodResult]
    comparison: ComparisonResult | None = None
    aggregation: Aggregation = Aggregation.BORDA
    monte_carlo: MonteCarloResult | None = None
    thresholds: tuple[CriticalThreshold, ...] = ()
    recommendation: Recommendation | None = None
    uncertainty: UncertaintyReport | None = None
    tree: TreeSolution | None = None

    def to_dict(self) -> dict[str, Any]:
        """Renvoie la forme JSON des résultats."""
        data: dict[str, Any] = {
            "project": self.project.to_dict(),
            "results": {key: item.to_dict() for key, item in self.results.items()},
        }
        if self.comparison is not None:
            data["comparison"] = self._comparison()
        if self.monte_carlo is not None:
            data["monte_carlo"] = {
                "simulations": self.monte_carlo.simulations,
                "perturbation": self.monte_carlo.perturbation,
                "seed": self.monte_carlo.seed,
                "stability": self.monte_carlo.stability,
                "acceptability": self.monte_carlo.acceptability.tolist(),
            }
        if self.thresholds:
            data["thresholds"] = [
                {
                    "criterion": item.criterion_id,
                    "base_weight": item.base_weight,
                    "critical_weight": item.critical_weight,
                    "competitor": item.competitor_id,
                }
                for item in self.thresholds
            ]
        if self.recommendation is not None:
            data["recommendation"] = self.recommendation.to_dict()
        if self.uncertainty is not None:
            data["uncertainty"] = self._uncertainty()
        if self.tree is not None:
            data["decision_tree"] = {
                "value": self.tree.value,
                "node_values": self.tree.node_values,
                "decisions": self.tree.decisions,
                "optimal_nodes": list(self.tree.optimal_nodes),
            }
        return data

    def _comparison(self) -> dict[str, Any]:
        comparison = self.comparison
        return {
            "alternatives": list(comparison.alternative_ids),
            "methods": list(comparison.methods),
            "ranks": comparison.ranks.tolist(),
            "spearman": comparison.correlations.tolist(),
            "global": {
                item.value: {
                    "label": AGGREGATION_LABELS[item],
                    "scores": comparison.aggregations[item].scores.tolist(),
                    "ranks": comparison.aggregations[item].ranks.tolist(),
                }
                for item in Aggregation
            },
        }

    def _uncertainty(self) -> dict[str, Any]:
        report = self.uncertainty
        items = list(report.criteria) + ([report.expected] if report.expected else [])
        return {
            "criteria": [
                {
                    "criterion": item.criterion,
                    "values": list(item.values),
                    "ranks": list(item.ranks),
                    "chosen": list(item.chosen),
                }
                for item in items
            ],
            "perfect_information": report.perfect_information,
        }
