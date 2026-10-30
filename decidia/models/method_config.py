"""Paramétrage d'une méthode de calcul."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from decidia.models._fields import as_mapping, require_str


class NormalizationTechnique(Enum):
    """Techniques de normalisation d'une colonne de la matrice."""

    VECTOR = "vector"
    MIN_MAX = "min_max"
    MAX = "max"
    SUM = "sum"


@dataclass(frozen=True, slots=True)
class MethodConfig:
    """Méthode, technique de normalisation et paramètres libres.

    Les clés ``alpha``, ``c``, ``d``, ``q`` et ``p`` sont contrôlées par le
    validateur. Les autres clés sont conservées telles quelles.
    """

    method: str
    normalization: NormalizationTechnique | None = None
    params: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Renvoie la forme JSON de la configuration."""
        return {
            "method": self.method,
            "normalization": self.normalization.value if self.normalization else None,
            "params": dict(self.params),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> MethodConfig:
        """Reconstruit une configuration depuis sa forme JSON."""
        normalization = data.get("normalization")
        return cls(
            method=require_str(data, "method"),
            normalization=(
                NormalizationTechnique(normalization) if normalization is not None else None
            ),
            params=dict(as_mapping(data.get("params", {}), "Paramètres de méthode")),
        )
