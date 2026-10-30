"""Écran 4 : saisie de la matrice et contrôle des données."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
)

from decidia.core.validation import FIX_NORMALIZE_WEIGHTS, ValidationIssue
from decidia.models import CriterionKind
from decidia.services import ExportService
from decidia.ui.context import AppContext
from decidia.ui.screens.base import Screen
from decidia.ui.text import pluralize
from decidia.ui.widgets.common import (
    Badge,
    Banner,
    Card,
    StepFooter,
    StepHeader,
    button,
    clear_layout,
    label,
)
from decidia.ui.widgets.matrix_grid import MatrixGrid

_IMPORT_FILTER = "Tableaux (*.csv *.xlsx)"
_EXPORT_FILTER = "Excel (*.xlsx);;CSV (*.csv)"
_MATRIX_CODES = {"E03", "E04", "E05"}


class MatrixScreen(Screen):
    """Pas de défilement de page : la grille et le panneau défilent chacun de leur côté."""

    def __init__(self, context: AppContext) -> None:
        super().__init__(context)
        self.header = StepHeader("Étape 4 sur 8", "Matrice de décision")
        self.paste_button = button(context, "Coller", "ghost", "clipboard-paste")
        self.import_button = button(
            context, "Importer…", icon="file-spreadsheet", on_click=self._import
        )
        self.export_button = button(context, "Exporter…", icon="file-down", on_click=self._export)
        self.header.actions.addWidget(self.paste_button)
        self.header.actions.addWidget(self.import_button)
        self.header.actions.addWidget(self.export_button)

        self.grid = MatrixGrid(context)
        self.grid.cell_edited.connect(self.service.set_cell)
        self.grid.cells_pasted.connect(self.service.set_cells)
        self.paste_button.clicked.connect(self.grid.paste)
        self.grid.currentCellChanged.connect(lambda *_: self._show_context())
        self.context_label = label("", "small")

        grid_card = Card(padding=0, spacing=0)
        bar = QHBoxLayout()
        bar.setContentsMargins(12, 0, 12, 0)
        holder = label("", "small")
        holder.setFixedHeight(40)
        bar.addWidget(self.context_label, 1)
        bar.addWidget(holder)
        grid_card.body.addLayout(bar)
        grid_card.body.addWidget(self.grid, 1)
        legend = label(
            "↑ à maximiser · ↓ à minimiser · w = poids · statistiques sur les valeurs valides",
            "small",
        )
        legend.setContentsMargins(12, 8, 12, 8)
        grid_card.body.addWidget(legend)

        self.refresh_button = button(
            context, "", "icon", "refresh-cw", on_click=self.refresh, tooltip="Revérifier (F5)"
        )
        panel = Card("Contrôle des données", actions=[self.refresh_button], spacing=10)
        panel.setFixedWidth(320)
        badges = QHBoxLayout()
        self.errors_badge = Badge()
        self.warnings_badge = Badge()
        self.checked_at = label("", "small")
        badges.addWidget(self.errors_badge)
        badges.addWidget(self.warnings_badge)
        badges.addStretch(1)
        badges.addWidget(self.checked_at)
        panel.body.addLayout(badges)
        self.status_area = QVBoxLayout()
        panel.body.addLayout(self.status_area)
        self.issues = QListWidget()
        self.issues.setWordWrap(True)
        self.issues.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.issues.itemClicked.connect(self._go_to_issue)
        self.issues.itemActivated.connect(self._go_to_issue)
        panel.body.addWidget(self.issues, 1)
        self.fix_button = button(
            context, "Normaliser les poids", "secondary", "wand-sparkles", "sm", self._fix
        )
        panel.body.addWidget(self.fix_button)

        content = QHBoxLayout()
        content.setSpacing(20)
        content.addWidget(grid_card, 1)
        content.addWidget(panel)

        self.footer = StepFooter(context)
        back = button(
            context, "Critères et poids", icon="arrow-left", on_click=lambda: self.shell.navigate(3)
        )
        self._next = button(
            context,
            "Continuer : Méthodes",
            "primary",
            "arrow-right",
            on_click=lambda: self.shell.navigate(5),
        )
        self.footer.buttons.addWidget(back)
        self.footer.buttons.addWidget(self._next)

        main = QVBoxLayout()
        main.setContentsMargins(32, 20, 32, 16)
        main.setSpacing(16)
        main.addWidget(self.header)
        main.addLayout(content, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(main, 1)
        layout.addWidget(self.footer)

    def _import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Importer la matrice", "", _IMPORT_FILTER)
        if not path:
            return
        results = []
        if self.guarded(lambda: results.append(self.service.import_matrix(path))):
            report = results[0]
            self.shell.show_message(
                "Import terminé",
                f"{report.rows} lignes, {report.columns} colonnes importées.",
            )

    def _export(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Exporter la matrice", "", _EXPORT_FILTER)
        if path:
            self.guarded(lambda: ExportService().export_matrix(self.service.project, path))

    def _go_to_issue(self, item: QListWidgetItem) -> None:
        issue: ValidationIssue = item.data(Qt.ItemDataRole.UserRole)
        if issue.alternative_id and issue.criterion_id:
            self.grid.focus_cell(issue.alternative_id, issue.criterion_id)
        elif issue.code in {"E01", "E02", "E08", "E11", "E12", "E13"}:
            self.shell.navigate(3)
        elif issue.code == "E06" and issue.alternative_id:
            self.shell.navigate(2)

    def _fix(self) -> None:
        self.guarded(self.service.normalize_weights)

    def _show_context(self) -> None:
        row, column = self.grid.currentRow(), self.grid.currentColumn()
        project = self.service.project
        active = project.active_alternatives
        if not (0 <= row < len(active) and 0 <= column < len(project.criteria)):
            self.context_label.setText("")
            return
        criterion = project.criteria[column]
        sense = {"max": "à maximiser", "min": "à minimiser"}.get(
            criterion.direction.value if criterion.direction else "", "sens à définir"
        )
        scale = ""
        if criterion.kind is CriterionKind.QUALITATIVE and criterion.scale:
            scale = " · " + " / ".join(level.label for level in criterion.scale.levels)
        self.context_label.setText(
            f"{active[row].id} × {criterion.id} · {criterion.name} · {sense}{scale}"
        )

    def refresh(self) -> None:
        project = self.service.project
        report = self.service.validation
        active = project.active_alternatives
        criteria = project.criteria
        total = len(active) * len(criteria)
        wrong = sum(1 for issue in report.issues if issue.code in _MATRIX_CODES)
        word = self.plural_label.lower()
        self.header.subtitle.setText(
            f"{len(active)} {word} actifs × {pluralize(len(criteria), 'critère')} — "
            f"{total - wrong} valeurs valides sur {total}."
        )
        self.grid.load(project, report.issues)
        blocking = report.blocking_for()
        warnings = report.warnings
        self.errors_badge.update_badge(
            pluralize(len(blocking), "erreur"), "error" if blocking else "success"
        )
        self.warnings_badge.update_badge(pluralize(len(warnings), "avertissement"), "warning")
        self.warnings_badge.setVisible(bool(warnings))
        self.checked_at.setText(f"vérifié à {datetime.now().strftime('%H:%M')}")
        clear_layout(self.status_area)
        if not blocking:
            self.status_area.addWidget(
                Banner(
                    self.context,
                    "success",
                    "Données valides",
                    "Aucune erreur bloquante : les méthodes peuvent être lancées.",
                )
            )
        self.issues.clear()
        for issue in (*blocking, *warnings):
            item = QListWidgetItem(f"{issue.code} · {issue.message}")
            item.setData(Qt.ItemDataRole.UserRole, issue)
            item.setForeground(
                self.context.theme.color(
                    "color.status.error.fg" if issue.is_blocking else "color.status.warning.fg"
                )
            )
            self.issues.addItem(item)
        self.fix_button.setVisible(
            any(issue.fix == FIX_NORMALIZE_WEIGHTS for issue in report.issues)
        )
        ready = not blocking
        self._next.setEnabled(ready)
        self._next.setToolTip("" if ready else "Corrigez les erreurs pour continuer")
        if ready:
            state = "warning" if warnings else "success"
            text = "Matrice complète"
            if warnings:
                text += f" · {pluralize(len(warnings), 'avertissement')} non bloquant(s)"
            self.footer.set_message(text, state)
        else:
            self.footer.set_message(
                f"Corrigez {pluralize(len(blocking), 'erreur')} pour débloquer l'étape Méthodes.",
                "error",
            )

