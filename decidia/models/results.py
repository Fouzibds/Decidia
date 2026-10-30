"""Résultats produits par les calculs, prêts à être affichés et exportés."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any

TableCell = float | int | str | bool | None


@dataclass(frozen=True, slots=True)
class ResultTable:
    """Tableau intermédiaire d'un calcul, affiché tel quel pour la transparence."""

    title: str
    row_labels: tuple[str, ...]
    column_labels: tuple[str, ...]
    rows: tuple[tuple[TableCell, ...], ...]

    def to_dict(self) -> dict[str, Any]:
        """Renvoie la forme JSON du tableau."""
        return {
            "title": self.title,
            "rows": list(self.row_labels),
            "columns": list(self.column_labels),
            "values": [list(row) for row in self.rows],
        }


@dataclass(frozen=True, slots=True)
class MethodResult:
    """Score et rang de chaque alternative pour une méthode, avec ses étapes."""

    method: str
    label: str
    alternative_ids: tuple[str, ...]
    alternative_names: tuple[str, ...]
    scores: tuple[float, ...]
    ranks: tuple[int, ...]
    tables: tuple[ResultTable, ...] = ()
    parameters: dict[str, Any] = field(default_factory=dict)
    executed_at: datetime = field(default_factory=lambda: datetime.now().astimezone())

    @property
    def winners(self) -> tuple[str, ...]:
        """Identifiants des alternatives classées 1res."""
        return tuple(
            item for item, rank in zip(self.alternative_ids, self.ranks, strict=True) if rank == 1
        )

    def to_dict(self) -> dict[str, Any]:
        """Renvoie la forme JSON du résultat."""
        return {
            "method": self.method,
            "label": self.label,
            "alternatives": list(self.alternative_ids),
            "names": list(self.alternative_names),
            "scores": list(self.scores),
            "ranks": list(self.ranks),
            "tables": [table.to_dict() for table in self.tables],
            "parameters": self.parameters,
            "executed_at": self.executed_at.isoformat(),
        }


class ConfidenceLevel(Enum):
    """Niveau de confiance d'une recommandation."""

    STRONG = "Forte"
    MODERATE = "Modérée"
    WEAK = "Faible"


@dataclass(frozen=True, slots=True)
class Recommendation:
    """Alternative recommandée, confiance et justification rédigée."""

    alternative_id: str
    alternative_name: str
    confidence: ConfidenceLevel
    method_agreement: float
    stability: float
    justification: str
    competitor_id: str | None = None
    critical_criterion_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Renvoie la forme JSON de la recommandation."""
        return {
            "alternative": self.alternative_id,
            "name": self.alternative_name,
            "confidence": self.confidence.value,
            "method_agreement": self.method_agreement,
            "stability": self.stability,
            "justification": self.justification,
            "competitor": self.competitor_id,
            "critical_criterion": self.critical_criterion_id,
        }
