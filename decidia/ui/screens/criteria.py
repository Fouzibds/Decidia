"""Écran 3 : critères, sens et poids (direct, AHP, entropie, rangs)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QLabel,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from decidia.core.errors import ComputationError
from decidia.core.weighting import AHPWeighting
from decidia.models import (
    Criterion,
    CriterionKind,
    Direction,
    PairwiseMatrix,
    WeightingMethod,
)
from decidia.ui.context import AppContext
from decidia.ui.dialogs import ConfirmDialog, NormalizeDialog, ScaleDialog
from decidia.ui.screens.base import StepScreen
from decidia.ui.text import format_fixed, format_number, parse_french, pluralize
from decidia.ui.widgets.common import (
    Badge,
    Card,
    ColumnFitter,
    Gauge,
    InfoNote,
    Segmented,
    button,
    clear_layout,
    configure_table,
    elided_label,
    label,
    pad_spin,
)
from decidia.ui.widgets.pairwise_editor import PairwiseEditor

_ID, _NAME, _UNIT, _SENSE, _KIND, _MIN, _MAX, _WEIGHT, _ACTIONS = range(9)
_SUM_TOLERANCE = 1e-6
_NAME_WIDTH = 124
_SIDE_WIDTH = 256
_SEGMENT_WIDTH = 58
_LEGEND_NAME_WIDTH = 124
_METHOD_NAMES = {
    WeightingMethod.DIRECT: "Saisie directe",
    WeightingMethod.AHP: "AHP",
    WeightingMethod.ENTROPY: "Entropie",
    WeightingMethod.ROC: "Rangs (ROC)",
}


class CriteriaScreen(StepScreen):
    """Le tableau pilote le jeu de poids actif ; aucun poids n'est stocké dans un critère."""

    def __init__(self, context: AppContext) -> None:
        super().__init__(
            context,
            "Étape 3 sur 8",
            "Critères et poids",
        )
        self._updating = False
        self._ahp_result = None
        self.add_button = button(
            context, "Ajouter un critère", icon="plus", on_click=self.add_criterion
        )
        self.header.actions.addWidget(self.add_button)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_direct(), "Pondération directe")
        self.tabs.addTab(self._build_ahp(), "AHP — comparaison par paires")
        self.tabs.addTab(self._build_objective(), "Entropie et rangs")
        self.tabs.currentChanged.connect(lambda _: self.refresh())
        self.body.addWidget(self.tabs, 1)
        self.back_button(2, "Alternatives")
        self._next = self.next_button(4, "Matrice de décision")

    # Construction

    def _build_direct(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 16, 0, 0)
        layout.setSpacing(20)
        card = Card(padding=0, spacing=0)
        self.table = QTableWidget(0, 9)
        configure_table(self.table, 48, editable=True)
        self.table.setHorizontalHeaderLabels(
            ["ID", "Critère", "Unité", "Sens", "Type", "Min", "Max", "Poids", ""]
        )
        for column, width in (
            (_ID, 56),
            (_UNIT, 96),
            (_SENSE, 136),
            (_KIND, 128),
            (_MIN, 60),
            (_MAX, 60),
            (_WEIGHT, 92),
            (_ACTIONS, 44),
        ):
            self.table.setColumnWidth(column, width)
        ColumnFitter(self.table, _NAME_WIDTH, _NAME)
        self.table.setMinimumHeight(360)
        self.table.itemChanged.connect(self._on_item_changed)
        card.body.addWidget(self.table, 1)
        layout.addWidget(card, 1)

        side = Card(padding=16, spacing=12)
        side.setFixedWidth(_SIDE_WIDTH)
        head = QHBoxLayout()
        head.addWidget(label("Somme des poids", "h2"))
        head.addStretch(1)
        self.sum_badge = Badge()
        head.addWidget(self.sum_badge)
        side.body.addLayout(head)
        self.sum_value = label("", "display")
        side.body.addWidget(self.sum_value)
        self.sum_gauge = Gauge(self.context)
        side.body.addWidget(self.sum_gauge)
        self.sum_note = label("", "small", wrap=True)
        side.body.addWidget(self.sum_note)
        actions = QHBoxLayout()
        self.normalize_button = button(
            self.context,
            "Normaliser",
            "primary",
            "wand-sparkles",
            on_click=self.normalize_weights,
        )
        self.equalize_button = button(
            self.context,
            "Égaliser",
            icon="equal",
            on_click=self._equalize,
            tooltip="Donner le même poids à tous les critères",
        )
        actions.addWidget(self.normalize_button)
        actions.addWidget(self.equalize_button)
        side.body.addLayout(actions)
        side.body.addWidget(label("Répartition", "body-strong"))
        self.repartition = QVBoxLayout()
        self.repartition.setSpacing(6)
        side.body.addLayout(self.repartition)
        side.body.addWidget(
            InfoNote(
                self.context,
                "Les poids doivent être positifs et totaliser 1. Pour les déduire de "
                "comparaisons deux à deux, utilisez l'onglet AHP.",
            )
        )
        side.body.addStretch(1)
        layout.addWidget(side)
        return page

    def _build_ahp(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 16, 0, 0)
        layout.setSpacing(20)
        reset = button(
            self.context,
            "Réinitialiser",
            "ghost",
            "rotate-ccw",
            "sm",
            on_click=self._reset_ahp,
        )
        card = Card(
            "Comparaison par paires",
            "Importance de la ligne par rapport à la colonne",
            [reset],
        )
        card.body.addWidget(
            label(
                "Échelle de Saaty : 1 Égale · 3 Modérée · 5 Forte · 7 Très forte · 9 Extrême · "
                "2, 4, 6, 8 Intermédiaires · 1/x Jugement inverse",
                "small",
                wrap=True,
            )
        )
        self.pairwise = PairwiseEditor(self.context)
        self.pairwise.setMinimumHeight(320)
        self.pairwise.edited.connect(self._update_ahp)
        card.body.addWidget(self.pairwise, 1)
        layout.addWidget(card, 1)

        side = Card(padding=16, spacing=12)
        side.setFixedWidth(296)
        head = QHBoxLayout()
        head.addWidget(label("Ratio de cohérence (RC)", "h2"))
        head.addStretch(1)
        self.cr_badge = Badge()
        head.addWidget(self.cr_badge)
        side.body.addLayout(head)
        self.cr_value = label("", "display")
        side.body.addWidget(self.cr_value)
        self.cr_gauge = Gauge(self.context)
        side.body.addWidget(self.cr_gauge)
        self.cr_details = label("", "small", wrap=True)
        side.body.addWidget(self.cr_details)
        self.cr_pairs = label("", wrap=True)
        self.cr_pairs.setProperty("state", "warning")
        side.body.addWidget(self.cr_pairs)
        side.body.addWidget(label("Poids dérivés (vecteur propre)", "body-strong", wrap=True))
        self.derived = QVBoxLayout()
        self.derived.setSpacing(6)
        side.body.addLayout(self.derived)
        self.apply_ahp_button = button(
            self.context,
            "Appliquer ces poids",
            "primary",
            "check",
            on_click=self.apply_ahp,
        )
        side.body.addWidget(self.apply_ahp_button)
        side.body.addWidget(
            label("Remplace la pondération directe. Annulable (Ctrl+Z).", "small", wrap=True)
        )
        side.body.addStretch(1)
        layout.addWidget(side)
        return page

    def _build_objective(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 16, 0, 0)
        layout.setSpacing(20)
        entropy = Card("Poids par entropie")
        entropy.body.addWidget(
            label(
                "Poids objectifs : un critère dont les valeurs distinguent davantage les "
                "alternatives pèse davantage. La matrice doit être complète.",
                wrap=True,
            )
        )
        entropy.body.addWidget(
            button(self.context, "Calculer les poids", "primary", on_click=self._apply_entropy)
        )
        entropy.body.addStretch(1)
        layout.addWidget(entropy, 1)
        roc = Card("Poids par rangs (ROC)")
        roc.body.addWidget(
            label(
                "Classez les critères du plus important (1) au moins important : les poids "
                "en sont déduits.",
                wrap=True,
            )
        )
        self.rank_rows = QVBoxLayout()
        self.rank_rows.setSpacing(6)
        roc.body.addLayout(self.rank_rows)
        roc.body.addWidget(
            button(self.context, "Déduire les poids", "primary", on_click=self._apply_roc)
        )
        roc.body.addStretch(1)
        layout.addWidget(roc, 1)
        self._rank_spins: dict[str, QSpinBox] = {}
        return page

    # Actions

    def add_criterion(self, name: str | None = None, **fields: object) -> Criterion:
        """Ajoute un critère, de poids 0."""
        count = len(self.service.project.criteria)
        return self.service.add_criterion(name or f"Critère {count + 1}", **fields)

    def _remove(self, criterion: Criterion) -> None:
        dialog = ConfirmDialog(
            self.context,
            f"Supprimer {criterion.id} · {criterion.name} ?",
            "Sa colonne dans la matrice et son poids dans tous les scénarios seront aussi "
            "supprimés. Vous pourrez annuler avec Ctrl+Z.",
            "Supprimer",
        )
        if dialog.exec():
            self.service.remove_criterion(criterion.id)

    def normalize_weights(self) -> None:
        """Propose la correction E02 et l'applique si elle est acceptée."""
        project = self.service.project
        weights = project.active_weight_set
        rows = [(item.name, weights.weights[item.id]) for item in project.criteria]
        dialog = NormalizeDialog(self.context, weights.total, rows)
        if dialog.exec():
            self.guarded(self.service.normalize_weights)

    def _equalize(self) -> None:
        criteria = self.service.project.criteria
        if criteria:
            self.service.set_weights({item.id: 1 / len(criteria) for item in criteria})

    def _current_matrix(self) -> PairwiseMatrix:
        project = self.service.project
        stored = project.active_weight_set.ahp_matrix
        ids = [item.id for item in project.criteria]
        return stored.copy() if stored is not None else PairwiseMatrix(ids)

    def _reset_ahp(self) -> None:
        ids = [item.id for item in self.service.project.criteria]
        self.pairwise.load(PairwiseMatrix(ids), ids)
        self._update_ahp()

    def apply_ahp(self) -> None:
        """Remplace les poids par ceux de la matrice AHP."""
        if self.guarded(lambda: self.service.apply_ahp_weights(self.pairwise.matrix.copy())):
            self.tabs.setCurrentIndex(0)
            self.shell.show_message("Poids AHP appliqués")

    def _apply_entropy(self) -> None:
        if self.guarded(self.service.apply_entropy_weights):
            self.tabs.setCurrentIndex(0)

    def _apply_roc(self) -> None:
        ranks = {key: spin.value() for key, spin in self._rank_spins.items()}
        if self.guarded(lambda: self.service.apply_roc_weights(ranks)):
            self.tabs.setCurrentIndex(0)

    # Édition du tableau

    def _on_item_changed(self, item: QTableWidgetItem) -> None:
        if self._updating:
            return
        criterion_id = self.table.item(item.row(), _ID).text()
        text = item.text().strip()
        if item.column() == _NAME:
            self.guarded(lambda: self.service.update_criterion(criterion_id, name=text))
        elif item.column() == _UNIT:
            self.guarded(lambda: self.service.update_criterion(criterion_id, unit=text))
        elif item.column() in (_MIN, _MAX):
            key = "lower_bound" if item.column() == _MIN else "upper_bound"
            self.guarded(
                lambda: self.service.update_criterion(criterion_id, **{key: parse_french(text)})
            )

    def _sense_cell(self, criterion: Criterion) -> QWidget:
        toggle = Segmented([("max", "↑ Max"), ("min", "↓ Min")])
        toggle.setObjectName(f"sense-{criterion.id}")
        for item in toggle.buttons.values():
            item.setChecked(False)
            item.setProperty("size", "sm")
            item.setFixedWidth(_SEGMENT_WIDTH)
        toggle._group.setExclusive(False)  # noqa: SLF001
        if criterion.direction is not None:
            toggle.buttons[criterion.direction.value].setChecked(True)
        toggle._group.setExclusive(True)  # noqa: SLF001
        toggle.selected.connect(
            lambda value: self.service.update_criterion(criterion.id, direction=Direction(value))
        )
        return self._centered(toggle)

    def _kind_cell(self, criterion: Criterion) -> QWidget:
        combo = QComboBox()
        combo.addItem("Quantitatif", CriterionKind.QUANTITATIVE)
        combo.addItem("Qualitatif", CriterionKind.QUALITATIVE)
        combo.setCurrentIndex(0 if criterion.kind is CriterionKind.QUANTITATIVE else 1)

        def changed(index: int) -> None:
            kind = combo.itemData(index)
            if kind is CriterionKind.QUALITATIVE:
                dialog = ScaleDialog(self.context, criterion.scale)
                if not dialog.exec():
                    self.refresh()
                    return
                self.service.update_criterion(criterion.id, kind=kind, scale=dialog.scale)
            else:
                self.service.update_criterion(criterion.id, kind=kind)

        combo.currentIndexChanged.connect(changed)
        return self._centered(combo)

    def _weight_cell(self, criterion: Criterion, weight: float) -> QWidget:
        spin = pad_spin(QDoubleSpinBox())
        spin.setObjectName(f"weight-{criterion.id}")
        spin.setMinimumWidth(60)
        spin.setRange(-10, 10)
        spin.setDecimals(3)
        spin.setSingleStep(0.05)
        spin.setValue(weight)
        spin.editingFinished.connect(
            lambda: self._set_weight(criterion.id, spin.value())
        )
        return self._centered(spin)

    def _set_weight(self, criterion_id: str, value: float) -> None:
        if abs(self.service.project.active_weight_set.weights[criterion_id] - value) > 1e-12:
            self.service.set_weight(criterion_id, value)

    @staticmethod
    def _centered(widget: QWidget) -> QWidget:
        holder = QWidget()
        layout = QHBoxLayout(holder)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.addWidget(widget)
        return holder

    def _remove_cell(self, criterion: Criterion) -> QWidget:
        return self._centered(
            button(
                self.context,
                "",
                "icon",
                "trash-2",
                on_click=lambda: self._remove(criterion),
                tooltip="Supprimer",
            )
        )

    # Mise à jour

    def _fill_table(self) -> None:
        project = self.service.project
        weights = project.active_weight_set.weights
        self._updating = True
        self.table.setRowCount(len(project.criteria))
        for row, item in enumerate(project.criteria):
            identifier = QTableWidgetItem(item.id)
            identifier.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.table.setItem(row, _ID, identifier)
            self.table.setItem(row, _NAME, QTableWidgetItem(item.name))
            self.table.setItem(row, _UNIT, QTableWidgetItem(item.unit))
            self.table.setCellWidget(row, _SENSE, self._sense_cell(item))
            self.table.setCellWidget(row, _KIND, self._kind_cell(item))
            for column, bound in ((_MIN, item.lower_bound), (_MAX, item.upper_bound)):
                self.table.setItem(
                    row,
                    column,
                    QTableWidgetItem("" if bound is None else format_number(bound)),
                )
            self.table.setCellWidget(row, _WEIGHT, self._weight_cell(item, weights[item.id]))
            self.table.setCellWidget(row, _ACTIONS, self._remove_cell(item))
        self._updating = False

    def _fill_sum(self) -> None:
        project = self.service.project
        weight_set = project.active_weight_set
        total = weight_set.total
        valid = abs(total - 1) <= _SUM_TOLERANCE
        self.sum_value.setText(format_fixed(total))
        self.sum_badge.update_badge("Valide" if valid else "Somme ≠ 1", "success" if valid else "error")
        self.sum_gauge.set_value(
            total,
            1.2,
            [1.0],
            "color.status.success.fg" if valid else "color.status.error.fg",
        )
        if valid:
            self.sum_note.setText(f"Cible 1,00 · {_METHOD_NAMES[weight_set.method]}")
        elif total > 1:
            self.sum_note.setText(
                f"Excédent : +{format_fixed(total - 1)} — les méthodes ne peuvent pas être lancées."
            )
        else:
            self.sum_note.setText(
                f"Manque : {format_fixed(1 - total)} — les méthodes ne peuvent pas être lancées."
            )
        self.normalize_button.setEnabled(not valid and total > 0)
        self.normalize_button.setToolTip("La somme vaut déjà 1" if valid else "")
        clear_layout(self.repartition)
        ordered = sorted(project.criteria, key=lambda item: -weight_set.weights[item.id])
        for item in ordered:
            row = QHBoxLayout()
            name = elided_label(item.name, _LEGEND_NAME_WIDTH, "small")
            gauge = Gauge(self.context, 6)
            gauge.set_value(weight_set.weights[item.id], 1.0)
            value = label(format_fixed(weight_set.weights[item.id]), "small")
            row.addWidget(name)
            row.addWidget(gauge, 1)
            row.addWidget(value)
            self.repartition.addLayout(row)

    def _load_ahp(self) -> None:
        project = self.service.project
        names = [item.id for item in project.criteria]
        self.pairwise.load(self._current_matrix(), names)
        self._update_ahp()

    def _update_ahp(self) -> None:
        project = self.service.project
        size = len(project.criteria)
        clear_layout(self.derived)
        if size < 2:
            self.apply_ahp_button.setEnabled(False)
            return
        try:
            result = AHPWeighting().compute(self.pairwise.matrix)
        except (ValueError, ComputationError, ArithmeticError) as error:
            self.cr_value.setText("—")
            self.cr_details.setText(str(error))
            self.apply_ahp_button.setEnabled(False)
            return
        self._ahp_result = result
        ratio = result.consistency_ratio or 0.0
        coherent = ratio <= 0.10
        self.cr_value.setText(format_fixed(ratio, 3))
        self.cr_badge.update_badge(
            "Cohérent" if coherent else "Incohérent", "success" if coherent else "warning"
        )
        self.cr_gauge.set_value(
            ratio,
            0.2,
            [0.1],
            "color.status.success.fg" if coherent else "color.status.warning.fg",
        )
        self.cr_details.setText(
            f"λmax : {format_fixed(result.lambda_max, 3)} · "
            f"IC : {format_fixed(result.consistency_index or 0, 3)}"
        )
        pairs = [f"{first}/{second}" for first, second in result.inconsistent_pairs]
        self.cr_pairs.setText(f"Revoyez : {', '.join(pairs)}" if pairs else "")
        for item in project.criteria:
            row = QHBoxLayout()
            name = elided_label(item.name, _LEGEND_NAME_WIDTH, "small")
            gauge = Gauge(self.context, 6)
            gauge.set_value(result.weights[item.id], 1.0)
            row.addWidget(name)
            row.addWidget(gauge, 1)
            row.addWidget(label(format_fixed(result.weights[item.id]), "small"))
            self.derived.addLayout(row)
        self.apply_ahp_button.setEnabled(True)

    def _fill_ranks(self) -> None:
        criteria = self.service.project.criteria
        clear_layout(self.rank_rows)
        self._rank_spins = {}
        for index, item in enumerate(criteria):
            row = QHBoxLayout()
            spin = pad_spin(QSpinBox())
            spin.setRange(1, max(len(criteria), 1))
            spin.setValue(index + 1)
            spin.setFixedWidth(90)
            self._rank_spins[item.id] = spin
            row.addWidget(QLabel(item.name), 1)
            row.addWidget(spin)
            self.rank_rows.addLayout(row)

    def refresh(self) -> None:
        project = self.service.project
        count = len(project.criteria)
        self.header.subtitle.setText(
            f"{pluralize(count, 'critère')}. Indiquez s'il faut maximiser ↑ ou minimiser ↓ "
            "chacun d'eux, puis répartissez les poids."
        )
        if self.tabs.currentIndex() == 0:
            self._fill_table()
            self._fill_sum()
        elif self.tabs.currentIndex() == 1:
            self._load_ahp()
        else:
            self._fill_ranks()
        report = self.service.validation
        total = project.active_weight_set.total
        missing_sense = bool(report.by_code("E08"))
        if count < 2:
            message, state, ready = "Ajoutez au moins 2 critères pour continuer.", "muted", False
        elif missing_sense:
            message = "Indiquez le sens de chaque critère pour continuer."
            state, ready = "error", False
        elif report.by_code("E01") or report.by_code("E02"):
            message = f"Somme des poids égale à {format_fixed(total)} : corrigez-la pour continuer."
            state, ready = "error", False
        else:
            message = f"{pluralize(count, 'critère')} complets · somme des poids = 1,00"
            state, ready = "success", True
        self.footer.set_message(message, state)
        self._next.setEnabled(ready)

