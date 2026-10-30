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


class PreferenceKind(Enum):
    """Fonctions de préférence de PROMETHEE."""

    USUAL = "usual"
    U_SHAPE = "u_shape"
    V_SHAPE = "v_shape"
    LEVEL = "level"
    LINEAR = "linear"
    GAUSSIAN = "gaussian"


@dataclass(frozen=True, slots=True)
class MethodConfig:
    """Méthode, technique de normalisation et paramètres libres.

    Les clés ``alpha``, ``c``, ``d`` et ``criteria`` sont contrôlées par le
    validateur. ``criteria`` associe à un identifiant de critère ses réglages
    PROMETHEE : ``{"function": ..., "q": ..., "p": ..., "s": ...}``, la fonction
    usuelle étant celle par défaut. Les autres clés sont conservées telles quelles.
    """

    method: str
    normalization: NormalizationTechnique | None = None
    params: dict[str, Any] = field(default_factory=dict)

    def without_criterion(self, criterion_id: str) -> MethodConfig:
        """Renvoie la configuration sans les réglages propres à un critère."""
        settings = self.params.get("criteria")
        if not isinstance(settings, dict) or criterion_id not in settings:
            return self
        remaining = {key: value for key, value in settings.items() if key != criterion_id}
        return MethodConfig(self.method, self.normalization, {**self.params, "criteria": remaining})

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
