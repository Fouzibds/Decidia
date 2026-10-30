"""Écran 1 : définition du problème."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QFocusEvent
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QPlainTextEdit

from decidia.ui.context import AppContext
from decidia.ui.screens.base import StepScreen
from decidia.ui.text import plural
from decidia.ui.widgets.common import Card, Field, InfoNote, label

_DESCRIPTION_LIMIT = 1000


class DescriptionEdit(QPlainTextEdit):
    """Zone de texte qui signale la fin de l'édition, comme ``QLineEdit``."""

    editing_finished = Signal()

    def focusOutEvent(self, event: QFocusEvent) -> None:  # noqa: N802 - nom imposé par Qt
        super().focusOutEvent(event)
        self.editing_finished.emit()


class ProjectScreen(StepScreen):
    """Nom, description, décideur et vocabulaire du projet."""

    def __init__(self, context: AppContext) -> None:
        super().__init__(
            context,
            "Étape 1 sur 8",
            "Définition du problème",
            "Décrivez la décision à prendre. Ces informations figurent en tête du rapport final.",
        )
        grid = QHBoxLayout()
        grid.setSpacing(24)

        info = Card("Informations générales", actions=[label("* Champ obligatoire", "small")])
        self.name = QLineEdit()
        self.name.setPlaceholderText("Choix du fournisseur stratégique")
        self.description = DescriptionEdit()
        self.description.setMinimumHeight(104)
        self.counter = label("", "small")
        self.decision_maker = QLineEdit()
        self.created = QLineEdit()
        self.created.setEnabled(False)
        info.body.addWidget(Field("Nom du problème *", self.name))
        info.body.addWidget(
            Field(
                "Description",
                self.description,
                "Contexte, enjeux et contraintes. Repris dans le rapport.",
            )
        )
        info.body.addWidget(self.counter)
        row = QHBoxLayout()
        row.setSpacing(16)
        row.addWidget(Field("Date de création", self.created))
        row.addWidget(Field("Décideur", self.decision_maker))
        info.body.addLayout(row)
        info.body.addStretch(1)
        grid.addWidget(info, 145)

        vocabulary = Card("Vocabulaire du projet")
        self.alternative_label = QLineEdit()
        self.preview = label("", "small", wrap=True)
        vocabulary.body.addWidget(
            label(
                "Remplace le mot « alternative » dans toute l'interface et dans le rapport.",
                wrap=True,
            )
        )
        vocabulary.body.addWidget(Field("Libellé des alternatives", self.alternative_label))
        vocabulary.body.addWidget(self.preview)
        vocabulary.body.addWidget(
            InfoNote(context, "Exemples : Fournisseur, Ordinateur, Projet, Site.")
        )
        vocabulary.body.addStretch(1)
        grid.addWidget(vocabulary, 100)
        self.body.addLayout(grid, 1)

        self.name.editingFinished.connect(self._save)
        self.decision_maker.editingFinished.connect(self._save)
        self.alternative_label.editingFinished.connect(self._save)
        self.description.editing_finished.connect(self._save)
        self.description.textChanged.connect(self._count)
        self.name.textChanged.connect(self._update_next)
        self._next = self.next_button(2, "Alternatives")

    def _count(self) -> None:
        text = self.description.toPlainText()
        if len(text) > _DESCRIPTION_LIMIT:
            self.description.setPlainText(text[:_DESCRIPTION_LIMIT])
        self.counter.setText(f"{len(self.description.toPlainText())} / {_DESCRIPTION_LIMIT}")

    def _save(self) -> None:
        project = self.service.project
        wanted = {
            "name": self.name.text().strip(),
            "description": self.description.toPlainText(),
            "decision_maker": self.decision_maker.text().strip(),
            "alternative_label": self.alternative_label.text().strip() or "Alternative",
        }
        changes = {key: value for key, value in wanted.items() if getattr(project, key) != value}
        if changes:
            self.service.update_metadata(**changes)

    def _update_next(self) -> None:
        complete = bool(self.name.text().strip())
        self._next.setEnabled(complete)
        if complete:
            self.footer.set_message("Informations complètes", "success")
        else:
            self.footer.set_message("Donnez un nom au problème pour continuer.")

    def refresh(self) -> None:
        project = self.service.project
        if not self.name.hasFocus():
            self.name.setText(project.name)
        if self.description.toPlainText() != project.description:
            self.description.setPlainText(project.description)
        self.decision_maker.setText(project.decision_maker)
        self.alternative_label.setText(project.alternative_label)
        self.created.setText(project.created_at.strftime("%d/%m/%Y"))
        self._count()
        word = plural(project.alternative_label)
        self.preview.setText(
            f"Aperçu : la barre latérale affichera « {word} » et le rapport "
            f"« {len(project.alternatives)} {word.lower()} comparés sur "
            f"{len(project.criteria)} critères »."
        )
        self._next.setText(f"Continuer : {word}")
        self._update_next()
