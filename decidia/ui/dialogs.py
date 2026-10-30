"""Boîtes de dialogue communes."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from decidia.models import QualitativeScale
from decidia.ui.context import AppContext
from decidia.ui.text import format_fixed, format_number, parse_french
from decidia.ui.widgets.common import (
    Field,
    InfoNote,
    button,
    configure_table,
    icon_label,
    label,
)


class ConfirmDialog(QDialog):
    """Demande une confirmation avant une action irréversible ou importante."""

    def __init__(
        self,
        context: AppContext,
        title: str,
        detail: str,
        confirm: str,
        icon: str = "trash-2",
        danger: bool = True,
        note: str = "",
    ) -> None:
        super().__init__()
        self.setWindowTitle(title)
        self.setFixedWidth(460)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(12)
        heading = QHBoxLayout()
        heading.setSpacing(12)
        token = "color.status.error.fg" if danger else "color.text.secondary"
        heading.addWidget(icon_label(context.theme, icon, token, 24))
        heading.addWidget(label(title, "h2", wrap=True), 1)
        layout.addLayout(heading)
        layout.addWidget(label(detail, wrap=True))
        if note:
            layout.addWidget(InfoNote(context, note))
        actions = QHBoxLayout()
        actions.addStretch(1)
        self.cancel_button = button(context, "Annuler", on_click=self.reject)
        self.cancel_button.setDefault(True)
        self.confirm_button: QPushButton = button(
            context,
            confirm,
            "danger" if danger else "primary",
            icon,
            on_click=self.accept,
        )
        actions.addWidget(self.cancel_button)
        actions.addWidget(self.confirm_button)
        layout.addLayout(actions)


class NormalizeDialog(QDialog):
    """Montre l'effet de la normalisation avant de l'accepter (E02)."""

    def __init__(
        self,
        context: AppContext,
        total: float,
        rows: Sequence[tuple[str, float]],
    ) -> None:
        super().__init__()
        self.setWindowTitle("Normaliser les poids")
        self.setFixedWidth(500)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(12)
        layout.addWidget(label("CORRECTION PROPOSÉE", "overline"))
        layout.addWidget(
            label(f"La somme des poids vaut {format_fixed(total)}. Normaliser ?", "h2", wrap=True)
        )
        layout.addWidget(
            label(
                f"Chaque poids sera divisé par {format_fixed(total)} pour que la somme soit "
                "égale à 1. Les proportions entre critères sont conservées.",
                wrap=True,
            )
        )
        table = QTableWidget(len(rows), 3)
        configure_table(table, 32)
        table.setHorizontalHeaderLabels(["Critère", "Actuel", "Normalisé"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for index, (name, value) in enumerate(rows):
            table.setItem(index, 0, QTableWidgetItem(name))
            table.setItem(index, 1, QTableWidgetItem(format_fixed(value, 3)))
            table.setItem(index, 2, QTableWidgetItem(format_fixed(value / total, 3)))
        table.setFixedHeight(46 + 32 * len(rows))
        layout.addWidget(table)
        layout.addWidget(label("Valeurs arrondies à 3 décimales", "small"))
        actions = QHBoxLayout()
        actions.addStretch(1)
        actions.addWidget(button(context, "Corriger manuellement", on_click=self.reject))
        self.confirm_button = button(context, "Normaliser", "primary", on_click=self.accept)
        self.confirm_button.setDefault(True)
        actions.addWidget(self.confirm_button)
        layout.addLayout(actions)


class ScaleDialog(QDialog):
    """Définit une échelle qualitative : libellé et valeur de chaque échelon."""

    def __init__(self, context: AppContext, scale: QualitativeScale | None) -> None:
        super().__init__()
        self.setWindowTitle("Échelle qualitative")
        self.setFixedWidth(420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(12)
        layout.addWidget(label("Échelle qualitative", "h2"))
        layout.addWidget(
            label(
                "La matrice affiche le libellé et les calculs utilisent le nombre.",
                "small",
                wrap=True,
            )
        )
        levels = list(scale.levels) if scale else []
        self.table = QTableWidget(max(len(levels), 3), 2)
        configure_table(self.table, 36, editable=True)
        self.table.setHorizontalHeaderLabels(["Libellé", "Valeur"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectItems)
        for row, level in enumerate(levels):
            self.table.setItem(row, 0, QTableWidgetItem(level.label))
            self.table.setItem(row, 1, QTableWidgetItem(format_number(level.value)))
        layout.addWidget(self.table)
        self.error = label("", wrap=True)
        self.error.setProperty("state", "error")
        layout.addWidget(self.error)
        actions = QHBoxLayout()
        actions.addWidget(
            button(
                context,
                "Ajouter un échelon",
                "ghost",
                "plus",
                on_click=lambda: self.table.setRowCount(self.table.rowCount() + 1),
            )
        )
        actions.addStretch(1)
        actions.addWidget(button(context, "Annuler", on_click=self.reject))
        actions.addWidget(button(context, "Enregistrer", "primary", on_click=self._validate))
        layout.addLayout(actions)
        self.scale: QualitativeScale | None = None

    def _validate(self) -> None:
        pairs: list[tuple[str, float]] = []
        for row in range(self.table.rowCount()):
            name = self.table.item(row, 0)
            value = self.table.item(row, 1)
            text = name.text().strip() if name else ""
            number = parse_french(value.text()) if value else None
            if not text and number is None:
                continue
            if not text or number is None:
                self.error.setText(f"Ligne {row + 1} : un libellé et une valeur sont requis.")
                return
            pairs.append((text, number))
        if len(pairs) < 2:
            self.error.setText("Une échelle comporte au moins 2 échelons.")
            return
        try:
            self.scale = QualitativeScale.from_pairs(pairs)
        except ValueError as error:
            self.error.setText(str(error))
            return
        self.accept()


class TextDialog(QDialog):
    """Demande un nom."""

    def __init__(self, context: AppContext, title: str, field: str, value: str = "") -> None:
        super().__init__()
        self.setWindowTitle(title)
        self.setFixedWidth(400)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(12)
        layout.addWidget(label(title, "h2"))
        self.input = QLineEdit(value)
        layout.addWidget(Field(field, self.input))
        actions = QHBoxLayout()
        actions.addStretch(1)
        actions.addWidget(button(context, "Annuler", on_click=self.reject))
        actions.addWidget(button(context, "Valider", "primary", on_click=self.accept))
        layout.addLayout(actions)
        self.input.setFocus(Qt.FocusReason.OtherFocusReason)
