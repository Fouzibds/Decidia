"""Suggestion de méthode selon les données (EF-21), sans jamais l'imposer."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import numpy as np

from decidia.models import CellValueError, CriterionKind, DecisionProject

MAX_AHP_CRITERIA: Final = 7
HETEROGENEOUS_RATIO: Final = 1000.0


@dataclass(frozen=True, slots=True)
class MethodSuggestion:
    """Méthodes proposées et raison de cette proposition."""

    methods: tuple[str, ...]
    reason: str


class MethodAdvisor:
    """Applique les règles de la section 6 aux données d'un projet."""

    def suggest(self, project: DecisionProject) -> list[MethodSuggestion]:
        """Renvoie les suggestions, de la plus directe à la plus spécifique."""
        suggestions: list[MethodSuggestion] = []
        heterogeneous = self._has_heterogeneous_scales(project)
        quantitative = all(
            item.kind is CriterionKind.QUANTITATIVE for item in project.criteria
        )
        if quantitative and project.criteria and not heterogeneous:
            suggestions.append(
                MethodSuggestion(
                    ("saw", "topsis"),
                    "Critères tous quantitatifs : à retenir si un point faible peut être compensé.",
                )
            )
        if 0 < len(project.criteria) <= MAX_AHP_CRITERIA:
            suggestions.append(
                MethodSuggestion(
                    ("ahp",),
                    f"Au plus {MAX_AHP_CRITERIA} critères : les poids peuvent venir de "
                    "comparaisons par paires.",
                )
            )
        if heterogeneous or not quantitative:
            suggestions.append(
                MethodSuggestion(
                    ("electre", "promethee"),
                    "Échelles hétérogènes : le surclassement évite qu'un très mauvais score "
                    "soit compensé.",
                )
            )
        else:
            suggestions.append(
                MethodSuggestion(
                    ("electre", "promethee"),
                    "À retenir si un très mauvais score ne doit pas pouvoir être compensé.",
                )
            )
        matrix = project.payoff_matrix
        if matrix is not None:
            if matrix.probabilities is None:
                suggestions.append(
                    MethodSuggestion(
                        ("wald", "maximax", "laplace", "hurwicz", "savage"),
                        "Futur décrit par des scénarios sans probabilités.",
                    )
                )
            else:
                suggestions.append(
                    MethodSuggestion(
                        ("expected_value",),
                        "Futur décrit par des scénarios probabilisés.",
                    )
                )
        return suggestions

    @staticmethod
    def _has_heterogeneous_scales(project: DecisionProject) -> bool:
        magnitudes: list[float] = []
        for criterion in project.criteria:
            values: list[float] = []
            for alternative in project.active_alternatives:
                try:
                    values.append(
                        abs(criterion.to_number(project.cell(alternative.id, criterion.id)))
                    )
                except CellValueError:
                    continue
            if values and max(values) > 0:
                magnitudes.append(float(np.mean(values)))
        return bool(magnitudes) and max(magnitudes) / max(min(magnitudes), 1e-12) >= HETEROGENEOUS_RATIO
