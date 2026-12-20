"""Plotly figures, shared by run_analysis.py (saved as HTML) and the dashboard."""

from __future__ import annotations

import math
from collections.abc import Sequence

# Imported only so it is fully loaded before any figure is built. Plotly reads pandas
# straight from sys.modules without waiting for it to finish importing. In the
# dashboard, sessions run in parallel threads: if one is importing pandas for the
# first time while another builds a figure, Plotly finds it half-built and crashes.
# Every figure goes through this module, and this import blocks until pandas is
# complete, so no figure can see it half-built. (tests/test_plots_threading.py)
import pandas  # noqa: F401
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from analysis.config import CELL_POPULATIONS
from analysis.frequencies import SampleFrequency
from analysis.labels import field_label, value_label
from analysis.response_stats import ALL_TIMEPOINTS, GroupValues, PopulationComparison

# A colorblind-validated categorical palette, used in this fixed order and never cycled.
# Any 5 in a row pass the checks for adjacent marks (stacked bars); only the first 3 pass
# when every pair can sit side by side, which caps split box plots at 3 groups.
CATEGORICAL = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac")
GROUP_COLORS = CATEGORICAL[:3]
POPULATION_COLORS = dict(zip(CELL_POPULATIONS, CATEGORICAL, strict=True))

# Responders and non-responders keep the same two colors in every Part 3 chart.
RESPONDER_COLOR, NON_RESPONDER_COLOR = CATEGORICAL[0], CATEGORICAL[1]
TEXT_COLOR = "#191919"
MUTED_TEXT_COLOR = "#666666"
GRID_COLOR = "#e6e6e6"

PANEL_COLUMNS = 3
MEAN_LABEL = "Mean"

# (legend name, color, GroupValues attribute holding that group's values)
GROUPS = (
    ("Responders", RESPONDER_COLOR, "responders"),
    ("Non-responders", NON_RESPONDER_COLOR, "non_responders"),
)


def response_boxplot(
    values: dict[str, dict[str, GroupValues]],
    comparisons: dict[str, list[PopulationComparison]],
    title: str,
) -> go.Figure:
    """One panel per population. Along each panel's x-axis: every timepoint, then the
    per-subject mean, each as a responder box next to a non-responder box.

    values and comparisons are keyed by analysis label, as returned by
    values_by_timepoint and compare_by_timepoint. Every box holds one value per subject.
    """
    analyses = _plot_order(list(values))
    populations = list(values[analyses[0]])
    by_key = {(a, c.population): c for a, rows in comparisons.items() for c in rows}

    figure = make_subplots(
        rows=math.ceil(len(populations) / PANEL_COLUMNS),
        cols=PANEL_COLUMNS,
        subplot_titles=[f"<b>{population}</b>" for population in populations],
        horizontal_spacing=0.06,
        vertical_spacing=0.2,
    )
    for index, population in enumerate(populations):
        row, col = index // PANEL_COLUMNS + 1, index % PANEL_COLUMNS + 1
        for name, color, attribute in GROUPS:
            x, y = _box_data(values, analyses, population, attribute)
            figure.add_trace(_box(name, x, y, color, show_legend=index == 0), row=row, col=col)
        figure.update_xaxes(
            categoryorder="array",
            categoryarray=[analysis_display_name(a) for a in analyses],
            tickvals=[analysis_display_name(a) for a in analyses],
            ticktext=[_tick_label(a, by_key[(a, population)]) for a in analyses],
            tickangle=0,  # panels can be narrow (in the dashboard); never tilt the labels
            row=row,
            col=col,
        )
        # A dotted rule sets the mean apart from the single days: it summarises them,
        # it isn't another timepoint.
        figure.add_vline(
            x=len(analyses) - 1.5, line={"color": "#b3b3b3", "dash": "dot"}, row=row, col=col
        )

    _style(figure, title, _footnote(values[ALL_TIMEPOINTS]))
    return figure


def _plot_order(analyses: list[str]) -> list[str]:
    # Days first in time order, so the eye follows the trial, then their mean.
    return [a for a in analyses if a != ALL_TIMEPOINTS] + [ALL_TIMEPOINTS]


def analysis_display_name(analysis: str) -> str:
    """How an analysis label reads on screen: "Day 0", or "Mean" for the primary."""
    return MEAN_LABEL if analysis == ALL_TIMEPOINTS else analysis.capitalize()


def _tick_label(analysis: str, comparison: PopulationComparison) -> str:
    marker = "*" if comparison.significant else ""
    return (
        f"{analysis_display_name(analysis)}<br>"
        f"<span style='font-size:11px;color:{MUTED_TEXT_COLOR}'>"
        f"q = {comparison.q_value:.2g}{marker}</span>"
    )


def _box_data(
    values: dict[str, dict[str, GroupValues]],
    analyses: list[str],
    population: str,
    attribute: str,
) -> tuple[list[str], list[float]]:
    """Flatten one group's values across analyses into the x/y lists Plotly groups by."""
    x: list[str] = []
    y: list[float] = []
    for analysis in analyses:
        subject_values = getattr(values[analysis][population], attribute)
        x += [analysis_display_name(analysis)] * len(subject_values)
        y += subject_values
    return x, y


def _box(name: str, x: list[str], y: list[float], color: str, show_legend: bool) -> go.Box:
    return go.Box(
        x=x,
        y=y,
        name=name,
        legendgroup=name,  # one legend entry toggles this group in every panel
        # Without a shared offset group, Plotly reserves a slot for every box trace in the
        # figure, not just the two in this panel, and each box comes out a sliver wide.
        offsetgroup=name,
        showlegend=show_legend,
        marker={"color": color, "size": 4, "opacity": 0.6},
        line={"color": color, "width": 2},
        boxpoints="outliers",  # Plotly's own box hover already lists median, quartiles and fences
    )


def _footnote(groups_by_population: dict[str, GroupValues]) -> str:
    any_population = next(iter(groups_by_population.values()))
    return (
        "Mean = each subject's three timepoints averaged (the primary analysis). "
        f"One value per subject in every box ({len(any_population.responders)} responders, "
        f"{len(any_population.non_responders)} non-responders).<br>"
        "q = Mann-Whitney U p-value, Benjamini-Hochberg adjusted across the five populations, "
        "separately for each day and for the mean; * q < 0.05."
    )


def _style(figure: go.Figure, title: str, footnote: str) -> None:
    figure.update_layout(
        title={"text": title, "x": 0, "xanchor": "left", "y": 0.98},
        template="plotly_white",
        font={"color": TEXT_COLOR, "size": 13},
        boxmode="group",
        boxgap=0.3,
        boxgroupgap=0.15,
        legend={"orientation": "h", "x": 0, "y": 1.1, "xanchor": "left"},
        height=920,
        margin={"t": 140, "l": 60, "r": 20, "b": 130},
    )
    figure.add_annotation(
        text=footnote,
        xref="paper",
        yref="paper",
        x=0,
        y=-0.16,
        xanchor="left",
        align="left",
        showarrow=False,
        font={"size": 12, "color": MUTED_TEXT_COLOR},
    )
    # Each population keeps its own y-axis: they sit at very different levels (around 10%
    # for B cells, 30% for CD4 T cells), and one shared scale would flatten the small ones.
    # Within a panel, all timepoints share that axis, so changes over time read directly.
    figure.update_yaxes(gridcolor=GRID_COLOR, zeroline=False, ticksuffix="%")
    figure.update_yaxes(title_text="Relative frequency", col=1)


# --- Part 2 figures -------------------------------------------------------------


def composition_chart(composition: dict[str, float], title: str = "") -> go.Figure:
    """Each population's share of a sample's cells, one horizontal bar per population.

    Separate bars, not one stacked bar: each share is read straight off its own bar and
    label, which stays legible in a narrow card where small stacked segments would not.
    """
    populations = list(composition)
    shares = [composition[p] for p in populations]
    figure = go.Figure(
        go.Bar(
            x=shares,
            y=populations,
            orientation="h",
            marker={"color": [POPULATION_COLORS[p] for p in populations]},
            text=[f"{share:.1f}%" for share in shares],
            textposition="outside",
            textfont={"color": TEXT_COLOR},
            cliponaxis=False,  # keep the value labels visible past the plot area
            hovertemplate="%{y}: %{x:.2f}% of cells<extra></extra>",
        )
    )
    figure.update_layout(
        title={"text": title, "x": 0, "xanchor": "left", "font": {"size": 14}},
        template="plotly_white",
        font={"color": TEXT_COLOR, "size": 13},
        height=60 + 34 * len(populations) + (30 if title else 0),
        margin={"t": 40 if title else 10, "l": 10, "r": 50, "b": 10},
        bargap=0.35,
        showlegend=False,
        xaxis={"visible": False, "range": [0, max(shares, default=0) * 1.15]},
        # Reversed, so the first population in CSV order sits at the top.
        yaxis={"autorange": "reversed", "ticksuffix": "  "},
    )
    return figure


def distribution_boxplot(rows: Sequence[SampleFrequency], split_by: str | None) -> go.Figure:
    """Each population's relative frequency across samples, optionally one box per group.

    split_by names a SampleFrequency field ("condition", "response", ...). It may have at
    most three values, the most the palette can tell apart side by side.
    """
    groups = (
        sorted({value_label(split_by, getattr(r, split_by)) for r in rows}) if split_by else [""]
    )
    if len(groups) > len(GROUP_COLORS):
        raise ValueError(f"can't split by {split_by}: {len(groups)} groups, at most 3 fit")

    figure = go.Figure()
    for group, color in zip(groups, GROUP_COLORS, strict=False):
        chosen = [
            r
            for r in rows
            if r.percentage is not None
            and (not split_by or value_label(split_by, getattr(r, split_by)) == group)
        ]
        figure.add_trace(
            go.Box(
                x=[r.population for r in chosen],
                y=[r.percentage for r in chosen],
                name=group or "All samples",
                offsetgroup=group or "all",
                marker={"color": color, "size": 3, "opacity": 0.5},
                line={"color": color, "width": 2},
                boxpoints="outliers",
            )
        )
    figure.update_layout(
        template="plotly_white",
        font={"color": TEXT_COLOR, "size": 13},
        boxmode="group",
        height=420,
        margin={"t": 30, "l": 60, "r": 10, "b": 40},
        showlegend=bool(split_by),
        legend={
            "orientation": "h",
            "x": 0,
            "y": 1.08,
            "title": {"text": field_label(split_by or "")},
        },
        xaxis={"categoryorder": "array", "categoryarray": list(CELL_POPULATIONS)},
        yaxis={"title": "Relative frequency", "ticksuffix": "%", "gridcolor": GRID_COLOR},
    )
    return figure
