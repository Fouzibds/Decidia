"""Graphiques Matplotlib, sans dépendance à Qt.

Les couleurs viennent des jetons de design, reçus sous forme de dictionnaire.
L'orange est réservé à l'alternative recommandée et les autres restent neutres ;
une couleur n'est jamais le seul repère : étiquettes, marqueurs et légendes
portent aussi l'identité.
"""

from __future__ import annotations

import io
import textwrap
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
from matplotlib.colors import ListedColormap
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter
from numpy.typing import NDArray

from decidia.core.analysis import ComparisonResult, MonteCarloResult, WeightSweep
from decidia.core.problem import DecisionProblem, FloatArray
from decidia.models.results import MethodResult

_MARKERS: Final = ("o", "s", "^", "D", "v", "P", "X", "*")
_MAX_LABELLED_LINES: Final = 8
_DPI: Final = 100
_RADAR_LABEL_WIDTH: Final = 14


@dataclass(frozen=True, slots=True)
class ChartPalette:
    """Couleurs d'un thème pour les graphiques."""

    surface: str
    text: str
    muted: str
    grid: str
    axis: str
    accent: str
    neutral: str
    series: tuple[str, ...]
    heat: tuple[str, ...]
    heat_text: tuple[str, ...]

    @classmethod
    def from_tokens(cls, tokens: Mapping[str, str]) -> ChartPalette:
        """Construit la palette à partir des jetons d'un thème."""
        return cls(
            surface=tokens["color.bg.surface"],
            text=tokens["color.text.primary"],
            muted=tokens["color.text.muted"],
            grid=tokens["color.chart.grid"],
            axis=tokens["color.chart.axis"],
            accent=tokens["color.accent.decision"],
            neutral=tokens["color.neutral.data"],
            series=tuple(tokens[f"color.chart.{index}"] for index in range(1, 9)),
            heat=tuple(tokens[f"color.heat.{index}"] for index in range(1, 6)),
            heat_text=tuple(tokens[f"color.heat.on-{index}"] for index in range(1, 6)),
        )


def _french_tick(value: float, _position: float) -> str:
    return f"{value:g}".replace(".", ",").replace("-", "\u2212")


def _figure(palette: ChartPalette, width: float, height: float) -> Figure:
    figure = Figure(
        figsize=(width, height),
        dpi=_DPI,
        facecolor=palette.surface,
        layout="constrained",
    )
    figure.get_layout_engine().set(w_pad=0.08, h_pad=0.08)
    return figure


def _style_axes(axes, palette: ChartPalette, grid_axis: str = "y") -> None:
    axes.set_facecolor(palette.surface)
    for side in ("top", "right"):
        axes.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axes.spines[side].set_color(palette.grid)
    axes.tick_params(colors=palette.axis, labelsize=9, length=0)
    axes.grid(axis=grid_axis, color=palette.grid, linewidth=1)
    axes.set_axisbelow(True)


def score_bars(result: MethodResult, palette: ChartPalette, highlight: str | None = None) -> Figure:
    """Barres horizontales des scores, de la meilleure alternative à la moins bonne."""
    order = sorted(range(len(result.scores)), key=lambda index: (result.ranks[index], index))
    names = [result.alternative_names[index] for index in order]
    scores = [result.scores[index] for index in order]
    leader = highlight or result.alternative_ids[order[0]]
    colors = [
        palette.accent if result.alternative_ids[index] == leader else palette.neutral
        for index in order
    ]
    figure = _figure(palette, 6.0, max(2.2, 0.42 * len(order) + 0.9))
    axes = figure.add_subplot()
    positions = np.arange(len(order))
    bars = axes.barh(
        positions,
        scores,
        height=0.62,
        color=colors,
        edgecolor=palette.surface,
        linewidth=2,
    )
    axes.set_yticks(positions, names)
    axes.invert_yaxis()
    axes.axvline(0, color=palette.axis, linewidth=1)
    axes.bar_label(
        bars,
        labels=[f"{value:.3f}".replace(".", ",") for value in scores],
        padding=4,
        color=palette.text,
        fontsize=9,
    )
    axes.margins(x=0.16)
    axes.xaxis.set_major_formatter(FuncFormatter(_french_tick))
    _style_axes(axes, palette, "x")
    return figure


def radar(
    problem: DecisionProblem,
    matrix: FloatArray,
    palette: ChartPalette,
    highlight_index: int,
) -> Figure:
    """Radar des performances normalisées : l'alternative mise en avant face aux autres."""
    count = len(problem.criterion_names)
    angles = np.linspace(0, 2 * np.pi, count, endpoint=False)
    closed = np.concatenate((angles, angles[:1]))
    figure = _figure(palette, 4.2, 4.6)
    axes = figure.add_subplot(projection="polar")
    axes.set_facecolor(palette.surface)
    axes.set_theta_offset(np.pi / 2)
    axes.set_theta_direction(-1)
    for index, name in enumerate(problem.alternative_names):
        values = np.concatenate((matrix[index], matrix[index][:1]))
        chosen = index == highlight_index
        axes.plot(
            closed,
            values,
            color=palette.accent if chosen else palette.neutral,
            linewidth=2 if chosen else 1,
            zorder=3 if chosen else 2,
            marker=_MARKERS[index % len(_MARKERS)],
            markersize=5 if chosen else 3,
            label=name,
        )
        if chosen:
            axes.fill(closed, values, color=palette.accent, alpha=0.15)
    labels = [
        textwrap.fill(name, _RADAR_LABEL_WIDTH, break_long_words=False)
        for name in problem.criterion_names
    ]
    axes.set_xticks(angles, labels, color=palette.axis, fontsize=8)
    axes.tick_params(axis="x", pad=16)
    axes.set_yticks([0.25, 0.5, 0.75, 1.0], [])
    axes.set_ylim(0, max(1.0, float(matrix.max())))
    axes.spines["polar"].set_color(palette.grid)
    axes.grid(color=palette.grid)
    legend = figure.legend(loc="outside lower center", ncol=2, frameon=False, fontsize=8)
    for text in legend.get_texts():
        text.set_color(palette.text)
    return figure


def sensitivity_curves(
    sweep: WeightSweep,
    names: Sequence[str],
    palette: ChartPalette,
    highlight_index: int,
    threshold: float | None = None,
) -> Figure:
    """Rang de chaque alternative selon un poids (une seule échelle, le rang 1 en haut)."""
    figure = _figure(palette, 7.0, 3.6)
    axes = figure.add_subplot()
    order = [index for index in range(len(names)) if index != highlight_index] + [highlight_index]
    for index in order:
        chosen = index == highlight_index
        marker_every = max(sweep.values.size // 10, 1)
        axes.step(
            sweep.values,
            sweep.ranks[:, index],
            where="mid",
            color=palette.accent if chosen else palette.series[1 + index % 7],
            linewidth=2,
            marker=_MARKERS[index % len(_MARKERS)],
            markevery=marker_every,
            markersize=6 if chosen else 4,
            label=names[index],
            zorder=3 if chosen else 2,
        )
    axes.axvline(sweep.base_weight, color=palette.axis, linewidth=1, linestyle="--")
    axes.annotate(
        "Poids actuel",
        (sweep.base_weight, 1),
        xytext=(4, 4),
        textcoords="offset points",
        color=palette.muted,
        fontsize=8,
    )
    if threshold is not None:
        axes.axvline(threshold, color=palette.text, linewidth=1)
        axes.annotate(
            "Seuil",
            (threshold, len(names)),
            xytext=(4, -10),
            textcoords="offset points",
            color=palette.text,
            fontsize=8,
        )
    axes.set_ylim(len(names) + 0.5, 0.5)
    axes.set_yticks(range(1, len(names) + 1))
    axes.set_xlim(0, 1)
    axes.xaxis.set_major_formatter(FuncFormatter(_french_tick))
    axes.set_xlabel(f"Poids du critère {sweep.criterion_name}", color=palette.axis, fontsize=9)
    axes.set_ylabel("Rang", color=palette.axis, fontsize=9)
    _style_axes(axes, palette, "y")
    if len(names) <= _MAX_LABELLED_LINES:
        legend = figure.legend(loc="outside right center", frameon=False, fontsize=9)
        for text in legend.get_texts():
            text.set_color(palette.text)
    return figure


def _heat_index(value: float, cuts: Sequence[float]) -> int:
    for index, cut in enumerate(cuts):
        if value >= cut:
            return index
    return len(cuts)


def _heatmap(
    cells: NDArray[np.int64],
    labels: Sequence[Sequence[str]],
    rows: Sequence[str],
    columns: Sequence[str],
    palette: ChartPalette,
) -> Figure:
    figure = _figure(
        palette,
        max(4.0, 1.0 * len(columns) + 1.8),
        max(2.0, 0.42 * len(rows) + 0.9),
    )
    axes = figure.add_subplot()
    colormap = ListedColormap(list(palette.heat))
    axes.imshow(cells, cmap=colormap, vmin=0, vmax=len(palette.heat) - 1, aspect="auto")
    axes.set_xticks(range(len(columns)), columns)
    axes.set_yticks(range(len(rows)), rows)
    axes.xaxis.tick_top()
    axes.tick_params(colors=palette.axis, labelsize=9, length=0)
    for side in axes.spines.values():
        side.set_visible(False)
    axes.set_xticks(np.arange(-0.5, len(columns)), minor=True)
    axes.set_yticks(np.arange(-0.5, len(rows)), minor=True)
    axes.grid(which="minor", color=palette.surface, linewidth=2)
    axes.tick_params(which="minor", length=0)
    for row, entries in enumerate(labels):
        for column, text in enumerate(entries):
            axes.text(
                column,
                row,
                text,
                ha="center",
                va="center",
                fontsize=9,
                color=palette.heat_text[int(cells[row, column])],
            )
    return figure


def rank_heatmap(comparison: ComparisonResult, palette: ChartPalette) -> Figure:
    """Carte de chaleur des rangs : alternatives × méthodes."""
    cells = np.clip(comparison.ranks - 1, 0, len(palette.heat) - 1)
    labels = [[str(int(value)) for value in row] for row in comparison.ranks]
    return _heatmap(
        cells, labels, comparison.alternative_names, comparison.method_labels, palette
    )


def correlation_heatmap(comparison: ComparisonResult, palette: ChartPalette) -> Figure:
    """Carte de chaleur des corrélations de Spearman."""
    cuts = (0.95, 0.80, 0.65, 0.50)
    cells = np.vectorize(lambda value: _heat_index(value, cuts))(comparison.correlations)
    labels = [
        [f"{value:.2f}".replace(".", ",").replace("-", "−") for value in row]
        for row in comparison.correlations
    ]
    return _heatmap(cells, labels, comparison.method_labels, comparison.method_labels, palette)


def acceptability_heatmap(
    result: MonteCarloResult,
    names: Sequence[str],
    palette: ChartPalette,
) -> Figure:
    """Matrice d'acceptabilité : probabilité d'occuper chaque rang."""
    cuts = (0.60, 0.30, 0.10, 0.02)
    cells = np.vectorize(lambda value: _heat_index(value, cuts))(result.acceptability)
    labels = [[f"{round(value * 100)} %" for value in row] for row in result.acceptability]
    columns = [f"Rang {index + 1}" for index in range(len(names))]
    return _heatmap(cells, labels, names, columns, palette)


def figure_to_png(figure: Figure, scale: float = 2.0) -> bytes:
    """Rend un graphique en PNG."""
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png", dpi=_DPI * scale, facecolor=figure.get_facecolor())
    return buffer.getvalue()
