"""Catalogue des méthodes disponibles : l'écran E5 se construit à partir de lui."""

from __future__ import annotations

from collections.abc import Iterable

from decidia.core.mcda.ahp import AHPMethod
from decidia.core.mcda.base import MCDAMethod
from decidia.core.mcda.electre import ELECTREMethod
from decidia.core.mcda.promethee import PROMETHEEMethod
from decidia.core.mcda.saw import SAWMethod
from decidia.core.mcda.topsis import TOPSISMethod


class MethodRegistry:
    """Enregistre des méthodes et les retrouve par leur clé."""

    def __init__(self, methods: Iterable[MCDAMethod] = ()) -> None:
        self._methods: dict[str, MCDAMethod] = {}
        for method in methods:
            self.register(method)

    def register(self, method: MCDAMethod) -> None:
        """Ajoute une méthode ; sa clé doit être nouvelle."""
        if method.key in self._methods:
            raise ValueError(f"Méthode déjà enregistrée : {method.key}")
        self._methods[method.key] = method

    def get(self, key: str) -> MCDAMethod:
        """Renvoie une méthode par sa clé."""
        try:
            return self._methods[key]
        except KeyError:
            raise ValueError(f"Méthode inconnue : {key}") from None

    def __contains__(self, key: str) -> bool:
        return key in self._methods

    @property
    def methods(self) -> tuple[MCDAMethod, ...]:
        """Méthodes enregistrées, dans l'ordre d'ajout."""
        return tuple(self._methods.values())

    @property
    def keys(self) -> tuple[str, ...]:
        """Clés des méthodes, dans l'ordre d'ajout."""
        return tuple(self._methods)


def default_registry() -> MethodRegistry:
    """Renvoie le catalogue des méthodes du logiciel."""
    return MethodRegistry(
        [SAWMethod(), TOPSISMethod(), AHPMethod(), ELECTREMethod(), PROMETHEEMethod()]
    )
