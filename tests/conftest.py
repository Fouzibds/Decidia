"""Fixtures partagées : les noms de domaine n'existent que dans les données de test."""

from __future__ import annotations

import pytest

from decidia.models import DecisionProject, Direction


@pytest.fixture
def project() -> DecisionProject:
    """Projet complet et valide : 2 alternatives × 2 critères."""
    result = DecisionProject(name="Choix du fournisseur", alternative_label="Fournisseur")
    first = result.add_alternative("F1")
    second = result.add_alternative("F2")
    price = result.add_criterion("Prix", unit="DA", direction=Direction.MINIMIZE, lower_bound=0)
    quality = result.add_criterion("Qualité", direction=Direction.MAXIMIZE)
    result.set_cell(first.id, price.id, 100)
    result.set_cell(first.id, quality.id, 3)
    result.set_cell(second.id, price.id, 120)
    result.set_cell(second.id, quality.id, 4)
    result.set_weight(price.id, 0.6)
    result.set_weight(quality.id, 0.4)
    return result
