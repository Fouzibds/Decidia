"""Les six fonctions de préférence de PROMETHEE (Brans et Vincke, 1985)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from typing import Any, ClassVar

import numpy as np

from decidia.core.problem import FloatArray
from decidia.models import PreferenceKind


class PreferenceFunction(ABC):
    """Transforme un écart orienté d en préférence comprise entre 0 et 1."""

    kind: ClassVar[PreferenceKind]
    label: ClassVar[str]
    thresholds: ClassVar[tuple[str, ...]] = ()

    @abstractmethod
    def __call__(self, gaps: FloatArray) -> FloatArray:
        """Renvoie la préférence de chaque écart ; un écart négatif ou nul donne 0."""


class UsualPreference(PreferenceFunction):
    """P = 1 dès que d > 0."""

    kind = PreferenceKind.USUAL
    label = "Usuelle"

    def __call__(self, gaps: FloatArray) -> FloatArray:
        return (gaps > 0).astype(np.float64)


class UShapePreference(PreferenceFunction):
    """P = 1 dès que d > q."""

    kind = PreferenceKind.U_SHAPE
    label = "En U"
    thresholds = ("q",)

    def __init__(self, q: float) -> None:
        self._q = q

    def __call__(self, gaps: FloatArray) -> FloatArray:
        return (gaps > self._q).astype(np.float64)


class VShapePreference(PreferenceFunction):
    """P = d / p jusqu'à p, puis 1."""

    kind = PreferenceKind.V_SHAPE
    label = "En V"
    thresholds = ("p",)

    def __init__(self, p: float) -> None:
        self._p = p

    def __call__(self, gaps: FloatArray) -> FloatArray:
        if self._p == 0:
            return (gaps > 0).astype(np.float64)
        return np.clip(gaps / self._p, 0.0, 1.0)


class LevelPreference(PreferenceFunction):
    """P = 0 jusqu'à q, 1/2 jusqu'à p, puis 1."""

    kind = PreferenceKind.LEVEL
    label = "À paliers"
    thresholds = ("q", "p")

    def __init__(self, q: float, p: float) -> None:
        self._q = q
        self._p = p

    def __call__(self, gaps: FloatArray) -> FloatArray:
        return np.where(gaps > self._p, 1.0, np.where(gaps > self._q, 0.5, 0.0))


class LinearPreference(PreferenceFunction):
    """P = 0 jusqu'à q, (d − q) / (p − q) jusqu'à p, puis 1."""

    kind = PreferenceKind.LINEAR
    label = "Linéaire"
    thresholds = ("q", "p")

    def __init__(self, q: float, p: float) -> None:
        self._q = q
        self._p = p

    def __call__(self, gaps: FloatArray) -> FloatArray:
        if self._p == self._q:
            return (gaps > self._q).astype(np.float64)
        return np.clip((gaps - self._q) / (self._p - self._q), 0.0, 1.0)


class GaussianPreference(PreferenceFunction):
    """P = 1 − exp(−d² / 2s²) pour d > 0."""

    kind = PreferenceKind.GAUSSIAN
    label = "Gaussienne"
    thresholds = ("s",)

    def __init__(self, s: float) -> None:
        self._s = s

    def __call__(self, gaps: FloatArray) -> FloatArray:
        return np.where(gaps > 0, 1.0 - np.exp(-(gaps**2) / (2 * self._s**2)), 0.0)


PREFERENCE_CLASSES: dict[PreferenceKind, type[PreferenceFunction]] = {
    item.kind: item
    for item in (
        UsualPreference,
        UShapePreference,
        VShapePreference,
        LevelPreference,
        LinearPreference,
        GaussianPreference,
    )
}


def build_preference(settings: Mapping[str, Any] | None) -> PreferenceFunction:
    """Crée la fonction d'un critère ; sans réglage, c'est la fonction usuelle."""
    entry = settings or {}
    kind = PreferenceKind(entry.get("function", PreferenceKind.USUAL.value))
    cls = PREFERENCE_CLASSES[kind]
    return cls(*(float(entry[name]) for name in cls.thresholds))
