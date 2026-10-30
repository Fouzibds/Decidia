"""Génère ``light.qss`` et ``dark.qss`` à partir du gabarit et des jetons.

Commande : ``python -m decidia.ui.theme.build_qss``
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from decidia.ui.theme.tokens import THEMES, render_qss

THEME_DIR: Final = Path(__file__).resolve().parent
TEMPLATE_PATH: Final = THEME_DIR / "decidia.qss.tpl"
_HEADER: Final = (
    "/* Fichier généré par decidia.ui.theme.build_qss : modifier decidia.qss.tpl ou tokens.py. */"
)


def build_theme(theme: str) -> str:
    """Renvoie le contenu de la feuille de style d'un thème."""
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    return f"{_HEADER}\n\n{render_qss(template, theme)}"


def write_themes() -> list[Path]:
    """Écrit une feuille de style par thème et renvoie leurs chemins."""
    written = []
    for theme in THEMES:
        path = THEME_DIR / f"{theme}.qss"
        path.write_text(build_theme(theme), encoding="utf-8", newline="\n")
        written.append(path)
    return written


if __name__ == "__main__":
    for written_path in write_themes():
        print(written_path)
