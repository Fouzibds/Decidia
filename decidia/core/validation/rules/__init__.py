"""Catalogue des règles de validation E01 à E17 (E18 porte sur les fichiers)."""

from __future__ import annotations

from decidia.core.validation.rules.ahp import ConsistencyRule, SaatyScaleRule
from decidia.core.validation.rules.base import ValidationRule
from decidia.core.validation.rules.matrix import (
    ConstantCriterionRule,
    InvalidValueRule,
    MissingValueRule,
    OutOfBoundsRule,
    ReciprocalNormalizationRule,
)
from decidia.core.validation.rules.method_params import HurwiczAlphaRule, ThresholdRule
from decidia.core.validation.rules.structure import (
    DirectionRule,
    MinimumSizeRule,
    NameRule,
)
from decidia.core.validation.rules.uncertainty import (
    DecisionTreeRule,
    MissingPayoffRule,
    ProbabilityRule,
)
from decidia.core.validation.rules.weights import (
    NegativeWeightRule,
    WeightTotalRule,
    ZeroWeightRule,
)


def default_rules() -> tuple[ValidationRule, ...]:
    """Renvoie une instance de chaque règle, dans l'ordre des codes."""
    return (
        NegativeWeightRule(),
        WeightTotalRule(),
        MissingValueRule(),
        InvalidValueRule(),
        OutOfBoundsRule(),
        NameRule(),
        MinimumSizeRule(),
        DirectionRule(),
        ReciprocalNormalizationRule(),
        ConstantCriterionRule(),
        ZeroWeightRule(),
        ConsistencyRule(),
        SaatyScaleRule(),
        MissingPayoffRule(),
        ProbabilityRule(),
        HurwiczAlphaRule(),
        ThresholdRule(),
        DecisionTreeRule(),
    )


__all__ = ["ValidationRule", "default_rules"]
