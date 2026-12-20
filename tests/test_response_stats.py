"""Tests for Part 3: responder vs non-responder comparison."""

from contextlib import closing

import pytest

from analysis.cohorts import MELANOMA_MIRACLIB_PBMC
from analysis.config import CELL_POPULATIONS
from analysis.db import connect_existing
from analysis.response_stats import (
    ALL_TIMEPOINTS,
    CohortSample,
    GroupValues,
    compare_by_timepoint,
    compare_responders,
    load_cohort,
    significant_populations,
    values_by_timepoint,
    values_per_subject,
)


def sample(subject_id, response, day, percentage, population="b_cell"):
    return CohortSample(subject_id, response, day, population, percentage)


def groups_for_every_population(responders, non_responders):
    return {p: GroupValues(list(responders), list(non_responders)) for p in CELL_POPULATIONS}


# --- load_cohort ---------------------------------------------------------------


def test_load_cohort_keeps_only_the_requested_cohort(cohort_db):
    with closing(connect_existing(cohort_db)) as conn:
        samples = load_cohort(conn, MELANOMA_MIRACLIB_PBMC)

    # cohort_rows() adds one healthy, one carcinoma, one phauximab and one WB subject,
    # and each must be excluded.
    assert {s.subject_id for s in samples} == {"r1", "r2", "n1", "n2"}
    assert len(samples) == 4 * 2 * len(CELL_POPULATIONS)  # subjects x days x populations


def test_load_cohort_attaches_response_day_and_percentage(cohort_db):
    with closing(connect_existing(cohort_db)) as conn:
        samples = load_cohort(conn, MELANOMA_MIRACLIB_PBMC)

    r1_cd4 = [s for s in samples if s.subject_id == "r1" and s.population == "cd4_t_cell"]
    assert sorted(s.day for s in r1_cd4) == [0, 7]
    assert {s.response for s in r1_cd4} == {"yes"}
    # r1: b 100, cd8 200, cd4 400, nk 400, monocyte 500 -> total 1600.
    assert r1_cd4[0].percentage == pytest.approx(400 / 1600 * 100)


# --- values_per_subject --------------------------------------------------------


def test_values_per_subject_averages_each_subjects_timepoints():
    samples = [
        sample("a", "yes", 0, 10.0),
        sample("a", "yes", 7, 20.0),
        sample("b", "no", 0, 5.0),
        sample("b", "no", 7, 7.0),
    ]

    values = values_per_subject(samples)["b_cell"]

    assert values.responders == [15.0]
    assert values.non_responders == [6.0]


def test_values_per_subject_can_pick_one_timepoint():
    samples = [sample("a", "yes", 0, 10.0), sample("a", "yes", 7, 20.0)]

    assert values_per_subject(samples, day=7)["b_cell"].responders == [20.0]


def test_values_per_subject_returns_every_population_in_csv_order():
    assert list(values_per_subject([])) == list(CELL_POPULATIONS)


# --- compare_responders --------------------------------------------------------


def test_clear_difference_is_significant_with_maximal_effect_size():
    values = groups_for_every_population(responders=range(20, 40), non_responders=range(0, 20))

    comparison = compare_responders(values)[0]

    assert comparison.significant
    assert comparison.p_value < 0.001
    assert comparison.rank_biserial == pytest.approx(1.0)  # every responder is higher
    assert comparison.median_difference == pytest.approx(20.0)
    assert (comparison.responders_n, comparison.non_responders_n) == (20, 20)


def test_identical_groups_are_not_significant():
    values = groups_for_every_population(responders=range(20), non_responders=range(20))

    comparisons = compare_responders(values)

    assert not any(c.significant for c in comparisons)
    assert all(c.rank_biserial == pytest.approx(0.0) for c in comparisons)


def test_negative_effect_size_when_responders_are_lower():
    values = groups_for_every_population(responders=range(0, 20), non_responders=range(20, 40))

    assert compare_responders(values)[0].rank_biserial == pytest.approx(-1.0)


def test_q_values_are_adjusted_across_populations():
    # One real difference among five populations: adjusting for five tests makes its
    # q-value larger than its raw p-value.
    values = groups_for_every_population(responders=range(20), non_responders=range(20))
    values["cd4_t_cell"] = GroupValues(list(range(5, 25)), list(range(0, 20)))

    cd4 = {c.population: c for c in compare_responders(values)}["cd4_t_cell"]

    assert cd4.q_value > cd4.p_value


def test_comparison_needs_subjects_in_both_groups():
    values = groups_for_every_population(responders=[1.0, 2.0], non_responders=[])

    with pytest.raises(ValueError, match="b_cell: need subjects in both groups"):
        compare_responders(values)


def test_significant_populations_lists_only_significant_ones():
    values = groups_for_every_population(responders=range(20), non_responders=range(20))
    values["monocyte"] = GroupValues(list(range(20, 40)), list(range(0, 20)))

    assert significant_populations(compare_responders(values)) == ["monocyte"]


# --- values_by_timepoint / compare_by_timepoint ---------------------------------


def test_values_by_timepoint_gives_the_mean_then_each_day():
    samples = [
        sample("a", "yes", 0, 10.0),
        sample("a", "yes", 7, 20.0),
        sample("b", "no", 0, 5.0),
        sample("b", "no", 7, 7.0),
    ]

    values = values_by_timepoint(samples)

    assert list(values) == [ALL_TIMEPOINTS, "day 0", "day 7"]
    assert values[ALL_TIMEPOINTS]["b_cell"].responders == [15.0]
    assert values["day 0"]["b_cell"].responders == [10.0]
    assert values["day 7"]["b_cell"].non_responders == [7.0]


def test_compare_by_timepoint_tests_every_analysis(cohort_db):
    with closing(connect_existing(cohort_db)) as conn:
        samples = load_cohort(conn, MELANOMA_MIRACLIB_PBMC)

    analyses = compare_by_timepoint(values_by_timepoint(samples))

    assert list(analyses) == [ALL_TIMEPOINTS, "day 0", "day 7"]
    assert all(len(rows) == len(CELL_POPULATIONS) for rows in analyses.values())
    overall = {c.population: c for c in analyses[ALL_TIMEPOINTS]}
    # Responders have more CD4 T cells in cohort_rows(), so the effect points their way.
    assert overall["cd4_t_cell"].rank_biserial == pytest.approx(1.0)
    assert overall["cd4_t_cell"].responders_n == 2
