"""Normalisation de la matrice de décision."""

from decidia.core.normalization.techniques import (
    MaxNormalizer,
    MinMaxNormalizer,
    Normalizer,
    SumNormalizer,
    VectorNormalizer,
    all_normalizers,
    get_normalizer,
    oriented_matrix,
)

__all__ = [
    "MaxNormalizer",
    "MinMaxNormalizer",
    "Normalizer",
    "SumNormalizer",
    "VectorNormalizer",
    "all_normalizers",
    "get_normalizer",
    "oriented_matrix",
]
