"""Exceptions de la couche modèle."""

from __future__ import annotations


class ModelError(ValueError):
    """Opération refusée : elle casserait la cohérence du modèle."""


class CellValueError(ModelError):
    """Une cellule ne peut pas être convertie en nombre."""


class SchemaError(ModelError):
    """Un document de projet est mal formé ou d'une version inconnue."""
