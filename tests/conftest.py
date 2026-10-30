"""Fixtures partagées : les noms de domaine n'existent que dans les données de test."""

from __future__ import annotations

import ctypes
import os
import sys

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


_exit_status = 0


def pytest_sessionfinish(exitstatus: int) -> None:
    global _exit_status
    _exit_status = int(exitstatus)


@pytest.hookimpl(tryfirst=True)
def pytest_unconfigure() -> None:
    """Quitte sans détruire Qt, en gardant le code de sortie de pytest.

    Après des dizaines de fenêtres créées dans une seule ``QApplication``, la destruction
    finale de Qt plante le processus de test, tests déjà terminés. L'application réelle
    n'a pas ce problème : ``tests/ui/test_lifecycle.py`` vérifie sa sortie dans un processus
    séparé.
    """
    if "PySide6.QtWidgets" not in sys.modules:
        return
    sys.stdout.flush()
    sys.stderr.flush()
    if sys.platform == "win32":
        # os._exit décharge encore les DLL de Qt, ce qui suffit à provoquer le plantage.
        current_process = ctypes.c_void_p(-1)
        ctypes.windll.kernel32.TerminateProcess(current_process, _exit_status)
    os._exit(_exit_status)
