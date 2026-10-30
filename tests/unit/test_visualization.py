"""Graphiques et rapport : rendus réels, vérifiés sur leur contenu."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from reportlab.platypus import Paragraph

from decidia.core.normalization import oriented_matrix
from decidia.core.problem import DecisionProblem
from decidia.models import DecisionProject, NormalizationTechnique
from decidia.services import ExportService, ProjectService
from decidia.ui.theme.tokens import tokens_for
from decidia.visualization.charts import (
    ChartPalette,
    acceptability_heatmap,
    correlation_heatmap,
    figure_to_png,
    radar,
    rank_heatmap,
    score_bars,
    sensitivity_curves,
)
from decidia.visualization.report import ReportBuilder

PNG_SIGNATURE = b"\x89PNG"


@pytest.fixture(params=["light", "dark"])
def palette(request: pytest.FixtureRequest) -> ChartPalette:
    return ChartPalette.from_tokens(tokens_for(request.param))


@pytest.fixture
def service(project: DecisionProject) -> ProjectService:
    result = ProjectService()
    result._adopt(project, None)
    third = result.add_alternative("F3")
    result.set_cell(third.id, "C1", 110)
    result.set_cell(third.id, "C2", 5)
    result.run_methods()
    result.recommend()
    return result


def test_palette_reads_design_tokens() -> None:
    palette = ChartPalette.from_tokens(tokens_for("light"))
    assert palette.accent == "#E89B2E"
    assert palette.neutral == "#8790AB"
    assert len(palette.series) == 8
    assert len(palette.heat) == len(palette.heat_text) == 5


def test_score_bars_highlight_only_the_leader(service: ProjectService, palette) -> None:
    result = service.results["saw"]
    figure = score_bars(result, palette, result.alternative_ids[int(np.argmin(result.ranks))])
    bars = figure.axes[0].patches
    accent = [bar for bar in bars if _hex(bar.get_facecolor()) == palette.accent.lower()]
    assert len(bars) == 3
    assert len(accent) == 1
    labels = [text.get_text() for text in figure.axes[0].texts]
    assert all("," in label for label in labels)


def _hex(color: tuple[float, ...]) -> str:
    return "#" + "".join(f"{round(value * 255):02x}" for value in color[:3])


def test_radar_has_one_line_per_alternative(service: ProjectService, palette) -> None:
    problem = DecisionProblem.from_project(service.project)
    matrix = oriented_matrix(problem.values, problem.maximize, NormalizationTechnique.MIN_MAX)
    figure = radar(problem, matrix, palette, 0)
    assert len(figure.axes[0].get_lines()) == 3
    assert figure_to_png(figure).startswith(PNG_SIGNATURE)


def test_sensitivity_curves_mark_current_weight_and_threshold(
    service: ProjectService, palette
) -> None:
    sweep = service.sensitivity("C1")
    names = service.comparison.alternative_names
    figure = sensitivity_curves(sweep, names, palette, 0, 0.42)
    texts = [text.get_text() for text in figure.axes[0].texts]
    assert "Poids actuel" in texts
    assert "Seuil" in texts
    assert figure.axes[0].get_ylim()[0] > figure.axes[0].get_ylim()[1]
    assert figure_to_png(figure).startswith(PNG_SIGNATURE)


def test_heatmaps_show_their_values(service: ProjectService, palette) -> None:
    comparison = service.comparison
    ranks = rank_heatmap(comparison, palette)
    assert len(ranks.axes[0].texts) == comparison.ranks.size
    correlations = correlation_heatmap(comparison, palette)
    assert len(correlations.axes[0].texts) == comparison.correlations.size
    acceptability = acceptability_heatmap(
        service.monte_carlo, comparison.alternative_names, palette
    )
    assert any(text.get_text().endswith("%") for text in acceptability.axes[0].texts)


def _texts(story: list) -> str:
    found: list[str] = []
    for item in story:
        if isinstance(item, Paragraph):
            found.append(item.text)
        for row in getattr(item, "_cellvalues", ()):
            found.extend(cell.text for cell in row if isinstance(cell, Paragraph))
    return " ".join(found)


def test_pdf_contains_the_recommendation_and_results(service: ProjectService, tmp_path: Path) -> None:
    light = ChartPalette.from_tokens(tokens_for("light"))
    builder = ReportBuilder(service.bundle(), light)
    text = _texts(builder.story())
    assert "Recommandation : Fournisseur" in text
    assert "Comparaison des méthodes" in text
    assert "PROMETHEE II" in text
    assert "φ" in text
    data = builder.build()
    path = ExportService().write_bytes(tmp_path / "rapport.pdf", data)
    assert path.read_bytes().startswith(b"%PDF")
    assert data.count(b"/Type /Page\n") >= 2


def test_pdf_without_results_still_builds(project: DecisionProject) -> None:
    service = ProjectService()
    service._adopt(project, None)
    light = ChartPalette.from_tokens(tokens_for("light"))
    assert ReportBuilder(service.bundle(), light).build().startswith(b"%PDF")
