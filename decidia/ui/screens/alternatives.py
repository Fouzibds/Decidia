"""Écran 2 : gestion des alternatives."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from decidia.ui.context import AppContext
from decidia.ui.dialogs import ConfirmDialog
from decidia.ui.screens.base import StepScreen
from decidia.ui.text import pluralize
from decidia.ui.widgets.common import (
    Card,
    Segmented,
    button,
    configure_table,
    icon_label,
    label,
)

_ID, _NAME, _DESCRIPTION, _DATA, _STATUS = range(5)
_IMPORT_FILTER = "Tableaux (*.csv *.xlsx)"


class AlternativesScreen(StepScreen):
    """Tableau éditable : la matrice suit chaque ajout et chaque suppression."""

    def __init__(self, context: AppContext) -> None:
        super().__init__(context, "Étape 2 sur 8", "Alternatives")
        self._updating = False
        self.import_button = button(context, "Importer…", icon="upload", on_click=self._import)
        self.add_button = button(context, "Ajouter", icon="plus", on_click=self.add_alternative)
        self.header.actions.addWidget(self.import_button)
        self.header.actions.addWidget(self.add_button)

        self._stack = QStackedWidget()
        self._stack.addWidget(self._build_table())
        self._stack.addWidget(self._build_empty())
        self.body.addWidget(self._stack, 1)

        self.back_button(1, "Projet")
        self._next = self.next_button(3, "Critères et poids")
        QShortcut(QKeySequence(Qt.Key.Key_Delete), self.table, self.remove_selected)

    def _build_table(self) -> QWidget:
        card = Card(padding=0, spacing=0)
        bar = QHBoxLayout()
        bar.setContentsMargins(12, 10, 12, 10)
        bar.setSpacing(12)
        self.search = QLineEdit()
        self.search.setFixedWidth(260)
        self.search.textChanged.connect(lambda _: self._fill())
        self.filter = Segmented([("all", "Tous"), ("active", "Actifs"), ("inactive", "Inactifs")])
        self.filter.selected.connect(lambda _: self._fill())
        bar.addWidget(self.search)
        bar.addWidget(self.filter)
        bar.addStretch(1)
        self.duplicate_button = button(
            self.context, "Dupliquer", "ghost", "copy", on_click=self.duplicate_selected
        )
        self.remove_button = button(
            self.context, "Supprimer", "ghost", "trash-2", on_click=self.remove_selected
        )
        bar.addWidget(self.duplicate_button)
        bar.addWidget(self.remove_button)
        card.body.addLayout(bar)
        self.table = QTableWidget(0, 5)
        configure_table(self.table, 44, editable=True)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Nom", "Description", "Données de la matrice", "Statut"]
        )
        header = self.table.horizontalHeader()
        for column, width in ((_ID, 60), (_NAME, 210), (_DATA, 190), (_STATUS, 112)):
            self.table.setColumnWidth(column, width)
        header.setSectionResizeMode(_DESCRIPTION, QHeaderView.ResizeMode.Stretch)
        self.table.itemChanged.connect(self._on_item_changed)
        card.body.addWidget(self.table, 1)
        foot = QHBoxLayout()
        foot.setContentsMargins(16, 8, 16, 8)
        self.count = label("", "small")
        foot.addWidget(self.count)
        foot.addStretch(1)
        foot.addWidget(label("Double-clic : modifier · Suppr : supprimer", "small"))
        card.body.addLayout(foot)
        return card

    def _build_empty(self) -> QWidget:
        frame = QFrame()
        frame.setProperty("role", "dashed")
        frame.setMinimumHeight(500)
        layout = QVBoxLayout(frame)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(12)
        layout.addWidget(
            icon_label(self.context.theme, "users", "color.text.muted", 32),
            0,
            Qt.AlignmentFlag.AlignHCenter,
        )
        self.empty_title = label("", "h2")
        self.empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.empty_title)
        detail = label(
            "Ajoutez les options entre lesquelles vous devez choisir. Il en faut au moins deux "
            "pour lancer une analyse.",
            wrap=True,
        )
        detail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(detail)
        actions = QHBoxLayout()
        actions.addStretch(1)
        self.empty_add = button(
            self.context, "Ajouter", "primary", "plus", on_click=self.add_alternative
        )
        actions.addWidget(self.empty_add)
        actions.addWidget(
            button(
                self.context,
                "Importer un fichier CSV ou Excel",
                icon="upload",
                on_click=self._import,
            )
        )
        actions.addStretch(1)
        layout.addLayout(actions)
        return frame

    def add_alternative(self, name: str | None = None) -> None:
        """Ajoute une alternative et ouvre son nom à l'édition."""
        project = self.service.project
        chosen = name or f"{self.label} {len(project.alternatives) + 1}"
        alternative = self.service.add_alternative(chosen)
        self.refresh()
        for row in range(self.table.rowCount()):
            if self.table.item(row, _ID).text() == alternative.id:
                self.table.setCurrentCell(row, _NAME)
                if name is None:
                    self.table.editItem(self.table.item(row, _NAME))

    def _import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Importer", "", _IMPORT_FILTER)
        if path and self.guarded(lambda: self.service.import_alternatives(path)):
            self.shell.show_message("Import terminé", path)

    def _selected_id(self) -> str | None:
        row = self.table.currentRow()
        item = self.table.item(row, _ID) if row >= 0 else None
        return item.text() if item else None

    def remove_selected(self) -> None:
        """Supprime l'alternative sélectionnée, après confirmation."""
        selected = self._selected_id()
        if selected is None:
            return
        alternative = self.service.project.alternative(selected)
        count = len(self.service.project.criteria)
        dialog = ConfirmDialog(
            self.context,
            f"Supprimer {alternative.id} · {alternative.name} ?",
            f"Ses {count} valeurs dans la matrice de décision seront aussi supprimées. "
            "Vous pourrez annuler avec Ctrl+Z.",
            "Supprimer",
            note="Pour l'exclure de l'analyse sans perdre ses données, décochez plutôt "
            "« Actif » dans le tableau.",
        )
        if dialog.exec():
            self.service.remove_alternative(selected)

    def duplicate_selected(self) -> None:
        """Copie l'alternative sélectionnée, avec ses valeurs."""
        selected = self._selected_id()
        if selected is None:
            return
        project = self.service.project
        source = project.alternative(selected)
        copy = self.service.add_alternative(f"{source.name} (copie)", source.description)
        self.service.set_cells(
            (copy.id, item.id, project.cell(selected, item.id)) for item in project.criteria
        )

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._updating:
            return
        alternative_id = self.table.item(item.row(), _ID).text()
        current = self.service.project.alternative(alternative_id)
        if item.column() == _NAME and item.text() != current.name:
            self.service.update_alternative(alternative_id, name=item.text())
        elif item.column() == _DESCRIPTION and item.text() != current.description:
            self.service.update_alternative(alternative_id, description=item.text())
        elif item.column() == _STATUS:
            active = item.checkState() == Qt.CheckState.Checked
            if active != current.active:
                self.service.update_alternative(alternative_id, active=active)

    def _data_status(self, alternative_id: str) -> tuple[str, str]:
        issues = self.service.validation
        project = self.service.project
        if not project.alternative(alternative_id).active:
            return "Exclu des calculs", "color.text.muted"
        relevant = [
            issue
            for issue in issues
            if issue.alternative_id == alternative_id and issue.code in {"E03", "E04", "E05"}
        ]
        if not relevant:
            total = len(project.criteria)
            return f"{total} / {total} valeurs", "color.status.success.fg"
        texts = {
            "E03": "valeur manquante",
            "E04": "valeur non numérique",
            "E05": "valeur hors bornes",
        }
        code = relevant[0].code
        count = sum(1 for issue in relevant if issue.code == code)
        return f"{count} {texts[code]}", "color.status.error.fg"

    def _fill(self) -> None:
        project = self.service.project
        wanted = self.search.text().strip().casefold()
        kept = self.filter.current
        rows = [
            item
            for item in project.alternatives
            if wanted in item.name.casefold()
            and (
                kept == "all"
                or (kept == "active" and item.active)
                or (kept == "inactive" and not item.active)
            )
        ]
        self._updating = True
        self.table.setRowCount(len(rows))
        for row, alternative in enumerate(rows):
            identifier = QTableWidgetItem(alternative.id)
            identifier.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.table.setItem(row, _ID, identifier)
            self.table.setItem(row, _NAME, QTableWidgetItem(alternative.name))
            self.table.setItem(row, _DESCRIPTION, QTableWidgetItem(alternative.description))
            text, token = self._data_status(alternative.id)
            data = QTableWidgetItem(text)
            data.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            data.setForeground(self.context.theme.color(token))
            self.table.setItem(row, _DATA, data)
            status = QTableWidgetItem("Actif" if alternative.active else "Inactif")
            status.setFlags(
                Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsSelectable
                | Qt.ItemFlag.ItemIsUserCheckable
            )
            status.setCheckState(
                Qt.CheckState.Checked if alternative.active else Qt.CheckState.Unchecked
            )
            self.table.setItem(row, _STATUS, status)
        self._updating = False
        self.count.setText(pluralize(len(rows), "ligne"))

    def refresh(self) -> None:
        project = self.service.project
        total = len(project.alternatives)
        active = len(project.active_alternatives)
        word = self.plural_label.lower()
        self.header.title.setText(self.plural_label)
        self.header.subtitle.setText(
            f"{total} {word}, dont {active} actifs. Seuls les {word} actifs sont inclus "
            "dans les calculs."
        )
        self.search.setPlaceholderText(f"Rechercher : {self.label.lower()}")
        self.add_button.setText(f"Ajouter : {self.label.lower()}")
        self.empty_add.setText(f"Ajouter : {self.label.lower()}")
        self.empty_title.setText(f"Aucun élément pour l'instant : {word}")
        self._stack.setCurrentIndex(0 if project.alternatives else 1)
        self.filter.buttons["all"].setText(f"Tous {total}")
        self.filter.buttons["active"].setText(f"Actifs {active}")
        self.filter.buttons["inactive"].setText(f"Inactifs {total - active}")
        self._fill()
        enough = active >= 2
        self._next.setEnabled(enough)
        self._next.setToolTip("" if enough else "Ajoutez au moins 2 alternatives actives")
        if enough:
            self.footer.set_message(f"{active} {word} actifs — minimum requis : 2", "success")
        else:
            self.footer.set_message(f"Ajoutez au moins 2 {word} pour continuer.")
