"""Jetons de design Decidia et rendu des feuilles de style QSS.

Les valeurs viennent du fichier ``decidia-tokens.json`` du handoff de Claude
Design. Un jeton ``color.bg.app`` s'écrit ``@color.bg.app`` dans le gabarit.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

# Couleurs du thème clair.
LIGHT: Final[Mapping[str, str]] = MappingProxyType({
    "color.bg.app": "#F4F5F8",
    "color.bg.surface": "#FFFFFF",
    "color.bg.surface-alt": "#F8F9FB",
    "color.bg.sunken": "#EEF0F4",
    "color.bg.hover": "#F1F3F7",
    "color.bg.pressed": "#E6E9F0",
    "color.bg.selected": "#E8ECF5",
    "color.bg.inverse": "#14213D",
    "color.bg.overlay": "rgba(20, 33, 61, 48%)",
    "color.text.primary": "#14213D",
    "color.text.secondary": "#4A5372",
    "color.text.muted": "#646D89",
    "color.text.disabled": "#A3AABF",
    "color.text.inverse": "#FFFFFF",
    "color.text.on-accent": "#14213D",
    "color.text.on-danger": "#FFFFFF",
    "color.text.link": "#2B4279",
    "color.border.subtle": "#EDEFF4",
    "color.border.default": "#E3E6EE",
    "color.border.strong": "#C3C8D6",
    "color.border.control": "#8790AB",
    "color.border.focus": "#14213D",
    "color.focus.ring": "rgba(20, 33, 61, 18%)",
    "color.accent.decision": "#E89B2E",
    "color.accent.decision-hover": "#DA8C1D",
    "color.accent.decision-pressed": "#C67C12",
    "color.accent.decision-subtle": "#FDF3E4",
    "color.accent.decision-border": "#F3CF9A",
    "color.neutral.data": "#8790AB",
    "color.neutral.data-subtle": "#E9ECF2",
    "color.status.error.fg": "#C23B3B",
    "color.status.error.hover": "#A93232",
    "color.status.error.pressed": "#922B2B",
    "color.status.error.bg": "#FCEDEC",
    "color.status.error.border": "#EDB7B2",
    "color.status.success.fg": "#1A7F53",
    "color.status.success.bg": "#E7F4ED",
    "color.status.success.border": "#B5DCC6",
    "color.status.warning.fg": "#776800",
    "color.status.warning.bg": "#FAF4D3",
    "color.status.warning.border": "#E2D27A",
    "color.sidebar.bg": "#14213D",
    "color.sidebar.hover": "#1C2B4B",
    "color.sidebar.active": "#22325A",
    "color.sidebar.line": "#26345A",
    "color.sidebar.border": "#14213D",
    "color.sidebar.text": "#FFFFFF",
    "color.sidebar.text-secondary": "#C3CADD",
    "color.sidebar.text-muted": "#8790AB",
    "color.sidebar.accent": "#F0A53A",
    "color.tooltip.bg": "#14213D",
    "color.tooltip.text": "#FFFFFF",
    "color.chart.1": "#E89B2E",
    "color.chart.2": "#2F4A73",
    "color.chart.3": "#5B7DB1",
    "color.chart.4": "#4E8C8C",
    "color.chart.5": "#8790AB",
    "color.chart.6": "#7569A6",
    "color.chart.7": "#8FB3C9",
    "color.chart.8": "#8FA79A",
    "color.chart.grid": "#EDEFF4",
    "color.chart.axis": "#646D89",
    "color.heat.1": "#22365E",
    "color.heat.2": "#4C6A9C",
    "color.heat.3": "#9DB0D2",
    "color.heat.4": "#CBD5E7",
    "color.heat.5": "#EBEFF6",
    "color.heat.on-1": "#FFFFFF",
    "color.heat.on-2": "#FFFFFF",
    "color.heat.on-3": "#14213D",
    "color.heat.on-4": "#14213D",
    "color.heat.on-5": "#4A5372",
})

# Couleurs du thème sombre.
DARK: Final[Mapping[str, str]] = MappingProxyType({
    "color.bg.app": "#0B1428",
    "color.bg.surface": "#14213D",
    "color.bg.surface-alt": "#182746",
    "color.bg.sunken": "#0F1A31",
    "color.bg.hover": "#1B2B4C",
    "color.bg.pressed": "#213259",
    "color.bg.selected": "#22355E",
    "color.bg.inverse": "#FFFFFF",
    "color.bg.overlay": "rgba(3, 7, 16, 66%)",
    "color.text.primary": "#FFFFFF",
    "color.text.secondary": "#C3CADD",
    "color.text.muted": "#8E99B8",
    "color.text.disabled": "#4F5B7A",
    "color.text.inverse": "#14213D",
    "color.text.on-accent": "#14213D",
    "color.text.on-danger": "#14213D",
    "color.text.link": "#AFC0E8",
    "color.border.subtle": "#1D2B4B",
    "color.border.default": "#26345A",
    "color.border.strong": "#3A4B78",
    "color.border.control": "#7D88A8",
    "color.border.focus": "#FFFFFF",
    "color.focus.ring": "rgba(255, 255, 255, 22%)",
    "color.accent.decision": "#F0A53A",
    "color.accent.decision-hover": "#F4B456",
    "color.accent.decision-pressed": "#E0962C",
    "color.accent.decision-subtle": "#3A3127",
    "color.accent.decision-border": "#6B5230",
    "color.neutral.data": "#7D88A8",
    "color.neutral.data-subtle": "#22304F",
    "color.status.error.fg": "#F2827A",
    "color.status.error.hover": "#F59C95",
    "color.status.error.pressed": "#F7B3AD",
    "color.status.error.bg": "#3A2230",
    "color.status.error.border": "#6E3040",
    "color.status.success.fg": "#5CCB95",
    "color.status.success.bg": "#133A33",
    "color.status.success.border": "#1E5C48",
    "color.status.warning.fg": "#E9CD4E",
    "color.status.warning.bg": "#34331F",
    "color.status.warning.border": "#625A22",
    "color.sidebar.bg": "#111C36",
    "color.sidebar.hover": "#1A2849",
    "color.sidebar.active": "#22325A",
    "color.sidebar.line": "#26345A",
    "color.sidebar.border": "#26345A",
    "color.sidebar.text": "#FFFFFF",
    "color.sidebar.text-secondary": "#C3CADD",
    "color.sidebar.text-muted": "#8790AB",
    "color.sidebar.accent": "#F0A53A",
    "color.tooltip.bg": "#2B3B66",
    "color.tooltip.text": "#FFFFFF",
    "color.chart.1": "#F0A53A",
    "color.chart.2": "#A9BCE0",
    "color.chart.3": "#6F92C9",
    "color.chart.4": "#5FA6A3",
    "color.chart.5": "#7D88A8",
    "color.chart.6": "#9A8ED0",
    "color.chart.7": "#8CB8CF",
    "color.chart.8": "#93AE9F",
    "color.chart.grid": "#1D2B4B",
    "color.chart.axis": "#8E99B8",
    "color.heat.1": "#C9D6F2",
    "color.heat.2": "#8FA7D6",
    "color.heat.3": "#4F6699",
    "color.heat.4": "#2C3D66",
    "color.heat.5": "#1B2848",
    "color.heat.on-1": "#14213D",
    "color.heat.on-2": "#14213D",
    "color.heat.on-3": "#FFFFFF",
    "color.heat.on-4": "#FFFFFF",
    "color.heat.on-5": "#C3CADD",
})

# Typographie, espacements, rayons et dimensions, communs aux deux thèmes.
# ``font.family.mono`` vient des maquettes (extraits de code et de jetons).
COMMON: Final[Mapping[str, str]] = MappingProxyType({
    "font.family": "\"Inter\", \"Segoe UI\", sans-serif",
    "font.size.display": "28px",
    "font.line.display": "36px",
    "font.size.h1": "22px",
    "font.line.h1": "28px",
    "font.size.h2": "15px",
    "font.line.h2": "24px",
    "font.size.body": "13px",
    "font.line.body": "20px",
    "font.size.small": "12px",
    "font.line.small": "16px",
    "font.size.overline": "11px",
    "font.line.overline": "16px",
    "font.weight.regular": "400",
    "font.weight.medium": "500",
    "font.weight.semibold": "600",
    "space.1": "4px",
    "space.2": "8px",
    "space.3": "12px",
    "space.4": "16px",
    "space.5": "24px",
    "space.6": "32px",
    "space.7": "48px",
    "radius.sm": "4px",
    "radius.md": "6px",
    "radius.lg": "8px",
    "size.control.sm": "28px",
    "size.control.md": "32px",
    "size.control.lg": "40px",
    "size.row.table": "44px",
    "size.row.grid": "40px",
    "size.header.table": "40px",
    "size.sidebar.expanded": "248px",
    "size.sidebar.collapsed": "64px",
    "size.topbar": "56px",
    "size.statusbar": "28px",
    "size.footer": "64px",
    "size.icon": "16px",
    "font.family.mono": "\"JetBrains Mono\", \"Consolas\", monospace",
})

THEMES: Final[Mapping[str, Mapping[str, str]]] = MappingProxyType({
    "light": LIGHT,
    "dark": DARK,
})

_TOKEN_PATTERN: Final = re.compile(r"@([a-z][a-z0-9]*(?:[.-][a-z0-9]+)*)")


def tokens_for(theme: str) -> dict[str, str]:
    """Renvoie tous les jetons d'un thème : ses couleurs et les jetons communs."""
    try:
        colors = THEMES[theme]
    except KeyError:
        raise ValueError(f"Thème inconnu : {theme!r}") from None
    return {**COMMON, **colors}


def render_qss(template: str, theme: str) -> str:
    """Remplace chaque ``@jeton`` du gabarit par sa valeur dans le thème donné.

    Lève ``KeyError`` si le gabarit cite un jeton qui n'existe pas.
    """
    tokens = tokens_for(theme)

    def substitute(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in tokens:
            raise KeyError(f"Jeton inconnu dans le gabarit QSS : @{name}")
        return tokens[name]

    return _TOKEN_PATTERN.sub(substitute, template)
