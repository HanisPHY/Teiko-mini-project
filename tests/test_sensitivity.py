"""Tests for the Part 3 sensitivity analyses."""

from contextlib import closing
from statistics import median

import pytest

from analysis.cohorts import MELANOMA_MIRACLIB_PBMC
from analysis.config import CELL_POPULATIONS
from analysis.db import connect_existing
from analysis.response_stats import (
    CohortSample,
    compare_responders,
    load_cohort,
    values_per_subject,
)
from analysis.sensitivity import (
    PRIMARY,
    SETTINGS,
    Setting,
    mann_whitney_p,
    run_sensitivity,
    run_setting,
    summarize_settings,
    values_per_sample,
    welch_t_p,
)


def sample(subject_id, response, day, percentage, population="b_cell"):
    return CohortSample(subject_id, response, day, population, percentage)


def two_groups_two_days(shift_responders=0.0):
    """Six subjects per group with two timepoints each, for every population."""
    samples = []
    for index in range(6):
        for day, offset in ((0, 0.0), (7, 1.0)):
            for population in CELL_POPULATIONS:
                samples.append(
                    CohortSample(
                        f"r{index}", "yes", day, population, index + offset + shift_responders
                    )
                )
                samples.append(CohortSample(f"n{index}", "no", day, population, index + offset))
    return samples


@pytest.fixture
def cohort_samples(cohort_db):
    with closing(connect_existing(cohort_db)) as conn:
        return load_cohort(conn, MELANOMA_MIRACLIB_PBMC)


# --- the building blocks -------------------------------------------------------


def test_values_per_sample_keeps_every_timepoint_as_its_own_value():
    samples = [sample("a", "yes", 0, 10.0), sample("a", "yes", 7, 20.0), sample("b", "no", 0, 5.0)]

    values = values_per_sample(samples)["b_cell"]

    assert values.responders == [10.0, 20.0]
    assert values.non_responders == [5.0]


def test_values_per_subject_can_summarize_with_the_median():
    samples = [sample("a", "yes", d, v) for d, v in ((0, 1.0), (7, 2.0), (14, 9.0))]

    assert values_per_subject(samples)["b_cell"].responders == [4.0]  # mean
    assert values_per_subject(samples, summarize=median)["b_cell"].responders == [2.0]


def test_both_tests_detect_a_clear_difference_and_ignore_none():
    low, high = list(range(20)), list(range(20, 40))

    assert mann_whitney_p(high, low) < 0.001
    assert welch_t_p(high, low) < 0.001
    assert mann_whitney_p(low, low) == pytest.approx(1.0)
    assert welch_t_p(low, low) == pytest.approx(1.0)


# --- settings ------------------------------------------------------------------


def test_each_setting_changes_one_choice_of_the_primary_analysis():
    for setting in SETTINGS[1:]:
        changed = [
            setting.values is not PRIMARY.values,
            setting.test is not PRIMARY.test,
            setting.correct is not PRIMARY.correct,
        ]
        assert sum(changed) == 1, setting.name


def test_setting_names_are_unique():
    assert len({setting.name for setting in SETTINGS}) == len(SETTINGS)


def test_primary_setting_reproduces_the_primary_analysis(cohort_samples):
    expected = compare_responders(values_per_subject(cohort_samples))

    results = run_setting(PRIMARY, cohort_samples)

    assert [r.population for r in results] == [c.population for c in expected]
    assert [r.p_value for r in results] == pytest.approx([c.p_value for c in expected])
    assert [r.q_value for r in results] == pytest.approx([c.q_value for c in expected])


def test_run_setting_applies_its_own_correction():
    no_correction = Setting("raw", values_per_subject, mann_whitney_p, lambda ps: list(ps))
    samples = two_groups_two_days(shift_responders=0.5)

    results = run_setting(no_correction, samples)

    assert all(r.q_value == r.p_value for r in results)


def test_run_sensitivity_returns_every_setting_and_population(cohort_samples):
    results = run_sensitivity(cohort_samples)

    assert len(results) == len(SETTINGS) * len(CELL_POPULATIONS)
    assert [r.setting for r in results[:: len(CELL_POPULATIONS)]] == [s.name for s in SETTINGS]


def test_clear_difference_is_significant_in_every_setting():
    results = run_sensitivity(two_groups_two_days(shift_responders=100.0))

    assert all(r.significant for r in results)


def test_no_difference_is_significant_in_no_setting():
    results = run_sensitivity(two_groups_two_days())

    assert not any(r.significant for r in results)


# --- summaries -----------------------------------------------------------------


def test_summary_names_the_lowest_q_and_every_significant_population():
    results = run_sensitivity(two_groups_two_days(shift_responders=100.0))

    summaries = summarize_settings(results)

    assert [s.setting for s in summaries] == [s.name for s in SETTINGS]
    assert all(s.significant_populations == ", ".join(CELL_POPULATIONS) for s in summaries)


def test_summary_says_none_when_nothing_is_significant():
    summaries = summarize_settings(run_sensitivity(two_groups_two_days()))

    assert {s.significant_populations for s in summaries} == {"none"}
