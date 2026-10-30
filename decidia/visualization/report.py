"""Rapport PDF : rend des octets, que l'export écrit ensuite sur le disque."""

from __future__ import annotations

import io
from collections.abc import Collection
from datetime import datetime
from enum import Enum, auto
from pathlib import Path
from typing import Final
from xml.sax.saxutils import escape

import matplotlib
import numpy as np
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from decidia.core.analysis import AGGREGATION_LABELS, Aggregation
from decidia.models.results import MethodResult, ResultTable, TableCell
from decidia.services import AnalysisBundle
from decidia.visualization.charts import (
    ChartPalette,
    acceptability_heatmap,
    correlation_heatmap,
    figure_to_png,
    rank_heatmap,
    score_bars,
)

_FONT: Final = "DecidiaSans"
_FONT_BOLD: Final = "DecidiaSansBold"
_PAGE_WIDTH: Final = A4[0] - 4 * cm
_MAX_TABLE_COLUMNS: Final = 9


class ReportSection(Enum):
    """Parties du rapport que l'utilisateur peut choisir."""

    SUMMARY = auto()
    DATA = auto()
    DETAILS = auto()
    ROBUSTNESS = auto()
    UNCERTAINTY = auto()


def _register_fonts() -> None:
    """Utilise DejaVu, fournie par Matplotlib, pour les lettres grecques et les exposants."""
    if _FONT in pdfmetrics.getRegisteredFontNames():
        return
    folder = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    pdfmetrics.registerFont(TTFont(_FONT, str(folder / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont(_FONT_BOLD, str(folder / "DejaVuSans-Bold.ttf")))


def _text(value: TableCell) -> str:
    if isinstance(value, float):
        return f"{value:.4g}".replace(".", ",").replace("-", "−")
    return "" if value is None else str(value)


class ReportBuilder:
    """Compose le rapport à partir de ce que contient le bundle."""

    def __init__(
        self,
        bundle: AnalysisBundle,
        palette: ChartPalette,
        sections: Collection[ReportSection] | None = None,
    ) -> None:
        _register_fonts()
        self._bundle = bundle
        self._sections = set(ReportSection) if sections is None else set(sections)
        self._palette = palette
        self._title = ParagraphStyle(
            "Title", fontName=_FONT_BOLD, fontSize=22, leading=28, textColor=palette.text
        )
        self._heading = ParagraphStyle(
            "Heading",
            fontName=_FONT_BOLD,
            fontSize=13,
            leading=18,
            spaceBefore=14,
            spaceAfter=6,
            textColor=palette.text,
        )
        self._subheading = ParagraphStyle(
            "Subheading",
            fontName=_FONT_BOLD,
            fontSize=10,
            leading=14,
            spaceBefore=8,
            spaceAfter=3,
            textColor=palette.text,
        )
        self._body = ParagraphStyle(
            "Body", fontName=_FONT, fontSize=9.5, leading=14, textColor=palette.text
        )
        self._muted = ParagraphStyle(
            "Muted", fontName=_FONT, fontSize=8.5, leading=12, textColor=palette.muted
        )

    def build(self) -> bytes:
        """Renvoie le PDF."""
        buffer = io.BytesIO()
        document = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=2 * cm,
            rightMargin=2 * cm,
            topMargin=2 * cm,
            bottomMargin=2 * cm,
            title=self._bundle.project.name or "Rapport Decidia",
            author="Decidia",
        )
        document.build(self.story(), onFirstPage=self._footer, onLaterPages=self._footer)
        return buffer.getvalue()

    def story(self) -> list:
        """Renvoie les éléments du rapport, dans l'ordre."""
        wanted = self._sections
        story = self._cover()
        if ReportSection.SUMMARY in wanted:
            story += self._recommendation()
        if ReportSection.DATA in wanted:
            story += self._problem()
        story += self._comparison()
        if ReportSection.ROBUSTNESS in wanted:
            story += self._robustness()
        if ReportSection.UNCERTAINTY in wanted:
            story += self._uncertainty()
        if ReportSection.DETAILS in wanted:
            story += self._details()
        return story

    def _footer(self, canvas, document) -> None:
        canvas.saveState()
        canvas.setFont(_FONT, 8)
        canvas.setFillColor(colors.HexColor(self._palette.muted))
        canvas.drawString(2 * cm, 1.2 * cm, self._bundle.project.name or "Decidia")
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {document.page}")
        canvas.restoreState()

    def _cover(self) -> list:
        project = self._bundle.project
        lines = [
            Paragraph(escape(project.name or "Rapport de décision"), self._title),
            Spacer(1, 4),
        ]
        details = [f"Rapport généré le {datetime.now().strftime('%d/%m/%Y à %H:%M')}"]
        if project.decision_maker:
            details.append(f"Décideur : {project.decision_maker}")
        lines.append(Paragraph(escape(" · ".join(details)), self._muted))
        if project.description:
            lines += [Spacer(1, 8), Paragraph(escape(project.description), self._body)]
        return lines

    def _problem(self) -> list:
        project = self._bundle.project
        weights = project.active_weight_set.weights
        rows: list[list[TableCell]] = [
            ["Critère", "Unité", "Sens", "Poids"],
            *(
                [
                    item.name,
                    item.unit,
                    {"max": "Maximiser", "min": "Minimiser"}.get(
                        item.direction.value if item.direction else "", "—"
                    ),
                    weights[item.id],
                ]
                for item in project.criteria
            ),
        ]
        story = [Paragraph("Problème", self._heading)]
        names = ", ".join(item.name for item in project.active_alternatives)
        story.append(
            Paragraph(escape(f"{project.alternative_label} comparés : {names}."), self._body)
        )
        story += [Spacer(1, 6), self._table(rows)]
        return story

    def _recommendation(self) -> list:
        recommendation = self._bundle.recommendation
        if recommendation is None:
            return []
        return [
            Paragraph("Recommandation", self._heading),
            Paragraph(escape(recommendation.justification), self._body),
        ]

    def _comparison(self) -> list:
        comparison = self._bundle.comparison
        if comparison is None:
            return []
        rows: list[list[TableCell]] = [
            [
                self._bundle.project.alternative_label,
                *comparison.method_labels,
                AGGREGATION_LABELS[self._bundle.aggregation],
            ]
        ]
        ranking = comparison.global_ranking(self._bundle.aggregation).ranks
        for index, name in enumerate(comparison.alternative_names):
            rows.append(
                [name, *(int(value) for value in comparison.ranks[index]), int(ranking[index])]
            )
        story = [
            Paragraph("Comparaison des méthodes", self._heading),
            self._table(rows),
            Spacer(1, 8),
            self._image(rank_heatmap(comparison, self._palette)),
        ]
        if len(comparison.methods) > 1:
            story += [
                Paragraph("Accord entre méthodes (Spearman)", self._subheading),
                self._image(correlation_heatmap(comparison, self._palette)),
            ]
        rows = [["Agrégation", "1re alternative"]]
        for item in Aggregation:
            ranks = comparison.aggregations[item].ranks
            rows.append(
                [AGGREGATION_LABELS[item], comparison.alternative_names[int(np.argmin(ranks))]]
            )
        story += [Paragraph("Classements globaux", self._subheading), self._table(rows)]
        return story

    def _robustness(self) -> list:
        bundle = self._bundle
        story: list = []
        if bundle.thresholds:
            rows: list[list[TableCell]] = [
                ["Critère", "Poids actuel", "Seuil", "Variation", "Bascule vers"]
            ]
            rows += [
                [
                    item.criterion_name,
                    item.base_weight,
                    item.critical_weight,
                    item.delta,
                    item.competitor_name,
                ]
                for item in bundle.thresholds
            ]
            story += [Paragraph("Sensibilité aux poids", self._heading), self._table(rows)]
        if bundle.monte_carlo is not None and bundle.comparison is not None:
            result = bundle.monte_carlo
            story += [
                Paragraph("Robustesse", self._heading),
                Paragraph(
                    f"{result.simulations} simulations, poids perturbés de "
                    f"± {round(result.perturbation * 100)} %, graine {result.seed}. "
                    f"Stabilité du 1er rang : {round(result.stability * 100)} %.",
                    self._body,
                ),
                Spacer(1, 6),
                self._image(
                    acceptability_heatmap(result, bundle.comparison.alternative_names, self._palette)
                ),
            ]
        return story

    def _uncertainty(self) -> list:
        report = self._bundle.uncertainty
        story: list = []
        if report is not None:
            items = list(report.criteria) + ([report.expected] if report.expected else [])
            names = {item.id: item.name for item in self._bundle.project.alternatives}
            rows: list[list[TableCell]] = [
                ["Critère", *(names[item] for item in items[0].alternative_ids), "Choix"]
            ]
            rows += [
                [item.label, *item.values, ", ".join(names[key] for key in item.chosen)]
                for item in items
            ]
            story += [Paragraph("Décision sous incertitude et risque", self._heading)]
            story.append(self._table(rows))
            if report.perfect_information is not None:
                value = _text(report.perfect_information)
                story += [
                    Spacer(1, 4),
                    Paragraph(f"Valeur espérée de l'information parfaite : {value}.", self._body),
                ]
        if self._bundle.tree is not None:
            story += [
                Paragraph("Arbre de décision", self._subheading),
                Paragraph(f"Valeur de l'arbre : {_text(self._bundle.tree.value)}.", self._body),
            ]
        return story

    def _details(self) -> list:
        results = list(self._bundle.results.values())
        if not results:
            return []
        story: list = [PageBreak(), Paragraph("Détail des méthodes", self._heading)]
        for result in results:
            story += self._method(result)
        return story

    def _method(self, result: MethodResult) -> list:
        highlight = None
        if self._bundle.recommendation is not None:
            highlight = self._bundle.recommendation.alternative_id
        story: list = [
            Paragraph(escape(result.label), self._subheading),
            self._image(score_bars(result, self._palette, highlight), width=0.72),
        ]
        for table in result.tables:
            if len(table.column_labels) + 1 <= _MAX_TABLE_COLUMNS:
                story += [Paragraph(escape(table.title), self._muted), self._result_table(table)]
                story.append(Spacer(1, 6))
        return story

    def _result_table(self, table: ResultTable) -> Table:
        rows: list[list[TableCell]] = [["", *table.column_labels]]
        rows += [
            [label, *row] for label, row in zip(table.row_labels, table.rows, strict=True)
        ]
        return self._table(rows)

    def _table(self, rows: list[list[TableCell]]) -> Table:
        cell = ParagraphStyle("Cell", fontName=_FONT, fontSize=8, leading=10)
        head = ParagraphStyle("Head", fontName=_FONT_BOLD, fontSize=8, leading=10)
        data = [
            [
                Paragraph(escape(_text(value)), head if index == 0 else cell)
                for value in row
            ]
            for index, row in enumerate(rows)
        ]
        table = Table(data, colWidths=[_PAGE_WIDTH / len(rows[0])] * len(rows[0]), repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor(self._palette.grid)),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ]
            )
        )
        return table

    @staticmethod
    def _image(figure, width: float = 1.0) -> Image:
        data = figure_to_png(figure)
        inches_wide, inches_high = figure.get_size_inches()
        drawn = _PAGE_WIDTH * width
        return Image(io.BytesIO(data), width=drawn, height=drawn * inches_high / inches_wide)


def chart_images(bundle: AnalysisBundle, palette: ChartPalette) -> dict[str, bytes]:
    """Rend les graphiques disponibles en PNG, à résolution double."""
    images: dict[str, bytes] = {}
    highlight = bundle.recommendation.alternative_id if bundle.recommendation else None
    for result in bundle.results.values():
        images[f"scores_{result.method}"] = figure_to_png(score_bars(result, palette, highlight))
    if bundle.comparison is not None:
        images["rangs"] = figure_to_png(rank_heatmap(bundle.comparison, palette))
        images["spearman"] = figure_to_png(correlation_heatmap(bundle.comparison, palette))
        if bundle.monte_carlo is not None:
            images["acceptabilite"] = figure_to_png(
                acceptability_heatmap(
                    bundle.monte_carlo, bundle.comparison.alternative_names, palette
                )
            )
    return images
