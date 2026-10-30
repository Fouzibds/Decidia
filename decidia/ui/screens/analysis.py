"""Écran 7 : comparaison des méthodes, sensibilité, scénarios et Monte-Carlo."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QHeaderView,
    QProgressBar,
    QSlider,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from decidia.core.analysis import (
    AGGREGATION_LABELS,
    Aggregation,
    MonteCarloResult,
    SimulationCancelled,
)
from decidia.ui.context import AppContext, Worker
from decidia.ui.dialogs import TextDialog
from decidia.ui.screens.base import StepScreen
from decidia.ui.text import format_fixed, format_number
from decidia.ui.widgets.chart_view import ChartView
from decidia.ui.widgets.common import (
    HEADER_CENTER,
    RESULT_COLUMN_WIDTH,
    Card,
    ColumnFitter,
    Field,
    FilledCellDelegate,
    Gauge,
    InfoNote,
    Segmented,
    button,
    configure_table,
    pad_spin,
    heat_colors,
    label,
)
from decidia.visualization.charts import (
    ChartPalette,
    acceptability_heatmap,
    sensitivity_curves,
)

_CORRELATION_CUTS = (0.95, 0.80, 0.65, 0.50)
_SHORT_LABEL = 5


def _short(method_label: str) -> str:
    """Abrège un nom de méthode pour les colonnes étroites (ELECTRE I → ELEC.)."""
    word = method_label.split()[0]
    return word if len(word) <= _SHORT_LABEL else f"{word[:4]}."


def _level(value: float, cuts: tuple[float, ...]) -> int:
    for index, cut in enumerate(cuts, start=1):
        if value >= cut:
            return index
    return len(cuts) + 1


class AnalysisScreen(StepScreen):
    """Les méthodes s'accordent-elles, et la recommandation résiste-t-elle ?"""

    def __init__(self, context: AppContext) -> None:
        super().__init__(
            context,
            "Étape 7 sur 8",
            "Comparaison et robustesse",
            "Les méthodes s'accordent-elles, et la recommandation résiste-t-elle à un "
            "changement de poids ?",
        )
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_comparison(), "Comparaison des méthodes")
        self.tabs.addTab(self._build_sensitivity(), "Sensibilité")
        self.tabs.addTab(self._build_monte_carlo(), "Monte-Carlo")
        self.tabs.currentChanged.connect(lambda _: self.refresh())
        self.body.addWidget(self.tabs, 1)
        self.back_button(6, "Résultats")
        self._next = self.next_button(8, "Recommandation et export", "secondary")
        self._worker: Worker | None = None

    @property
    def _palette(self) -> ChartPalette:
        return ChartPalette.from_tokens(self.context.theme.tokens())

    # Comparaison

    def _build_comparison(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 16, 0, 0)
        layout.setSpacing(16)
        top = QHBoxLayout()
        top.setSpacing(16)
        ranks = Card("Rangs par méthode", "1 = meilleur rang", padding=0, spacing=0)
        self.ranks_table = QTableWidget()
        configure_table(self.ranks_table, 40)
        self.ranks_table.verticalHeader().setVisible(True)
        self.ranks_table.horizontalHeader().setDefaultAlignment(HEADER_CENTER)
        self.ranks_table.setItemDelegate(FilledCellDelegate(self.ranks_table))
        ColumnFitter(self.ranks_table, RESULT_COLUMN_WIDTH)
        ranks.body.addWidget(self.ranks_table)
        top.addWidget(ranks, 1)
        spearman = Card("Corrélation de Spearman (ρ)")
        spearman.setFixedWidth(432)
        self.spearman_table = QTableWidget()
        configure_table(self.spearman_table, 32)
        self.spearman_table.verticalHeader().setVisible(True)
        self.spearman_table.horizontalHeader().setDefaultAlignment(HEADER_CENTER)
        self.spearman_table.setItemDelegate(FilledCellDelegate(self.spearman_table))
        spearman.body.addWidget(self.spearman_table)
        self.agreement = label("", "body-strong")
        spearman.body.addWidget(self.agreement)
        top.addWidget(spearman)
        layout.addLayout(top)

        self.aggregation = Segmented(
            [
                (Aggregation.BORDA.value, "Borda"),
                (Aggregation.MEAN_RANK.value, "Rang moyen"),
                (Aggregation.MAJORITY.value, "Vote majoritaire"),
                (Aggregation.MEAN_SCORE.value, "Scores normalisés"),
            ]
        )
        self.aggregation.selected.connect(self._choose_aggregation)
        overall = Card("Classement global", actions=[self.aggregation], padding=0, spacing=0)
        self.global_table = QTableWidget(0, 3)
        configure_table(self.global_table, 36)
        self.global_table.setHorizontalHeaderLabels(["Rang", "Alternative", "Valeur"])
        self.global_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        overall.body.addWidget(self.global_table)
        layout.addWidget(overall)
        layout.addStretch(1)
        return page

    def _choose_aggregation(self, key: str) -> None:
        self.service.aggregation = Aggregation(key)
        self._fill_global()

    def _fill_comparison(self) -> None:
        comparison = self.service.comparison
        if comparison is None:
            return
        theme = self.context.theme
        table = self.ranks_table
        rows, columns = comparison.ranks.shape
        table.setRowCount(rows)
        table.setColumnCount(columns)
        table.setHorizontalHeaderLabels(list(comparison.method_labels))
        table.setVerticalHeaderLabels(list(comparison.alternative_names))
        table.setFixedHeight(44 + 40 * rows)
        for row in range(rows):
            for column in range(columns):
                rank = int(comparison.ranks[row, column])
                item = QTableWidgetItem(str(rank))
                fill, ink = heat_colors(theme, rank)
                item.setBackground(fill)
                item.setForeground(ink)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                table.setItem(row, column, item)
        matrix = self.spearman_table
        size = columns
        matrix.setRowCount(size)
        matrix.setColumnCount(size)
        short_labels = [_short(item) for item in comparison.method_labels]
        matrix.setHorizontalHeaderLabels(short_labels)
        matrix.setVerticalHeaderLabels(short_labels)
        matrix.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        matrix.setFixedHeight(44 + 32 * size)
        for row in range(size):
            for column in range(size):
                value = float(comparison.correlations[row, column])
                item = QTableWidgetItem("—" if row == column else format_fixed(value))
                fill, ink = heat_colors(theme, _level(value, _CORRELATION_CUTS))
                item.setBackground(fill)
                item.setForeground(ink)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                matrix.setItem(row, column, item)
        self.agreement.setText(f"Accord moyen ρ̄ = {format_fixed(comparison.mean_correlation)}")
        self.aggregation.set_current(self.service.aggregation.value)
        self._fill_global()

    def _fill_global(self) -> None:
        comparison = self.service.comparison
        if comparison is None:
            return
        ranking = comparison.global_ranking(self.service.aggregation)
        order = sorted(range(ranking.ranks.size), key=lambda index: ranking.ranks[index])
        table = self.global_table
        table.setRowCount(len(order))
        table.setFixedHeight(44 + 36 * len(order))
        for row, index in enumerate(order):
            table.setItem(row, 0, QTableWidgetItem(str(int(ranking.ranks[index]))))
            table.setItem(row, 1, QTableWidgetItem(comparison.alternative_names[index]))
            table.setItem(
                row, 2, QTableWidgetItem(format_number(round(float(ranking.scores[index]), 3)))
            )
        self.tabs.setToolTip(AGGREGATION_LABELS[self.service.aggregation])

    # Sensibilité

    def _build_sensitivity(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 16, 0, 0)
        layout.setSpacing(16)
        self.criterion = QComboBox()
        self.criterion.setFixedWidth(240)
        self.criterion.currentIndexChanged.connect(lambda _: self._show_sweep())
        curves = Card("Rang selon le poids de", actions=[self.criterion])
        self.curve = ChartView(300)
        curves.body.addWidget(self.curve)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.valueChanged.connect(self._preview_weight)
        self.preview = label("", "body-strong", wrap=True)
        curves.body.addWidget(Field("Faire varier ce poids (sans modifier le projet)", self.slider))
        curves.body.addWidget(self.preview)
        curves.body.addWidget(
            InfoNote(self.context, "Les autres poids s'ajustent pour garder une somme de 1.")
        )
        layout.addWidget(curves)

        bottom = QHBoxLayout()
        bottom.setSpacing(16)
        self.thresholds_button = button(
            self.context,
            "Calculer les seuils",
            icon="crosshair",
            size="sm",
            on_click=self._compute_thresholds,
        )
        thresholds = Card(
            "Seuils de basculement", actions=[self.thresholds_button], padding=0, spacing=0
        )
        self.thresholds_table = QTableWidget(0, 5)
        configure_table(self.thresholds_table, 36)
        self.thresholds_table.setHorizontalHeaderLabels(
            ["Critère", "Poids", "Seuil", "Écart", "Bascule vers"]
        )
        for column, width in ((1, 76), (2, 76), (3, 76)):
            self.thresholds_table.setColumnWidth(column, width)
        for column in (0, 4):
            self.thresholds_table.horizontalHeader().setSectionResizeMode(
                column, QHeaderView.ResizeMode.Stretch
            )
        self.thresholds_table.setMinimumHeight(180)
        thresholds.body.addWidget(self.thresholds_table)
        bottom.addWidget(thresholds, 1)

        self.save_scenario_button = button(
            self.context,
            "Enregistrer un scénario",
            icon="plus",
            size="sm",
            on_click=self._save_scenario,
        )
        scenarios = Card(
            "Scénarios de poids", actions=[self.save_scenario_button], padding=0, spacing=0
        )
        self.scenarios_table = QTableWidget(0, 2)
        configure_table(self.scenarios_table, 36)
        self.scenarios_table.setHorizontalHeaderLabels(["Scénario", "1re alternative"])
        self.scenarios_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.scenarios_table.setMinimumHeight(180)
        scenarios.body.addWidget(self.scenarios_table)
        bottom.addWidget(scenarios, 1)
        layout.addLayout(bottom)

        sweeps = Card("Paramètres des méthodes")
        row = QHBoxLayout()
        self.sweep_choice = QComboBox()
        self.sweep_choice.addItem("Normalisation (SAW)", ("normalization", "saw"))
        self.sweep_choice.addItem("Seuil c (ELECTRE)", ("c", "electre"))
        self.sweep_choice.addItem("Seuil d (ELECTRE)", ("d", "electre"))
        row.addWidget(self.sweep_choice)
        row.addWidget(
            button(self.context, "Balayer", size="sm", on_click=self._run_sweep)
        )
        row.addStretch(1)
        sweeps.body.addLayout(row)
        self.sweep_table = QTableWidget()
        configure_table(self.sweep_table, 32)
        self.sweep_table.verticalHeader().setVisible(True)
        self.sweep_table.setMinimumHeight(150)
        ColumnFitter(self.sweep_table, RESULT_COLUMN_WIDTH)
        sweeps.body.addWidget(self.sweep_table)
        layout.addWidget(sweeps)
        return page

    def _show_sweep(self) -> None:
        criterion_id = self.criterion.currentData()
        comparison = self.service.comparison
        if criterion_id is None or comparison is None:
            return
        sweep = self.service.sensitivity(criterion_id)
        ranks = comparison.global_ranking(self.service.aggregation).ranks
        threshold = next(
            (
                item.critical_weight
                for item in self.service.thresholds
                if item.criterion_id == criterion_id
            ),
            None,
        )
        self.curve.show_figure(
            sensitivity_curves(
                sweep,
                comparison.alternative_names,
                self._palette,
                int(ranks.argmin()),
                threshold,
            )
        )
        self.slider.blockSignals(True)
        self.slider.setValue(round(sweep.base_weight * 100))
        self.slider.blockSignals(False)
        self._preview_weight(self.slider.value())

    def _preview_weight(self, value: int) -> None:
        criterion_id = self.criterion.currentData()
        comparison = self.service.comparison
        if criterion_id is None or comparison is None:
            return
        ranks = self.service.ranks_with_weight(criterion_id, value / 100)
        leader = comparison.alternative_names[ranks.index(min(ranks))]
        self.preview.setText(f"Poids {format_fixed(value / 100)} : {leader} arrive en tête.")

    def _compute_thresholds(self) -> None:
        if self.guarded(self.service.critical_thresholds):
            self._fill_thresholds()
            self._show_sweep()

    def _fill_thresholds(self) -> None:
        thresholds = self.service.thresholds
        table = self.thresholds_table
        table.setRowCount(len(thresholds))
        for row, item in enumerate(thresholds):
            sign = "+" if item.delta > 0 else ""
            values = (
                item.criterion_name,
                format_fixed(item.base_weight),
                format_fixed(item.critical_weight),
                f"{sign}{format_fixed(item.delta)}",
                item.competitor_name,
            )
            for column, value in enumerate(values):
                table.setItem(row, column, QTableWidgetItem(value))

    def _save_scenario(self) -> None:
        dialog = TextDialog(self.context, "Enregistrer un scénario", "Nom du scénario")
        if dialog.exec() and dialog.input.text().strip():
            self.service.add_scenario(dialog.input.text().strip())
            self._fill_scenarios()

    def _fill_scenarios(self) -> None:
        if not self.service.results:
            return
        outcomes = self.service.compare_scenarios()
        table = self.scenarios_table
        table.setRowCount(len(outcomes))
        for row, item in enumerate(outcomes):
            table.setItem(row, 0, QTableWidgetItem(item.name))
            table.setItem(row, 1, QTableWidgetItem(item.winner))

    def _run_sweep(self) -> None:
        parameter, key = self.sweep_choice.currentData()
        if key not in self.service.results:
            self.service.config_for(key)
        outcome = []
        values = [round(0.1 * index, 1) for index in range(11)]

        def compute() -> None:
            if parameter == "normalization":
                outcome.append(self.service.sweep_normalizations(key))
            else:
                outcome.append(self.service.sweep_parameter(key, parameter, values))

        if self.guarded(compute):
            sweep = outcome[0]
            names = self.service.comparison.alternative_names
            table = self.sweep_table
            table.setRowCount(len(sweep.labels))
            table.setColumnCount(len(names))
            table.setHorizontalHeaderLabels(list(names))
            table.setVerticalHeaderLabels(list(sweep.labels))
            for row, ranks in enumerate(sweep.ranks):
                for column, rank in enumerate(ranks):
                    table.setItem(row, column, QTableWidgetItem(str(int(rank))))

    # Monte-Carlo

    def _build_monte_carlo(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 16, 0, 0)
        layout.setSpacing(16)
        settings = Card("Simulation")
        settings.setFixedWidth(340)
        self.simulations = pad_spin(QSpinBox())
        self.simulations.setRange(100, 100000)
        self.simulations.setSingleStep(100)
        self.simulations.setValue(1000)
        self.perturbation = pad_spin(QDoubleSpinBox())
        self.perturbation.setRange(0, 90)
        self.perturbation.setDecimals(0)
        self.perturbation.setValue(20)
        self.perturbation.setSuffix(" %")
        self.seed = pad_spin(QSpinBox())
        self.seed.setRange(0, 2_000_000_000)
        self.seed.setValue(42)
        settings.body.addWidget(Field("Nombre de tirages", self.simulations))
        settings.body.addWidget(Field("Perturbation des poids", self.perturbation))
        settings.body.addWidget(
            Field("Graine aléatoire", self.seed, "Graine fixe : mêmes réglages, mêmes résultats.")
        )
        self.run_simulation_button = button(
            self.context,
            "Lancer la simulation",
            icon="dices",
            on_click=self.run_simulation,
        )
        settings.body.addWidget(self.run_simulation_button)
        self.simulation_progress = QProgressBar()
        self.simulation_progress.setTextVisible(False)
        self.simulation_progress.hide()
        settings.body.addWidget(self.simulation_progress)
        self.cancel_button = button(
            self.context,
            "Annuler la simulation",
            icon="x",
            on_click=self._cancel_simulation,
        )
        self.cancel_button.hide()
        settings.body.addWidget(self.cancel_button)
        self.stability_title = label("", "body-strong", wrap=True)
        self.stability_value = label("", "display")
        self.stability_gauge = Gauge(self.context)
        settings.body.addWidget(self.stability_title)
        settings.body.addWidget(self.stability_value)
        settings.body.addWidget(self.stability_gauge)
        settings.body.addStretch(1)
        layout.addWidget(settings)
        matrix = Card("Matrice d'acceptabilité des rangs")
        self.acceptability = ChartView(320)
        matrix.body.addWidget(self.acceptability)
        self.reading = label("", "small", wrap=True)
        matrix.body.addWidget(self.reading)
        matrix.body.addStretch(1)
        layout.addWidget(matrix, 1)
        return page

    def run_simulation(self) -> None:
        """Lance la simulation hors du fil de l'interface."""
        simulations = self.simulations.value()
        perturbation = self.perturbation.value() / 100
        seed = self.seed.value()

        def task(worker: Worker) -> MonteCarloResult:
            return self.service.run_monte_carlo(
                simulations,
                perturbation,
                seed,
                progress=worker.progressed.emit,
                cancelled=lambda: worker.is_cancelled,
            )

        self._set_simulating(True)
        self._worker = self.context.run_in_background(
            task, self._on_simulated, self._on_simulation_failed, self._on_progress
        )

    def _cancel_simulation(self) -> None:
        if self._worker is not None:
            self._worker.cancel()

    def _on_progress(self, done: int, total: int) -> None:
        self.simulation_progress.setRange(0, total)
        self.simulation_progress.setValue(done)
        self.shell.set_activity(f"Simulation Monte-Carlo : {done} / {total} tirages")

    def _set_simulating(self, running: bool) -> None:
        self.run_simulation_button.setEnabled(not running)
        self.simulation_progress.setVisible(running)
        self.cancel_button.setVisible(running)
        if not running:
            self.shell.set_activity("")

    def _on_simulated(self, _result: MonteCarloResult) -> None:
        self._set_simulating(False)
        self._fill_monte_carlo()

    def _on_simulation_failed(self, error: Exception) -> None:
        self._set_simulating(False)
        if isinstance(error, SimulationCancelled):
            self.shell.show_message("Simulation annulée", kind="info")
        else:
            self.shell.show_error(error)

    def _fill_monte_carlo(self) -> None:
        result = self.service.monte_carlo
        comparison = self.service.comparison
        if result is None or comparison is None:
            return
        name = comparison.alternative_names[result.reference_index]
        percent = f"{format_number(round(result.stability * 100, 1))} %"
        self.stability_title.setText(f"Stabilité de {name} au 1er rang")
        self.stability_value.setText(percent)
        self.stability_gauge.set_value(
            result.stability, 1.0, [0.6, 0.8], "color.accent.decision"
        )
        self.acceptability.show_figure(
            acceptability_heatmap(result, comparison.alternative_names, self._palette)
        )
        self.reading.setText(f"Lecture : {name} est 1re dans {percent} des tirages.")

    # Mise à jour

    def refresh(self) -> None:
        comparison = self.service.comparison
        if comparison is None:
            return
        index = self.tabs.currentIndex()
        if index == 0:
            self._fill_comparison()
        elif index == 1:
            current = self.criterion.currentData()
            self.criterion.blockSignals(True)
            self.criterion.clear()
            for item in self.service.project.criteria:
                self.criterion.addItem(item.name, item.id)
            position = self.criterion.findData(current)
            self.criterion.setCurrentIndex(max(position, 0))
            self.criterion.blockSignals(False)
            self._show_sweep()
            self._fill_thresholds()
            self._fill_scenarios()
        else:
            self._fill_monte_carlo()
        leader = comparison.alternative_names[
            int(comparison.global_ranking(self.service.aggregation).ranks.argmin())
        ]
        stability = self.service.monte_carlo
        text = f"{leader} en tête du classement global"
        if stability is not None:
            text += f" · stabilité {round(stability.stability * 100)} %"
        self.footer.set_message(text, "success")
