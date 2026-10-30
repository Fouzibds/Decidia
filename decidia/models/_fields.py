"""Lecture typée des champs d'un document JSON déjà décodé."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from decidia.models.errors import SchemaError


def is_number(value: object) -> bool:
    """Indique si ``value`` est un nombre (un booléen n'en est pas un)."""
    return isinstance(value, int | float) and not isinstance(value, bool)


def as_mapping(data: object, context: str) -> Mapping[str, Any]:
    """Vérifie que ``data`` est un objet JSON."""
    if not isinstance(data, Mapping):
        raise SchemaError(f"{context} : objet attendu.")
    return data


def as_list(data: object, context: str) -> list[Any]:
    """Vérifie que ``data`` est une liste JSON."""
    if not isinstance(data, list):
        raise SchemaError(f"{context} : liste attendue.")
    return data


def require_str(data: Mapping[str, Any], key: str) -> str:
    """Lit un champ texte obligatoire."""
    if key not in data:
        raise SchemaError(f"Champ manquant : {key}.")
    value = data[key]
    if not isinstance(value, str):
        raise SchemaError(f"Le champ {key} doit être un texte.")
    return value


def optional_str(data: Mapping[str, Any], key: str, default: str = "") -> str:
    """Lit un champ texte facultatif."""
    return require_str(data, key) if key in data else default


def optional_bool(data: Mapping[str, Any], key: str, default: bool) -> bool:
    """Lit un champ booléen facultatif."""
    value = data.get(key, default)
    if not isinstance(value, bool):
        raise SchemaError(f"Le champ {key} doit être un booléen.")
    return value


def optional_number(data: Mapping[str, Any], key: str) -> float | None:
    """Lit un champ numérique facultatif, ``None`` s'il est absent ou nul."""
    value = data.get(key)
    if value is None:
        return None
    if not is_number(value):
        raise SchemaError(f"Le champ {key} doit être un nombre.")
    return float(value)
