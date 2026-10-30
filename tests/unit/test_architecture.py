"""Vérifie automatiquement les règles d'architecture du projet."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2] / "decidia"
BUSINESS_LAYERS = ("models", "core", "services")
DOMAIN_WORDS = re.compile(
    r"\b(fournisseurs?|suppliers?|vendors?|prix|prices?|laptops?|ordinateurs?|d[ée]lais?"
    r"|livraisons?|certifications?)\b",
    re.IGNORECASE,
)
LAYER_RANK = {"models": 0, "core": 1, "services": 2, "visualization": 3, "ui": 4}


def _python_files(*layers: str) -> list[Path]:
    return [path for layer in layers for path in sorted((ROOT / layer).rglob("*.py"))]


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


@pytest.mark.parametrize("path", _python_files(*BUSINESS_LAYERS), ids=lambda path: path.name)
def test_business_code_never_imports_qt(path: Path) -> None:
    assert not {m for m in _imported_modules(path) if m.split(".")[0] in {"PySide6", "PyQt6"}}


@pytest.mark.parametrize("path", _python_files("visualization"), ids=lambda path: path.name)
def test_visualization_never_imports_qt(path: Path) -> None:
    assert not {m for m in _imported_modules(path) if m.split(".")[0] == "PySide6"}


@pytest.mark.parametrize("path", _python_files(*BUSINESS_LAYERS), ids=lambda path: path.name)
def test_business_code_has_no_domain_word(path: Path) -> None:
    assert DOMAIN_WORDS.findall(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("path", _python_files(*LAYER_RANK), ids=lambda path: path.name)
def test_layers_only_depend_on_previous_layers(path: Path) -> None:
    layer = path.relative_to(ROOT).parts[0]
    for module in _imported_modules(path):
        parts = module.split(".")
        if parts[0] == "decidia" and len(parts) > 1:
            assert LAYER_RANK[parts[1]] <= LAYER_RANK[layer], f"{path.name} importe {module}"
