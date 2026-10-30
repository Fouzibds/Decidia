"""Écran 6 : résultats et classement, un onglet par méthode."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QStackedLayout,
    QTabBar,
    QTableWidget,
    QWidget,
)

from decidia.core.normalization import oriented_matrix
from decidia.core.problem import DecisionProblem
from decidia.models import NormalizationTechnique
from decidia.models.results import MethodResult
from decidia.ui.context import AppContext
from decidia.ui.screens.base import StepScreen
from decidia.ui.text import score
from decidia.ui.widgets.chart_view import ChartView
from decidia.ui.widgets.common import (
    Card,
    button,
    clear_layout,
    label,
    result_table,
    table_to_tsv,
)
from decidia.visualization.charts import ChartPalette, radar, score_bars


class ResultsScreen(StepScreen):
    """Classement, graphiques et étapes intermédiaires de chaque méthode."""

    def __init__(self, context: AppContext) -> None:
        super().__init__(context, "Étape 6 sur 8", "Résultats")
        self.copy_button = button(
            context, "Copier vers Excel", "ghost", "copy", on_click=self.copy_table
        )
        self.header.actions.addWidget(self.copy_button)
        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.tabs.currentChanged.connect(lambda _: self._show_method())
        self.body.addWidget(self.tabs)

        grid = QHBoxLayout()
        grid.setSpacing(16)
        self.ranking_card = Card("Classement", spacing=4)
        self.ranking_card.setFixedWidth(300)
        grid.addWidget(self.ranking_card)
        self.scores_card = Card("Scores")
        self.bars = ChartView(260)
        self.scores_card.body.addWidget(self.bars)
        grid.addWidget(self.scores_card, 1)
        self.profile_card = Card("Profil de performance")
        self.radar = ChartView(400)
        self.profile_card.setFixedWidth(400)
        self.profile_card.body.addWidget(self.radar)
        grid.addWidget(self.profile_card)
        self.body.addLayout(grid)

        self.table_choice = QComboBox()
        self.table_choice.setFixedWidth(280)
        self.table_choice.currentIndexChanged.connect(lambda _: self._show_table())
        self.details = Card("Détails du calcul", actions=[self.table_choice])
        self.table_holder = QStackedLayout()
        holder = QWidget()
        holder.setLayout(self.table_holder)
        self.details.body.addWidget(holder)
        self.body.addWidget(self.details)
        self.body.addStretch(1)
        self._current_table: QTableWidget | None = None

        self.back_button(5, "Méthodes")
        self._next = self.next_button(7, "Comparaison et robustesse", "secondary")

    @property
    def _palette(self) -> ChartPalette:
        return ChartPalette.from_tokens(self.context.theme.tokens())

    def _result(self) -> MethodResult | None:
        keys = list(self.service.results)
        index = self.tabs.currentIndex()
        return self.service.results[keys[index]] if 0 <= index < len(keys) else None

    def _show_method(self) -> None:
        result = self._result()
        if result is None:
            return
        clear_layout(self.ranking_card.body)
        order = sorted(range(len(result.ranks)), key=lambda index: result.ranks[index])
        for index in order:
            row = QHBoxLayout()
            rank = label(str(result.ranks[index]), "body-strong")
            rank.setFixedWidth(24)
            name = QLabel(result.alternative_names[index])
            name.setTextFormat(Qt.TextFormat.PlainText)
            value = label(score(result.scores[index]), "small")
            row.addWidget(rank)
            row.addWidget(name, 1)
            row.addWidget(value)
            self.ranking_card.body.addLayout(row)
        self.ranking_card.body.addStretch(1)
        leader = self.service.comparison.alternative_ids[
            int(self.service.comparison.global_ranking(self.service.aggregation).ranks.argmin())
        ]
        self.bars.show_figure(score_bars(result, self._palette, leader))
        self._show_radar(result, leader)
        self.table_choice.blockSignals(True)
        self.table_choice.clear()
        for table in result.tables:
            self.table_choice.addItem(table.title)
        self.table_choice.blockSignals(False)
        self._show_table()

    def _show_radar(self, result: MethodResult, leader: str) -> None:
        problem = DecisionProblem.from_project(self.service.project)
        matrix = oriented_matrix(
            problem.values, problem.maximize, NormalizationTechnique.MIN_MAX
        )
        self.radar.show_figure(
            radar(problem, matrix, self._palette, result.alternative_ids.index(leader))
        )

    def _show_table(self) -> None:
        result = self._result()
        index = self.table_choice.currentIndex()
        if result is None or index < 0:
            return
        while self.table_holder.count():
            widget = self.table_holder.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        self._current_table = result_table(result.tables[index])
        self.table_holder.addWidget(self._current_table)

    def copy_table(self) -> None:
        """Copie le tableau affiché dans le presse-papiers."""
        if self._current_table is not None:
            QGuiApplication.clipboard().setText(table_to_tsv(self._current_table))
            self.shell.show_message("Tableau copié")

    def refresh(self) -> None:
        results = self.service.results
        self.tabs.blockSignals(True)
        while self.tabs.count():
            self.tabs.removeTab(0)
        for result in results.values():
            self.tabs.addTab(result.label)
        self.tabs.blockSignals(False)
        comparison = self.service.comparison
        if comparison is None:
            self.header.subtitle.setText("Aucun résultat : lancez d'abord une méthode.")
            return
        first = results[next(iter(results))]
        stamp = first.executed_at.strftime("%d/%m/%Y à %H:%M")
        leader = comparison.alternative_names[
            int(comparison.global_ranking(self.service.aggregation).ranks.argmin())
        ]
        self.header.subtitle.setText(
            f"{len(results)} méthode(s) calculée(s) le {stamp}. {leader} arrive en tête du "
            "classement global."
        )
        self.footer.set_message(f"Résultats à jour · calculés le {stamp}", "success")
        self._show_method()

