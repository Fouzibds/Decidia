"""Écran 8 : recommandation finale et exports."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QProgressBar,
    QVBoxLayout,
)

from decidia.models.results import ConfidenceLevel
from decidia.services import ExportService
from decidia.ui.context import AppContext
from decidia.ui.screens.base import StepScreen
from decidia.ui.text import format_number
from decidia.ui.theme.tokens import tokens_for
from decidia.ui.widgets.common import Badge, Card, button, label, set_style_property
from decidia.visualization.charts import ChartPalette
from decidia.visualization.report import ReportBuilder, ReportSection, chart_images

_SECTIONS = (
    (ReportSection.SUMMARY, "Résumé et recommandation"),
    (ReportSection.DATA, "Données, critères et poids"),
    (ReportSection.DETAILS, "Détails des calculs"),
    (ReportSection.ROBUSTNESS, "Robustesse : sensibilité et Monte-Carlo"),
    (ReportSection.UNCERTAINTY, "Incertitude et risque"),
)


class ReportScreen(StepScreen):
    """Affiche la décision, son niveau de confiance et les exports disponibles."""

    def __init__(self, context: AppContext) -> None:
        super().__init__(context, "Étape 8 sur 8", "Recommandation et export")
        self._exports = ExportService()

        hero = QFrame()
        hero.setProperty("role", "hero")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(24, 20, 20, 20)
        hero_layout.setSpacing(24)
        tile = QFrame()
        tile.setProperty("role", "tile")
        tile.setFixedSize(148, 124)
        tile_layout = QVBoxLayout(tile)
        tile_layout.setContentsMargins(8, 8, 8, 8)
        self.tile_name = label("—")
        self.tile_name.setStyleSheet("font-size: 15px; font-weight: 700;")
        self.tile_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tile_name.setWordWrap(True)
        self.tile_rank = label("", "small")
        self.tile_rank.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tile_layout.addStretch(1)
        tile_layout.addWidget(self.tile_name)
        tile_layout.addWidget(self.tile_rank)
        tile_layout.addStretch(1)
        hero_layout.addWidget(tile)
        center = QVBoxLayout()
        center.setSpacing(6)
        center.addWidget(label("RECOMMANDATION", "overline"))
        self.name = label("", "display", wrap=True)
        self.justification = label("", wrap=True)
        center.addWidget(self.name)
        center.addWidget(self.justification)
        center.addStretch(1)
        hero_layout.addLayout(center, 1)
        confidence = QVBoxLayout()
        confidence.setSpacing(8)
        confidence.addWidget(label("Niveau de confiance", "body-strong"))
        self.levels = {
            level: Badge(level.value)
            for level in (ConfidenceLevel.WEAK, ConfidenceLevel.MODERATE, ConfidenceLevel.STRONG)
        }
        row = QHBoxLayout()
        row.setSpacing(4)
        for badge in self.levels.values():
            row.addWidget(badge)
        confidence.addLayout(row)
        self.agreement = label("", "small", wrap=True)
        self.stability = label("", "small", wrap=True)
        confidence.addWidget(self.agreement)
        confidence.addWidget(self.stability)
        confidence.addStretch(1)
        holder = QFrame()
        holder.setFixedWidth(300)
        holder.setLayout(confidence)
        hero_layout.addWidget(holder)
        self.body.addWidget(hero)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.hide()
        self.body.addWidget(self.progress)

        lower = QHBoxLayout()
        lower.setSpacing(16)
        exports = Card("Exporter")
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        self.pdf_button = button(context, "PDF · Rapport complet", icon="file-down", on_click=self._pdf)
        self.excel_button = button(
            context, "Excel · Données et calculs", icon="file-spreadsheet", on_click=self._excel
        )
        self.csv_button = button(context, "CSV · Classements", icon="sheet", on_click=self._csv)
        self.png_button = button(context, "PNG · Graphiques", icon="image", on_click=self._png)
        self.json_button = button(context, "JSON · Résultats", icon="file-text", on_click=self._json)
        for index, widget in enumerate(
            (
                self.pdf_button,
                self.excel_button,
                self.csv_button,
                self.png_button,
                self.json_button,
            )
        ):
            grid.addWidget(widget, index // 2, index % 2)
        exports.body.addLayout(grid)
        exports.body.addStretch(1)
        lower.addWidget(exports, 1)
        contents = Card("Contenu du rapport PDF", spacing=6)
        contents.setFixedWidth(360)
        self.sections: dict[ReportSection, QCheckBox] = {}
        for key, text in _SECTIONS:
            check = QCheckBox(text)
            check.setChecked(key is not ReportSection.UNCERTAINTY)
            self.sections[key] = check
            contents.body.addWidget(check)
        contents.body.addStretch(1)
        lower.addWidget(contents)
        self.body.addLayout(lower)
        self.body.addStretch(1)

        self.back_button(7, "Comparaison et robustesse")
        self.footer.buttons.addWidget(
            button(context, "Mettre à jour", icon="refresh-cw", on_click=self.update_recommendation)
        )

    def update_recommendation(self) -> None:
        """Lance les analyses manquantes, puis rédige la recommandation."""
        if self.context.is_busy or not self.service.results:
            return
        self.progress.show()
        self.context.run_in_background(
            lambda _worker: self.service.recommend(),
            lambda _result: self._finished(),
            self._failed,
        )

    def _finished(self) -> None:
        self.progress.hide()
        self.refresh()

    def _failed(self, error: Exception) -> None:
        self.progress.hide()
        self.shell.show_error(error)

    def _light_palette(self) -> ChartPalette:
        return ChartPalette.from_tokens(tokens_for("light"))

    def _default_name(self, suffix: str) -> str:
        name = self.service.project.name.strip() or "decidia"
        safe = "".join(item if item.isalnum() or item in "-_" else "-" for item in name)
        return f"{safe}-{datetime.now():%Y%m%d}{suffix}"

    def export_pdf(self, path: str) -> None:
        """Écrit le rapport PDF, sur le rendu clair quel que soit le thème."""
        sections = {key for key, check in self.sections.items() if check.isChecked()}
        data = ReportBuilder(self.service.bundle(), self._light_palette(), sections).build()
        self._exports.write_bytes(path, data)

    def export_images(self, directory: str) -> list[Path]:
        """Écrit les graphiques en PNG."""
        folder = Path(directory)
        folder.mkdir(parents=True, exist_ok=True)
        images = chart_images(self.service.bundle(), self._light_palette())
        return [
            self._exports.write_bytes(folder / f"{name}.png", data)
            for name, data in images.items()
        ]

    def _pdf(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Exporter le rapport", self._default_name(".pdf"), "PDF (*.pdf)"
        )
        if path and self.guarded(lambda: self.export_pdf(path)):
            self.shell.show_message("Rapport exporté", path)

    def _excel(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Exporter le classeur", self._default_name(".xlsx"), "Excel (*.xlsx)"
        )
        if path and self.guarded(lambda: self._exports.export_excel(path, self.service.bundle())):
            self.shell.show_message("Classeur exporté", path)

    def _csv(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Dossier des CSV")
        if path and self.guarded(lambda: self._exports.export_csv(path, self.service.bundle())):
            self.shell.show_message("CSV exportés", path)

    def _png(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Dossier des images")
        if path and self.guarded(lambda: self.export_images(path)):
            self.shell.show_message("Graphiques exportés", path)

    def _json(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Exporter les résultats", self._default_name(".json"), "JSON (*.json)"
        )
        if path and self.guarded(lambda: self._exports.export_json(path, self.service.bundle())):
            self.shell.show_message("Résultats exportés", path)

    def refresh(self) -> None:
        recommendation = self.service.recommendation
        available = recommendation is not None
        for widget in (self.pdf_button, self.excel_button, self.csv_button, self.png_button):
            widget.setEnabled(available)
        self.json_button.setEnabled(available)
        if not available:
            self.name.setText("Recommandation à calculer")
            self.justification.setText(
                "Les analyses manquantes sont lancées automatiquement à l'ouverture de cet écran."
            )
            self.footer.set_message("Analyse en cours ou à lancer.")
            if self.service.results and self.isVisible():
                self.update_recommendation()
            return
        self.tile_name.setText(recommendation.alternative_name)
        self.tile_rank.setText(f"1re sur {len(self.service.comparison.alternative_ids)}")
        self.name.setText(f"{self.label} {recommendation.alternative_name}")
        self.justification.setText(recommendation.justification)
        for level, badge in self.levels.items():
            set_style_property(
                badge, "state", "progress" if level is recommendation.confidence else ""
            )
        self.agreement.setText(
            f"Accord entre méthodes : {format_number(round(recommendation.method_agreement * 100))} %"
        )
        self.stability.setText(
            f"Stabilité Monte-Carlo : {format_number(round(recommendation.stability * 100))} %"
        )
        stamp = datetime.now().strftime("%d/%m/%Y à %H:%M")
        self.footer.set_message(f"Rapport prêt · mis à jour le {stamp}", "success")
