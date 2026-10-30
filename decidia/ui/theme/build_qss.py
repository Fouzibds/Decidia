"""Génère ``light.qss`` et ``dark.qss`` à partir du gabarit et des jetons.

Commande : ``python -m decidia.ui.theme.build_qss``
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

from decidia.ui.theme.icons import ICON_PATHS
from decidia.ui.theme.tokens import THEMES, render_qss, tokens_for

THEME_DIR: Final = Path(__file__).resolve().parent
TEMPLATE_PATH: Final = THEME_DIR / "decidia.qss.tpl"
ASSETS_PLACEHOLDER: Final = "__THEME_ASSETS__"
_ASSETS: Final = {
    "chevron-down": "color.text.muted",
    "chevron-up": "color.text.muted",
    "check": "color.text.inverse",
    "minus": "color.text.inverse",
}
_HEADER: Final = (
    "/* Fichier généré par decidia.ui.theme.build_qss : modifier decidia.qss.tpl ou tokens.py. */"
)


def build_theme(theme: str) -> str:
    """Renvoie le contenu de la feuille de style d'un thème."""
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    return f"{_HEADER}\n\n{render_qss(template, theme)}"


def asset_svg(name: str, color: str) -> str:
    """Renvoie une icône en SVG, pour les images référencées par le QSS."""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="2.5" stroke-linecap="round" '
        f'stroke-linejoin="round"><path d="{ICON_PATHS[name]}"/></svg>\n'
    )


def write_assets(theme: str) -> None:
    """Écrit les images du QSS d'un thème."""
    folder = THEME_DIR / "assets" / theme
    folder.mkdir(parents=True, exist_ok=True)
    tokens = tokens_for(theme)
    for name, token in _ASSETS.items():
        (folder / f"{name}.svg").write_text(
            asset_svg(name, tokens[token]), encoding="utf-8", newline="\n"
        )


def stylesheet(theme: str) -> str:
    """Renvoie la feuille prête à charger, avec le chemin absolu des images."""
    path = (THEME_DIR / f"{theme}.qss").read_text(encoding="utf-8")
    return path.replace(ASSETS_PLACEHOLDER, (THEME_DIR / "assets" / theme).as_posix())


def write_themes() -> list[Path]:
    """Écrit une feuille de style par thème et renvoie leurs chemins."""
    written = []
    for theme in THEMES:
        write_assets(theme)
        path = THEME_DIR / f"{theme}.qss"
        path.write_text(build_theme(theme), encoding="utf-8", newline="\n")
        written.append(path)
    return written


if __name__ == "__main__":
    for written_path in write_themes():
        print(written_path)
