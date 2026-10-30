"""Jetons, génération des feuilles QSS et lecture de ces feuilles par Qt."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from decidia.ui.theme import build_qss
from decidia.ui.theme.tokens import COMMON, DARK, LIGHT, THEMES, render_qss, tokens_for


@pytest.mark.parametrize("theme", THEMES)
def test_generated_files_are_up_to_date(theme: str) -> None:
    path = build_qss.THEME_DIR / f"{theme}.qss"
    assert path.read_text(encoding="utf-8") == build_qss.build_theme(theme)


@pytest.mark.parametrize("theme", THEMES)
def test_no_token_is_left_unresolved(theme: str) -> None:
    assert "@" not in build_qss.build_theme(theme)


@pytest.mark.parametrize("theme", THEMES)
def test_every_stylesheet_image_exists(theme: str) -> None:
    content = build_qss.stylesheet(theme)
    assert build_qss.ASSETS_PLACEHOLDER not in content
    paths = re.findall(r"url\((.+?)\)", content)
    assert paths
    assert all(Path(item).is_file() for item in paths)


def test_themes_define_the_same_tokens() -> None:
    assert set(LIGHT) == set(DARK)


def test_only_colors_differ_between_themes() -> None:
    light, dark = build_qss.build_theme("light"), build_qss.build_theme("dark")
    pattern = re.compile(r"#[0-9A-Fa-f]{6}|rgba\([^)]*\)")
    assert pattern.sub("X", light) == pattern.sub("X", dark)


def test_key_design_values() -> None:
    assert LIGHT["color.accent.decision"] == "#E89B2E"
    assert DARK["color.accent.decision"] == "#F0A53A"
    assert LIGHT["color.text.primary"] == "#14213D"
    assert COMMON["size.sidebar.expanded"] == "248px"
    assert COMMON["radius.lg"] == "8px"
    assert COMMON["space.5"] == "24px"


def test_tokens_for_merges_common_tokens() -> None:
    tokens = tokens_for("dark")
    assert tokens["font.size.body"] == "13px"
    assert tokens["color.bg.app"] == "#0B1428"


def test_unknown_theme_is_refused() -> None:
    with pytest.raises(ValueError, match="Thème inconnu"):
        tokens_for("rose")


def test_render_keeps_longest_token_name() -> None:
    result = render_qss("a: @color.bg.surface-alt; b: @color.bg.surface;", "light")
    assert result == "a: #F8F9FB; b: #FFFFFF;"


def test_unknown_token_is_refused() -> None:
    with pytest.raises(KeyError, match="@color.absent"):
        render_qss("a: @color.absent;", "light")


def test_tokens_match_the_design_handoff_when_available() -> None:
    source = (
        Path.home()
        / "Downloads/Design system et écrans Decidia-handoff"
        / "design-system-et-crans-decidia/project/decidia-tokens.json"
    )
    if not source.exists():
        pytest.skip("Handoff de design absent de ce poste.")
    design = json.loads(source.read_text("utf-8"))
    assert dict(LIGHT) == design["light"]
    assert dict(DARK) == design["dark"]
    assert design["common"].items() <= COMMON.items()


@pytest.mark.parametrize("theme", THEMES)
def test_qt_parses_the_stylesheet(theme: str, qtbot) -> None:
    from PySide6.QtCore import qInstallMessageHandler
    from PySide6.QtWidgets import QApplication, QPushButton, QTableWidget, QVBoxLayout, QWidget

    messages: list[str] = []
    previous = qInstallMessageHandler(lambda _type, _context, text: messages.append(text))
    application = QApplication.instance()
    original = application.styleSheet()
    try:
        application.setStyleSheet(build_qss.build_theme(theme))
        window = QWidget()
        qtbot.addWidget(window)
        layout = QVBoxLayout(window)
        button = QPushButton("Continuer")
        button.setProperty("variant", "primary")
        layout.addWidget(button)
        layout.addWidget(QTableWidget(2, 2))
        window.show()
        application.processEvents()
    finally:
        application.setStyleSheet(original)
        qInstallMessageHandler(previous)
    assert [text for text in messages if "parse" in text.lower()] == []
    assert button.height() == 32
