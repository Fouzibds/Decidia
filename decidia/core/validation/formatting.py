"""Écriture française des nombres dans les messages de validation."""

from __future__ import annotations

from typing import Final

_MINUS: Final = "−"


def _localized(text: str) -> str:
    return text.replace(".", ",")


def format_fixed(value: float, places: int = 2) -> str:
    """Écrit ``value`` avec un nombre fixe de décimales : ``−0,20``."""
    sign = _MINUS if value < 0 else ""
    return sign + _localized(f"{abs(value):.{places}f}")


def format_number(value: float) -> str:
    """Écrit ``value`` sans zéros superflus : ``120``, ``0,5``."""
    sign = _MINUS if value < 0 else ""
    return sign + _localized(f"{abs(value):.10g}")


def format_total(value: float) -> str:
    """Écrit une somme à comparer à 1, sans jamais l'arrondir à ``1,00``."""
    text = format_fixed(value)
    return format_fixed(value, 7) if text == "1,00" else text
