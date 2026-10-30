"""Écran 0 : accueil, projets récents et modèles."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from decidia.services import ProjectFormatError, ProjectRepository, TemplateInfo
from decidia.ui.context import AppContext
from decidia.ui.screens.base import Screen
from decidia.ui.widgets.common import (
    Card,
    ClickableCard,
    InfoNote,
    button,
    clear_layout,
    configure_table,
    icon_label,
    label,
    scroll,
)
from decidia.ui.widgets.sidebar import Logo

logger = logging.getLogger(__name__)

_TEMPLATE_ICONS = {
    "fournisseur": "truck",
    "laptop": "laptop",
    "projet": "folder-kanban",
    "incertitude": "shuffle",
}


class HomeScreen(Screen):
    """Point de départ : nouveau projet, projet récent ou modèle."""

    def __init__(self, context: AppContext) -> None:
        super().__init__(context)
        content = QWidget()
        outer = QVBoxLayout(content)
        outer.setContentsMargins(40, 40, 40, 32)
        outer.setSpacing(32)

        hero = QHBoxLayout()
        hero.setSpacing(24)
        self._logo = Logo(72, 61, "#8790AB", "#14213D", "#E89B2E")
        hero.addWidget(self._logo)
        titles = QVBoxLayout()
        titles.setSpacing(4)
        titles.addWidget(label("Bienvenue dans Decidia", "display"))
        titles.addWidget(
            label(
                "Structurez une décision multicritère, de la définition du problème jusqu'à "
                "une recommandation argumentée et exportable.",
                wrap=True,
            )
        )
        hero.addLayout(titles, 1)
        self.open_button = button(
            context,
            "Ouvrir un projet…",
            icon="folder-open",
            size="lg",
            on_click=lambda: self.shell.open_project_dialog(),
            tooltip="Ctrl+O",
        )
        self.new_button = button(
            context,
            "Nouveau projet",
            "primary",
            "plus",
            "lg",
            self._new_project,
            "Ctrl+N",
        )
        hero.addWidget(self.open_button)
        hero.addWidget(self.new_button)
        outer.addLayout(hero)

        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setColumnStretch(0, 17)
        grid.setColumnStretch(1, 10)
        self._filter = QLineEdit()
        self._filter.setPlaceholderText("Filtrer les projets")
        self._filter.setFixedWidth(220)
        self._filter.textChanged.connect(lambda _: self._fill_recent())
        self._recent_card = Card("Projets récents", actions=[self._filter], padding=0, spacing=0)
        recent_column = QVBoxLayout()
        recent_column.addWidget(self._recent_card)
        recent_column.addStretch(1)
        grid.addLayout(recent_column, 0, 0)

        self._models = QVBoxLayout()
        self._models.setSpacing(12)
        column = QVBoxLayout()
        column.setSpacing(12)
        column.addWidget(label("Démarrer depuis un modèle", "h2"))
        column.addWidget(label("Critères et sens préréglés", "small"))
        column.addLayout(self._models)
        column.addWidget(
            InfoNote(
                context,
                "Vous pouvez aussi déposer un fichier .moad.json sur cette fenêtre pour l'ouvrir.",
            )
        )
        column.addStretch(1)
        grid.addLayout(column, 0, 1)
        outer.addLayout(grid)
        outer.addStretch(1)

        wrapper = QHBoxLayout()
        wrapper.addStretch(1)
        content.setMaximumWidth(1180)
        wrapper.addWidget(content, 100)
        wrapper.addStretch(1)
        holder = QWidget()
        holder.setLayout(wrapper)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(scroll(holder))
        self._recent_table: QTableWidget | None = None
        self._rows: list[tuple[str, str, str, str, str]] = []

    def refresh(self) -> None:
        self._logo.set_colors(
            self.context.theme.token("color.neutral.data"),
            self.context.theme.token("color.text.primary"),
            self.context.theme.token("color.accent.decision"),
        )
        self._load_recent()
        self._fill_recent()
        self._fill_models()

    def _new_project(self) -> None:
        self.service.new_project()
        self.shell.navigate(1)

    def _load_recent(self) -> None:
        repository = ProjectRepository()
        self._rows = []
        for item in self.context.recent.paths():
            path = Path(item)
            try:
                project = repository.load(path)
                modified = datetime.fromtimestamp(path.stat().st_mtime).strftime("%d/%m/%Y")
            except (ProjectFormatError, OSError):
                logger.info("Projet récent indisponible : %s", path)
                continue
            scope = (
                f"{len(project.alternatives)} {project.alternative_label.lower()}(s), "
                f"{len(project.criteria)} critère(s)"
            )
            self._rows.append((project.name or path.name, scope, path.name, modified, item))

    def _fill_recent(self) -> None:
        body = self._recent_card.body
        clear_layout(body)
        wanted = self._filter.text().strip().casefold()
        rows = [row for row in self._rows if wanted in row[0].casefold()]
        if not self._rows:
            body.addWidget(self._empty_recent())
            return
        table = QTableWidget(len(rows), 3)
        configure_table(table, 52)
        table.setHorizontalHeaderLabels(["Projet", "Contenu", "Modifié"])
        table.horizontalHeader().setStretchLastSection(True)
        table.setColumnWidth(0, 320)
        table.setColumnWidth(1, 220)
        for index, (name, scope, file_name, modified, path) in enumerate(rows):
            first = QTableWidgetItem(f"{name}\n{file_name}")
            first.setData(Qt.ItemDataRole.UserRole, path)
            table.setItem(index, 0, first)
            table.setItem(index, 1, QTableWidgetItem(scope))
            table.setItem(index, 2, QTableWidgetItem(modified))
        table.setMinimumHeight(40 + 52 * max(len(rows), 1) + 4)
        table.cellClicked.connect(lambda row, _: self._open(table.item(row, 0)))
        self._recent_table = table
        body.addWidget(table)

    def _open(self, item: QTableWidgetItem) -> None:
        path = item.data(Qt.ItemDataRole.UserRole)
        if self.guarded(lambda: self.service.open_project(path)):
            self.context.recent.add(path)
            self.shell.navigate(1)

    def _empty_recent(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(24, 40, 24, 40)
        layout.setSpacing(8)
        icon = icon_label(self.context.theme, "folder-open", "color.text.muted", 32)
        layout.addWidget(icon, 0, Qt.AlignmentFlag.AlignHCenter)
        title = label("Aucun projet récent", "h2")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        detail = label(
            "Vos projets apparaîtront ici dès leur premier enregistrement. "
            "Créez-en un, ou partez d'un modèle prêt à l'emploi.",
            "small",
            wrap=True,
        )
        detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(detail)
        return widget

    def _fill_models(self) -> None:
        clear_layout(self._models)
        for template in self.service.templates.list_templates():
            self._models.addWidget(self._model_card(template))

    def _model_card(self, template: TemplateInfo) -> ClickableCard:
        card = ClickableCard()
        card.setObjectName(f"template-{template.key}")
        layout = QHBoxLayout(card)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)
        layout.addWidget(
            icon_label(
                self.context.theme,
                _TEMPLATE_ICONS.get(template.key, "file-text"),
                "color.text.secondary",
                24,
            )
        )
        texts = QVBoxLayout()
        texts.setSpacing(2)
        texts.addWidget(label(template.name, "body-strong", wrap=True))
        texts.addWidget(label(template.description, "small", wrap=True))
        layout.addLayout(texts, 1)
        layout.addWidget(icon_label(self.context.theme, "chevron-right", "color.text.muted"))
        card.clicked.connect(lambda: self._use_template(template.key))
        return card

    def _use_template(self, key: str) -> None:
        self.service.new_from_template(key)
        self.shell.navigate(1)
