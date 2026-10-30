"""Option parmi lesquelles le décideur choisit."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from decidia.models._fields import optional_bool, optional_str, require_str


@dataclass(frozen=True, slots=True)
class Alternative:
    """Alternative immuable ; ``DecisionProject`` remplace l'instance à chaque modification.

    Une alternative inactive reste dans le projet mais sort des calculs.
    """

    id: str
    name: str
    description: str = ""
    active: bool = True

    def to_dict(self) -> dict[str, Any]:
        """Renvoie la forme JSON de l'alternative."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "active": self.active,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Alternative:
        """Reconstruit une alternative depuis sa forme JSON."""
        return cls(
            id=require_str(data, "id"),
            name=require_str(data, "name"),
            description=optional_str(data, "description"),
            active=optional_bool(data, "active", True),
        )
