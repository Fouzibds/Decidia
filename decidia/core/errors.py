"""Exceptions de la logique métier."""

from __future__ import annotations


class ComputationError(ValueError):
    """Un calcul est impossible avec les données fournies."""
