"""Critères d'évaluation et échelles qualitatives."""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Any, Final

from decidia.models._fields import (
    as_list,
    as_mapping,
    is_number,
    optional_number,
    optional_str,
    require_str,
)
from decidia.models.errors import CellValueError, ModelError, SchemaError

CellValue = float | str | None

_NUMBER_PATTERN: Final = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?")
_BLANKS: Final = str.maketrans("", "", "   ")


class Direction(Enum):
    """Sens d'optimisation d'un critère."""

    MAXIMIZE = "max"
    MINIMIZE = "min"


class CriterionKind(Enum):
    """Nature des valeurs d'un critère."""

    QUANTITATIVE = "quantitative"
    QUALITATIVE = "qualitative"


def parse_number(text: str) -> float:
    """Convertit une saisie française (``1 234,5``, ``−2``) en nombre fini."""
    cleaned = text.translate(_BLANKS).replace(",", ".").replace("−", "-")
    if not _NUMBER_PATTERN.fullmatch(cleaned):
        raise CellValueError(f"Nombre invalide : {text!r}")
    value = float(cleaned)
    if not math.isfinite(value):
        raise CellValueError(f"Nombre trop grand : {text!r}")
    return value


@dataclass(frozen=True, slots=True)
class ScaleLevel:
    """Un échelon d'une échelle qualitative : son libellé et sa valeur numérique."""

    label: str
    value: float


@dataclass(frozen=True, slots=True)
class QualitativeScale:
    """Échelle qui convertit des libellés en nombres, dans l'ordre de saisie."""

    levels: tuple[ScaleLevel, ...]

    def __post_init__(self) -> None:
        labels = [level.label.strip().casefold() for level in self.levels]
        values = [level.value for level in self.levels]
        if not all(labels):
            raise ModelError("Un échelon de l'échelle n'a pas de libellé.")
        if len(set(labels)) != len(labels):
            raise ModelError("Deux échelons de l'échelle portent le même libellé.")
        if len(set(values)) != len(values):
            raise ModelError("Deux échelons de l'échelle portent la même valeur.")
        if not all(math.isfinite(value) for value in values):
            raise ModelError("Les valeurs de l'échelle doivent être finies.")

    @classmethod
    def from_pairs(cls, pairs: Iterable[tuple[str, float]]) -> QualitativeScale:
        """Crée une échelle à partir de couples ``(libellé, valeur)``."""
        return cls(tuple(ScaleLevel(label, float(value)) for label, value in pairs))

    def value_of(self, label: str) -> float | None:
        """Renvoie la valeur d'un libellé, sans tenir compte de la casse."""
        wanted = label.strip().casefold()
        for level in self.levels:
            if level.label.strip().casefold() == wanted:
                return level.value
        return None

    def label_of(self, value: float) -> str | None:
        """Renvoie le libellé associé à une valeur numérique."""
        for level in self.levels:
            if math.isclose(level.value, value, rel_tol=1e-9, abs_tol=1e-12):
                return level.label
        return None

    def to_dict(self) -> list[dict[str, Any]]:
        """Renvoie la forme JSON de l'échelle."""
        return [{"label": level.label, "value": level.value} for level in self.levels]

    @classmethod
    def from_dict(cls, data: object) -> QualitativeScale:
        """Reconstruit une échelle depuis sa forme JSON."""
        levels = []
        for item in as_list(data, "Échelle qualitative"):
            entry = as_mapping(item, "Échelon")
            value = optional_number(entry, "value")
            if value is None:
                raise SchemaError("Un échelon n'a pas de valeur numérique.")
            levels.append(ScaleLevel(require_str(entry, "label"), value))
        return cls(tuple(levels))


@dataclass(frozen=True, slots=True)
class Criterion:
    """Critère immuable ; ``DecisionProject`` remplace l'instance à chaque modification.

    Le sens peut rester ``None`` pendant la saisie : le validateur le signale.
    Les bornes délimitent les valeurs acceptées et sont indépendantes du sens.
    Les poids vivent uniquement dans ``WeightSet``.
    """

    id: str
    name: str
    unit: str = ""
    direction: Direction | None = None
    kind: CriterionKind = CriterionKind.QUANTITATIVE
    scale: QualitativeScale | None = None
    lower_bound: float | None = None
    upper_bound: float | None = None
    description: str = ""

    def __post_init__(self) -> None:
        for name in ("lower_bound", "upper_bound"):
            bound = getattr(self, name)
            if bound is None:
                continue
            if not math.isfinite(bound):
                raise ModelError("Les bornes d'un critère doivent être finies.")
            object.__setattr__(self, name, float(bound))
        if (
            self.lower_bound is not None
            and self.upper_bound is not None
            and self.lower_bound > self.upper_bound
        ):
            raise ModelError("La borne min d'un critère dépasse sa borne max.")

    def to_number(self, raw: CellValue) -> float:
        """Convertit le contenu brut d'une cellule ; lève ``CellValueError`` sinon."""
        if raw is None:
            raise CellValueError("Cellule vide.")
        if self.kind is CriterionKind.QUALITATIVE:
            return self._scale_value(raw)
        return parse_number(raw) if isinstance(raw, str) else raw

    def in_bounds(self, value: float) -> bool:
        """Indique si ``value`` respecte les bornes du critère."""
        if self.lower_bound is not None and value < self.lower_bound:
            return False
        return self.upper_bound is None or value <= self.upper_bound

    def _scale_value(self, raw: float | str) -> float:
        if self.scale is None:
            raise CellValueError("Le critère n'a pas d'échelle.")
        if isinstance(raw, str):
            value = self.scale.value_of(raw)
            if value is not None:
                return value
            raw = parse_number(raw)
        if self.scale.label_of(raw) is None:
            raise CellValueError(f"Valeur hors échelle : {raw}")
        return raw

    def to_dict(self) -> dict[str, Any]:
        """Renvoie la forme JSON du critère."""
        return {
            "id": self.id,
            "name": self.name,
            "unit": self.unit,
            "direction": self.direction.value if self.direction else None,
            "kind": self.kind.value,
            "scale": self.scale.to_dict() if self.scale else None,
            "lower_bound": self.lower_bound,
            "upper_bound": self.upper_bound,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Criterion:
        """Reconstruit un critère depuis sa forme JSON."""
        direction = data.get("direction")
        scale = data.get("scale")
        return cls(
            id=require_str(data, "id"),
            name=require_str(data, "name"),
            unit=optional_str(data, "unit"),
            direction=Direction(direction) if direction is not None else None,
            kind=CriterionKind(data.get("kind", CriterionKind.QUANTITATIVE.value)),
            scale=QualitativeScale.from_dict(scale) if scale is not None else None,
            lower_bound=optional_number(data, "lower_bound"),
            upper_bound=optional_number(data, "upper_bound"),
            description=optional_str(data, "description"),
        )


def is_cell_value(value: object) -> bool:
    """Indique si ``value`` est un contenu de cellule valide dans un document JSON."""
    return value is None or isinstance(value, str) or is_number(value)
