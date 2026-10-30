"""Recommandation finale et niveau de confiance (section 7.11)."""

from __future__ import annotations

from typing import Final

import numpy as np

from decidia.core.analysis.comparison import Aggregation, ComparisonResult
from decidia.core.analysis.sensitivity import CriticalThreshold
from decidia.core.validation.formatting import format_fixed
from decidia.models.results import ConfidenceLevel, Recommendation

STRONG_LEVEL: Final = 0.80
MODERATE_LEVEL: Final = 0.60


def confidence_level(method_agreement: float, stability: float) -> ConfidenceLevel:
    """Combine l'accord entre méthodes et la stabilité des simulations."""
    if method_agreement >= STRONG_LEVEL and stability >= STRONG_LEVEL:
        return ConfidenceLevel.STRONG
    if method_agreement >= MODERATE_LEVEL and stability >= MODERATE_LEVEL:
        return ConfidenceLevel.MODERATE
    return ConfidenceLevel.WEAK


class RecommendationEngine:
    """Rédige la recommandation ; le vocabulaire vient des données du projet."""

    def recommend(
        self,
        comparison: ComparisonResult,
        stability: float,
        critical: CriticalThreshold | None,
        alternative_label: str,
        aggregation: Aggregation = Aggregation.BORDA,
    ) -> Recommendation:
        """Recommande la 1re alternative du classement global."""
        ranks = comparison.global_ranking(aggregation).ranks
        index = int(np.argmin(ranks))
        agreement = comparison.first_rank_share(index)
        level = confidence_level(agreement, stability)
        competitor_id, competitor_name = self._competitor(comparison, index, critical, ranks)
        sentences = [
            f"Recommandation : {alternative_label} {comparison.alternative_names[index]}.",
            self._evidence(comparison, index, stability),
            f"Confiance {level.value.lower()}.",
        ]
        tied = [
            name
            for position, name in enumerate(comparison.alternative_names)
            if ranks[position] == 1 and position != index
        ]
        if tied:
            sentences.append(f"Ex aequo au classement global avec {', '.join(tied)}.")
        if critical is not None:
            verb = "dépasse" if critical.increases else "descend sous"
            sentences.append(
                f"La décision bascule vers {critical.competitor_name} si le poids du critère "
                f"{critical.criterion_name} {verb} {format_fixed(critical.critical_weight)}."
            )
        elif level is ConfidenceLevel.WEAK and competitor_name is not None:
            sentences.append(f"Alternative concurrente : {competitor_name}.")
        else:
            sentences.append("Aucune variation d'un seul poids ne fait basculer la décision.")
        return Recommendation(
            comparison.alternative_ids[index],
            comparison.alternative_names[index],
            level,
            agreement,
            stability,
            " ".join(sentences),
            competitor_id,
            critical.criterion_id if critical is not None else None,
        )

    @staticmethod
    def _evidence(comparison: ComparisonResult, index: int, stability: float) -> str:
        first = int((comparison.ranks[index] == 1).sum())
        total = comparison.ranks.shape[1]
        plural = "s" if total > 1 else ""
        return (
            f"En tête pour {first} méthode{plural} sur {total} et stable dans "
            f"{round(stability * 100)} % des simulations."
        )

    @staticmethod
    def _competitor(
        comparison: ComparisonResult,
        index: int,
        critical: CriticalThreshold | None,
        ranks: np.ndarray,
    ) -> tuple[str | None, str | None]:
        if critical is not None:
            return critical.competitor_id, critical.competitor_name
        others = [position for position in range(ranks.size) if position != index]
        if not others:
            return None, None
        best = min(others, key=lambda position: ranks[position])
        return comparison.alternative_ids[best], comparison.alternative_names[best]
