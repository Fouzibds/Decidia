"""Écran 5 : choix et paramétrage des méthodes, construit à partir du registre."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from decidia.core.mcda import MCDAMethod, ParameterSpec
from decidia.core.mcda.preference import PREFERENCE_CLASSES
from decidia.core.normalization import all_normalizers
from decidia.models import (
    MethodConfig,
    NormalizationTechnique,
    PairwiseMatrix,
    PreferenceKind,
)
from decidia.services import ValidationBlocked
from decidia.ui.context import AppContext
from decidia.ui.screens.base import StepScreen
from decidia.ui.text import format_number, parse_french, pluralize
from decidia.ui.widgets.common import (
    Badge,
    Card,
    Field,
    InfoNote,
    button,
    clear_layout,
    label,
    pad_spin,
)
from decidia.ui.widgets.pairwise_editor import PairwiseEditor


class ComparisonsDialog(QDialog):
    """Comparaisons d'alternatives par paires pour le mode complet d'AHP."""

    def __init__(self, context: AppContext, config: MethodConfig) -> None:
        super().__init__()
        self.setWindowTitle("Comparer les alternatives")
        self.resize(760, 520)
        self._context = context
        self._stored: dict[str, Any] = dict(config.params.get("alternative_matrices") or {})
        project = context.service.project
        self._ids = [item.id for item in project.active_alternatives]
        self._names = [item.name for item in project.active_alternatives]
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(12)
        layout.addWidget(label("Comparer les alternatives", "h2"))
        self.criterion = QComboBox()
        for item in project.criteria:
            self.criterion.addItem(item.name, item.id)
        layout.addWidget(Field("Critère", self.criterion))
        self.editor = PairwiseEditor(context)
        layout.addWidget(self.editor, 1)
        actions = QHBoxLayout()
        actions.addStretch(1)
        actions.addWidget(button(context, "Annuler", on_click=self.reject))
        actions.addWidget(button(context, "Enregistrer", "primary", on_click=self._finish))
        layout.addLayout(actions)
        self._shown: str | None = None
        self.criterion.currentIndexChanged.connect(lambda _: self._show())
        self._show()

    def _keep(self) -> None:
        if self._shown is not None:
            self._stored[self._shown] = self.editor.matrix.to_dict()

    def _show(self) -> None:
        self._keep()
        key = self.criterion.currentData()
        self._shown = key
        matrix = PairwiseMatrix(self._ids)
        data = self._stored.get(key)
        if data:
            for row, column, value in PairwiseMatrix.from_dict(data).judgements():
                if row in self._ids and column in self._ids:
                    matrix.set(row, column, value)
        self.editor.load(matrix, self._names)

    def _finish(self) -> None:
        self._keep()
        self.accept()

    @property
    def matrices(self) -> dict[str, Any]:
        """Comparaisons saisies, par critère."""
        return self._stored


class MethodCard(QFrame):
    """Carte d'une méthode : tout vient de sa description, rien n'est propre à une méthode."""

    def __init__(self, screen: MethodsScreen, method: MCDAMethod) -> None:
        super().__init__()
        self.setProperty("role", "card")
        self.method = method
        self._screen = screen
        self._context = screen.context
        self.setObjectName(f"method-{method.key}")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 12, 14)
        layout.setSpacing(10)
        top = QHBoxLayout()
        top.setSpacing(12)
        self.check = QCheckBox()
        self.check.setChecked(True)
        self.check.toggled.connect(lambda _: screen.selection_changed())
        top.addWidget(self.check, 0, Qt.AlignmentFlag.AlignTop)
        texts = QVBoxLayout()
        texts.setSpacing(2)
        title = QHBoxLayout()
        title.setSpacing(10)
        name = label(method.label)
        name.setStyleSheet("font-size: 14px; font-weight: 600;")
        title.addWidget(name)
        self.suggested = Badge("Suggérée pour vos données", "progress")
        title.addWidget(self.suggested)
        title.addStretch(1)
        texts.addLayout(title)
        texts.addWidget(label(method.summary, "small", wrap=True))
        top.addLayout(texts, 1)
        self.normalization: QComboBox | None = None
        if method.default_normalization is not None:
            self.normalization = QComboBox()
            for item in all_normalizers():
                self.normalization.addItem(item.label, item.technique)
            self.normalization.setFixedWidth(188)
            self.normalization.currentIndexChanged.connect(lambda _: self._save())
            top.addWidget(Field("Normalisation", self.normalization))
        layout.addLayout(top)
        self.controls: dict[str, QWidget] = {}
        if method.parameters:
            grid = QHBoxLayout()
            grid.setContentsMargins(32, 0, 0, 0)
            grid.setSpacing(24)
            for spec in method.parameters:
                control = self._control(spec)
                self.controls[spec.key] = control
                grid.addWidget(
                    Field(spec.label, control, spec.help), 1, Qt.AlignmentFlag.AlignTop
                )
            layout.addLayout(grid)
        self.comparisons_button = None
        if method.uses_alternative_comparisons:
            self.comparisons_button = button(
                self._context,
                "Comparer les alternatives…",
                "ghost",
                "grid-3x3",
                "sm",
                self._edit_comparisons,
            )
            layout.addWidget(self.comparisons_button, 0, Qt.AlignmentFlag.AlignRight)
        self.criteria_rows: dict[str, tuple[QComboBox, QLineEdit, QLineEdit, QLineEdit]] = {}
        self.criteria_grid: QGridLayout | None = None
        if method.uses_criterion_settings:
            self.criteria_grid = QGridLayout()
            self.criteria_grid.setContentsMargins(32, 0, 0, 0)
            self.criteria_grid.setHorizontalSpacing(8)
            self.criteria_grid.setVerticalSpacing(6)
            layout.addWidget(label("Fonctions de préférence par critère", "label"))
            layout.addLayout(self.criteria_grid)
        self._loading = False

    def _control(self, spec: ParameterSpec) -> QWidget:
        if spec.choices:
            combo = QComboBox()
            for value, text in spec.choices:
                combo.addItem(text, value)
            combo.currentIndexChanged.connect(lambda _: self._save())
            return combo
        spin = pad_spin(QDoubleSpinBox())
        spin.setDecimals(2)
        spin.setSingleStep(0.05)
        spin.setRange(spec.minimum or 0.0, spec.maximum or 1.0)
        spin.editingFinished.connect(self._save)
        return spin

    def load(self, config: MethodConfig) -> None:
        """Affiche une configuration."""
        self._loading = True
        if self.normalization is not None:
            technique = config.normalization or self.method.default_normalization
            self.normalization.setCurrentIndex(self.normalization.findData(technique))
        for spec in self.method.parameters:
            control = self.controls[spec.key]
            value = config.params.get(spec.key, spec.default)
            if isinstance(control, QComboBox):
                control.setCurrentIndex(control.findData(value))
            else:
                control.setValue(float(value))
        if self.criteria_grid is not None:
            self._fill_criteria(config)
        self._loading = False

    def _fill_criteria(self, config: MethodConfig) -> None:
        clear_layout(self.criteria_grid)
        self.criteria_rows = {}
        stored = config.params.get("criteria") or {}
        for column, title in enumerate(("Critère", "Fonction", "q", "p", "s")):
            self.criteria_grid.addWidget(label(title, "small"), 0, column)
        for row, criterion in enumerate(self._context.service.project.criteria, start=1):
            entry = stored.get(criterion.id, {})
            combo = QComboBox()
            for kind, cls in PREFERENCE_CLASSES.items():
                combo.addItem(cls.label, kind)
            combo.setCurrentIndex(
                combo.findData(PreferenceKind(entry.get("function", PreferenceKind.USUAL.value)))
            )
            combo.currentIndexChanged.connect(lambda _: self._save())
            fields = []
            for key in ("q", "p", "s"):
                value = entry.get(key)
                field = QLineEdit("" if value is None else format_number(float(value)))
                field.setFixedWidth(72)
                field.editingFinished.connect(self._save)
                fields.append(field)
            self.criteria_grid.addWidget(label(criterion.name, "small"), row, 0)
            self.criteria_grid.addWidget(combo, row, 1)
            for column, field in enumerate(fields, start=2):
                self.criteria_grid.addWidget(field, row, column)
            self.criteria_rows[criterion.id] = (combo, *fields)

    def _criteria_params(self) -> dict[str, dict[str, Any]]:
        result: dict[str, dict[str, Any]] = {}
        for criterion_id, (combo, *fields) in self.criteria_rows.items():
            kind = combo.currentData()
            if kind is PreferenceKind.USUAL and not any(field.text().strip() for field in fields):
                continue
            entry: dict[str, Any] = {"function": kind.value}
            for key, field in zip(("q", "p", "s"), fields, strict=True):
                number = parse_french(field.text())
                if number is not None:
                    entry[key] = number
            result[criterion_id] = entry
        return result

    def _save(self) -> None:
        if self._loading:
            return
        service = self._context.service
        current = service.config_for(self.method.key)
        params = dict(current.params)
        for spec in self.method.parameters:
            control = self.controls[spec.key]
            params[spec.key] = (
                control.currentData() if isinstance(control, QComboBox) else control.value()
            )
        if self.method.uses_criterion_settings:
            params["criteria"] = self._criteria_params()
        normalization: NormalizationTechnique | None = (
            self.normalization.currentData() if self.normalization is not None else None
        )
        updated = replace(current, normalization=normalization, params=params)
        if updated != current:
            service.set_method_config(updated)

    def _edit_comparisons(self) -> None:
        service = self._context.service
        config = service.config_for(self.method.key)
        dialog = ComparisonsDialog(self._context, config)
        if dialog.exec():
            service.set_method_config(
                replace(
                    config,
                    params={**config.params, "alternative_matrices": dialog.matrices},
                )
            )


class MethodsScreen(StepScreen):
    """Ajouter une méthode au registre suffit à la faire apparaître ici (ENF-04)."""

    def __init__(self, context: AppContext) -> None:
        super().__init__(
            context,
            "Étape 5 sur 8",
            "Méthodes",
            "Choisissez les méthodes à appliquer. Si plusieurs méthodes s'accordent, la "
            "recommandation est plus robuste.",
        )
        grid = QHBoxLayout()
        grid.setSpacing(20)
        cards = QVBoxLayout()
        cards.setSpacing(12)
        self.cards: dict[str, MethodCard] = {}
        for method in self.service.registry.methods:
            card = MethodCard(self, method)
            self.cards[method.key] = card
            cards.addWidget(card)
        cards.addStretch(1)
        grid.addLayout(cards, 1)

        side = Card("Sélection")
        side.setFixedWidth(300)
        self.selection = label("", "body-strong")
        side.body.addWidget(self.selection)
        self.summary = label("", "small", wrap=True)
        side.body.addWidget(self.summary)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.hide()
        side.body.addWidget(self.progress)
        self.suggestions = label("", "small", wrap=True)
        side.body.addWidget(self.suggestions)
        side.body.addWidget(
            InfoNote(
                context,
                "Si les méthodes s'accordent, la recommandation est robuste ; sinon, l'étape 7 "
                "montre où elles divergent.",
            )
        )
        side.body.addStretch(1)
        grid.addWidget(side, 0, Qt.AlignmentFlag.AlignTop)
        self.body.addLayout(grid, 1)

        self.back_button(4, "Matrice de décision")
        self.run_all_button = button(
            context,
            "Tout lancer",
            icon="layers",
            on_click=lambda: self.run_methods(list(self.cards)),
        )
        self.run_button = button(
            context,
            "Lancer la sélection",
            "primary",
            "play",
            on_click=lambda: self.run_methods(self.selected()),
        )
        self.footer.buttons.addWidget(self.run_all_button)
        self.footer.buttons.addWidget(self.run_button)

    def selected(self) -> list[str]:
        """Clés des méthodes cochées."""
        return [key for key, card in self.cards.items() if card.check.isChecked()]

    def selection_changed(self) -> None:
        """Met à jour le récapitulatif."""
        chosen = self.selected()
        total = len(self.cards)
        self.selection.setText(f"{pluralize(len(chosen), 'méthode')} sur {total}")
        self.run_button.setText(f"Lancer la sélection ({len(chosen)})")
        self.run_all_button.setText(f"Tout lancer ({total})")
        self.run_button.setEnabled(bool(chosen))
        labels = [self.cards[key].method.label for key in chosen]
        self.summary.setText(" · ".join(labels) if labels else "Aucune méthode cochée.")

    def run_methods(self, keys: list[str]) -> None:
        """Lance les méthodes hors du fil de l'interface."""
        self._set_busy(True, keys)
        self.context.run_in_background(
            lambda _worker: self.service.run_methods(keys),
            self._on_success,
            self._on_failure,
        )

    def _set_busy(self, busy: bool, keys: list[str] | None = None) -> None:
        self.run_button.setEnabled(not busy)
        self.run_all_button.setEnabled(not busy)
        self.progress.setVisible(busy)
        if busy:
            count = len(keys or [])
            self.footer.set_message(f"Calcul en cours · {pluralize(count, 'méthode')}", "progress")
            self.shell.set_activity(f"Calcul en cours : {pluralize(count, 'méthode')}…")
        else:
            self.shell.set_activity("")

    def _on_success(self, results: dict) -> None:
        self._set_busy(False)
        self.selection_changed()
        self.shell.show_message(
            "Calcul terminé", f"{pluralize(len(results), 'méthode')} · aucune erreur"
        )
        self.shell.navigate(6)

    def _on_failure(self, error: Exception) -> None:
        self._set_busy(False)
        self.selection_changed()
        if isinstance(error, ValidationBlocked):
            self.footer.set_message(error.issues[0].message, "error")
        self.shell.show_error(error)

    def refresh(self) -> None:
        for key, card in self.cards.items():
            card.load(self.service.config_for(key))
        suggested: set[str] = set()
        reasons: list[str] = []
        for suggestion in self.service.suggestions():
            known = [key for key in suggestion.methods if key in self.cards]
            suggested.update(known)
            if known:
                reasons.append(suggestion.reason)
        for key, card in self.cards.items():
            card.suggested.setVisible(key in suggested)
        self.suggestions.setText("\n".join(reasons))
        self.selection_changed()
        if not self.context.is_busy:
            count = len(self.selected())
            self.footer.set_message(
                f"{pluralize(count, 'méthode')} sélectionnée(s) · données valides", "success"
            )
