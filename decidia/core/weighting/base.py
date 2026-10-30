"""Classe de base des méthodes de pondération."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, ClassVar

from decidia.models import WeightingMethod


@dataclass(frozen=True, slots=True)
class WeightingResult:
    """Poids obtenus, avec les indicateurs AHP le cas échéant."""

    weights: dict[str, float]
    method: WeightingMethod
    lambda_max: float | None = None
    consistency_index: float | None = None
    consistency_ratio: float | None = None
    inconsistent_pairs: tuple[tuple[str, str], ...] = field(default=())


class WeightingStrategy(ABC):
    """Stratégie de calcul des poids ; chaque sous-classe définit sa source."""

    method: ClassVar[WeightingMethod]

    @abstractmethod
    def compute(self, source: Any) -> WeightingResult:
        """Calcule les poids à partir de la source propre à la méthode."""
