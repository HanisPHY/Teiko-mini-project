"""Sensitivity analyses for Part 3: does the conclusion survive other reasonable choices?

The primary analysis makes three choices: one value per subject (the mean of their
timepoints), the Mann-Whitney U test, and Benjamini-Hochberg correction. Each setting
below changes one of those choices and repeats the comparison. A conclusion that holds
in every setting doesn't depend on how the analysis was set up; one that changes with
the setting is reported as sensitive to the method, whichever way it goes.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial
from statistics import median
from typing import NamedTuple

from scipy.stats import mannwhitneyu, ttest_ind

from analysis.config import CELL_POPULATIONS
from analysis.multiple_testing import benjamini_hochberg, bonferroni, holm
from analysis.response_stats import (
    ALPHA,
    NON_RESPONDER,
    RESPONDER,
    CohortSample,
    GroupValues,
    values_per_subject,
)

Values = dict[str, GroupValues]


def mann_whitney_p(responders: Sequence[float], non_responders: Sequence[float]) -> float:
    return float(mannwhitneyu(responders, non_responders, alternative="two-sided").pvalue)


def welch_t_p(responders: Sequence[float], non_responders: Sequence[float]) -> float:
    # Welch's version, because it doesn't assume the two groups have equal variances.
    return float(ttest_ind(responders, non_responders, equal_var=False).pvalue)


def values_per_sample(samples: list[CohortSample]) -> Values:
    """Per population, one value per sample: each timepoint counts as its own observation."""
    return {
        population: GroupValues(
            responders=_percentages(samples, population, RESPONDER),
            non_responders=_percentages(samples, population, NON_RESPONDER),
        )
        for population in CELL_POPULATIONS
    }


def _percentages(samples: list[CohortSample], population: str, response: str) -> list[float]:
    return [s.percentage for s in samples if s.population == population and s.response == response]


@dataclass(frozen=True)
class Setting:
    name: str
    values: Callable[[list[CohortSample]], Values]  # which numbers are compared
    test: Callable[[Sequence[float], Sequence[float]], float]  # returns a two-sided p-value
    correct: Callable[[Sequence[float]], list[float]]  # multiple-testing correction


PRIMARY = Setting(
    "Primary: Mann-Whitney, subject mean, BH",
    values_per_subject,
    mann_whitney_p,
    benjamini_hochberg,
)
SETTINGS = (
    PRIMARY,
    Setting(
        "Samples treated as independent", values_per_sample, mann_whitney_p, benjamini_hochberg
    ),
    Setting(
        "Subject median instead of mean",
        partial(values_per_subject, summarize=median),
        mann_whitney_p,
        benjamini_hochberg,
    ),
    Setting("Holm instead of BH", values_per_subject, mann_whitney_p, holm),
    Setting("Bonferroni instead of BH", values_per_subject, mann_whitney_p, bonferroni),
    Setting(
        "Welch t-test instead of Mann-Whitney", values_per_subject, welch_t_p, benjamini_hochberg
    ),
)


class SensitivityResult(NamedTuple):
    setting: str
    population: str
    p_value: float
    q_value: float  # p-value after this setting's multiple-testing correction
    significant: bool


SENSITIVITY_COLUMNS = SensitivityResult._fields


class SettingSummary(NamedTuple):
    """One line per setting: the population closest to significance, and which (if any) made it."""

    setting: str
    lowest_q_population: str
    p_value: float
    q_value: float
    significant_populations: str


SETTING_SUMMARY_COLUMNS = SettingSummary._fields


def run_setting(setting: Setting, samples: list[CohortSample]) -> list[SensitivityResult]:
    values = setting.values(samples)
    p_values = [setting.test(g.responders, g.non_responders) for g in values.values()]
    q_values = setting.correct(p_values)
    return [
        SensitivityResult(setting.name, population, p, q, q < ALPHA)
        for population, p, q in zip(values, p_values, q_values, strict=True)
    ]


def run_sensitivity(
    samples: list[CohortSample], settings: Sequence[Setting] = SETTINGS
) -> list[SensitivityResult]:
    return [result for setting in settings for result in run_setting(setting, samples)]


def summarize_settings(results: list[SensitivityResult]) -> list[SettingSummary]:
    by_setting: dict[str, list[SensitivityResult]] = {}
    for result in results:
        by_setting.setdefault(result.setting, []).append(result)

    summaries = []
    for setting, rows in by_setting.items():
        lowest = min(rows, key=lambda row: row.q_value)
        significant = [row.population for row in rows if row.significant]
        summaries.append(
            SettingSummary(
                setting=setting,
                lowest_q_population=lowest.population,
                p_value=lowest.p_value,
                q_value=lowest.q_value,
                significant_populations=", ".join(significant) or "none",
            )
        )
    return summaries
