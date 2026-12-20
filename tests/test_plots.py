"""Tests for the responder vs non-responder box plot."""

import pytest

from analysis.config import CELL_POPULATIONS
from analysis.frequencies import SampleFrequency
from analysis.plots import (
    GROUP_COLORS,
    MEAN_LABEL,
    NON_RESPONDER_COLOR,
    POPULATION_COLORS,
    RESPONDER_COLOR,
    composition_chart,
    distribution_boxplot,
    response_boxplot,
)
from analysis.response_stats import ALL_TIMEPOINTS, GroupValues, compare_by_timepoint

ANALYSES = (ALL_TIMEPOINTS, "day 0", "day 7")


def build_values():
    """Responders clearly higher in every analysis; day 7 values are shifted up by 100
    so each analysis's boxes can be told apart by their y-values."""
    values = {}
    for analysis in ANALYSES:
        shift = 100 if analysis == "day 7" else 0
        responders = [v + shift for v in range(20, 40)]
        non_responders = [v + shift for v in range(20)]
        values[analysis] = {p: GroupValues(responders, non_responders) for p in CELL_POPULATIONS}
    return values


def build_figure():
    values = build_values()
    return response_boxplot(values, compare_by_timepoint(values), title="Test title")


def test_one_responder_and_one_non_responder_trace_per_population():
    figure = build_figure()

    assert len(figure.data) == 2 * len(CELL_POPULATIONS)
    assert [trace.name for trace in figure.data[:2]] == ["Responders", "Non-responders"]


def test_each_trace_puts_the_days_first_and_the_mean_last():
    responders = build_figure().data[0]

    assert list(dict.fromkeys(responders.x)) == ["Day 0", "Day 7", MEAN_LABEL]


def test_each_box_holds_that_analysis_values():
    responders = build_figure().data[0]
    by_category = {}
    for category, value in zip(responders.x, responders.y, strict=True):
        by_category.setdefault(category, []).append(value)

    assert by_category["Day 0"] == list(range(20, 40))
    assert by_category["Day 7"] == list(range(120, 140))
    assert by_category[MEAN_LABEL] == list(range(20, 40))


def test_groups_keep_the_same_color_in_every_panel():
    figure = build_figure()

    assert {t.marker.color for t in figure.data if t.name == "Responders"} == {RESPONDER_COLOR}
    assert {t.marker.color for t in figure.data if t.name == "Non-responders"} == {
        NON_RESPONDER_COLOR
    }


def test_legend_lists_each_group_once():
    shown = [trace.name for trace in build_figure().data if trace.showlegend]

    assert shown == ["Responders", "Non-responders"]


def test_panels_are_titled_by_population():
    titles = [a.text for a in build_figure().layout.annotations if a.text.startswith("<b>")]

    assert titles == [f"<b>{population}</b>" for population in CELL_POPULATIONS]


def test_tick_labels_show_each_analysis_q_value_and_significance():
    ticks = build_figure().layout.xaxis.ticktext

    assert len(ticks) == 3
    assert ticks[0].startswith("Day 0<br>")
    assert ticks[2].startswith(f"{MEAN_LABEL}<br>")
    assert all("q = " in tick and "*" in tick for tick in ticks)  # all clearly significant


# --- Part 2 figures -------------------------------------------------------------


def frequency_rows():
    rows = []
    for index, (condition, response) in enumerate(
        [("melanoma", "yes"), ("melanoma", "no"), ("carcinoma", "yes"), ("healthy", None)]
    ):
        for population in CELL_POPULATIONS:
            rows.append(
                SampleFrequency(
                    f"s{index}",
                    f"sbj{index}",
                    "prj1",
                    condition,
                    "miraclib",
                    response,
                    "F",
                    "PBMC",
                    0,
                    100,
                    population,
                    20,
                    20.0,
                )
            )
    return rows


def test_composition_chart_has_one_labelled_bar_per_population():
    composition = {
        "b_cell": 10.0,
        "cd8_t_cell": 25.0,
        "cd4_t_cell": 30.0,
        "nk_cell": 15.0,
        "monocyte": 20.0,
    }

    bars = composition_chart(composition).data[0]

    assert list(bars.y) == list(composition)
    assert list(bars.text) == ["10.0%", "25.0%", "30.0%", "15.0%", "20.0%"]
    assert list(bars.marker.color) == [POPULATION_COLORS[p] for p in composition]


def test_distribution_boxplot_without_split_has_one_trace():
    figure = distribution_boxplot(frequency_rows(), split_by=None)

    assert len(figure.data) == 1
    assert len(figure.data[0].y) == 4 * len(CELL_POPULATIONS)
    assert not figure.layout.showlegend


def test_distribution_boxplot_splits_into_readable_groups():
    figure = distribution_boxplot(frequency_rows(), split_by="response")

    assert [trace.name for trace in figure.data] == ["Non-responder", "Responder", "Unknown"]
    assert [trace.marker.color for trace in figure.data] == list(GROUP_COLORS)


def test_distribution_boxplot_refuses_more_groups_than_colors():
    rows = frequency_rows()
    rows += [r._replace(sample="s9", condition="lymphoma") for r in rows[:5]]

    with pytest.raises(ValueError, match="at most 3"):
        distribution_boxplot(rows, split_by="condition")


def test_response_boxplot_keeps_tick_labels_horizontal():
    assert build_figure().layout.xaxis.tickangle == 0
