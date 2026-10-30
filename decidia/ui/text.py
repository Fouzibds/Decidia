"""Écriture française des nombres et des libellés à l'écran."""

from __future__ import annotations

from decidia.core.validation.formatting import format_fixed, format_number

__all__ = ["format_fixed", "format_number", "parse_french", "plural", "pluralize", "score"]


def plural(label: str) -> str:
    """Met au pluriel le libellé des alternatives (Fournisseur → Fournisseurs)."""
    return label if label.endswith(("s", "x", "z")) else f"{label}s"


def pluralize(count: int, word: str) -> str:
    """Écrit « 3 erreurs » ou « 1 erreur »."""
    return f"{count} {word}{'s' if count > 1 else ''}"


def score(value: float) -> str:
    """Écrit un score à l'affichage."""
    return format_fixed(value, 3)


def parse_french(text: str) -> float | None:
    """Lit un nombre saisi avec une virgule ; ``None`` si le texte est vide ou invalide."""
    cleaned = text.strip().replace(" ", "").replace(" ", "").replace(",", ".")
    cleaned = cleaned.replace("−", "-")
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None
