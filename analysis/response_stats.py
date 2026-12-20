"""Part 3: compare cell population frequencies between responders and non-responders.

Method, and why:
- The unit of analysis is the subject, not the sample. Response belongs to the subject,
  so each subject counts once, even though they give a sample at several timepoints.
- A subject's value is the mean of their relative frequencies over the timepoints analysed.
- Mann-Whitney U (two-sided) compares the groups. It doesn't assume normally
  distributed percentages, so it needs no distribution check first.
- Five populations means five tests, so p-values are adjusted with Benjamini-Hochberg
  (false discovery rate). A population counts as significant when its adjusted
  q-value is below ALPHA.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from statistics import mean, median
from typing import NamedTuple

from scipy.stats import mannwhitneyu

from analysis.cohorts import Cohort
from analysis.config import CELL_POPULATIONS
from analysis.db import load_sql
from analysis.multiple_testing import benjamini_hochberg

ALPHA = 0.05
RESPONDER = "yes"
NON_RESPONDER = "no"
ALL_TIMEPOINTS = "all timepoints"


class CohortSample(NamedTuple):
    """One population's relative frequency in one sample of the cohort."""

    subject_id: str
    response: str
    day: int
    population: str
    percentage: float


@dataclass(frozen=True)
class GroupValues:
    """One value per subject for a single population, split by response."""

    responders: list[float]
    non_responders: list[float]


class PopulationComparison(NamedTuple):
    population: str
    responders_n: int
    non_responders_n: int
    responders_median: float
    non_responders_median: float
    median_difference: float  # responders minus non-responders, in percentage points
    rank_biserial: float  # effect size from -1 to 1; above 0 means responders tend higher
    u_statistic: float
    p_value: float
    q_value: float  # p-value after Benjamini-Hochberg adjustment across populations
    significant: bool


COMPARISON_COLUMNS = PopulationComparison._fields


def load_cohort(conn: sqlite3.Connection, cohort: Cohort) -> list[CohortSample]:
    rows = conn.execute(load_sql("cohort_frequencies"), cohort.sql_params())
    return [CohortSample(*row) for row in rows]


def cohort_days(samples: list[CohortSample]) -> list[int]:
    return sorted({sample.day for sample in samples})


def values_per_subject(
    samples: list[CohortSample],
    day: int | None = None,
    summarize: Callable[[list[float]], float] = mean,
) -> dict[str, GroupValues]:
    """Per population, one value per subject: their frequencies over the chosen samples,
    combined by summarize (the mean unless a sensitivity analysis asks otherwise).

    day=None uses every timepoint; a day picks out that timepoint alone.
    """
    # One pass groups every percentage by (population, response), then by subject.
    by_group: dict[tuple[str, str], dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for sample in samples:
        if day is None or sample.day == day:
            by_group[(sample.population, sample.response)][sample.subject_id].append(
                sample.percentage
            )

    return {
        population: GroupValues(
            responders=_summarize_subjects(by_group[(population, RESPONDER)], summarize),
            non_responders=_summarize_subjects(by_group[(population, NON_RESPONDER)], summarize),
        )
        for population in CELL_POPULATIONS
    }


def _summarize_subjects(
    by_subject: dict[str, list[float]], summarize: Callable[[list[float]], float]
) -> list[float]:
    # Sorted by subject ID, so the order never depends on the order rows come back in.
    return [summarize(by_subject[subject]) for subject in sorted(by_subject)]


def compare_responders(values: dict[str, GroupValues]) -> list[PopulationComparison]:
    """Test every population, then adjust the p-values together for multiple testing."""
    tests = [_test_population(population, values[population]) for population in values]
    q_values = benjamini_hochberg([test["p_value"] for test in tests])
    return [
        PopulationComparison(**test, q_value=q, significant=q < ALPHA)
        for test, q in zip(tests, q_values, strict=True)
    ]


def _test_population(population: str, groups: GroupValues) -> dict[str, object]:
    responders, non_responders = groups.responders, groups.non_responders
    if not responders or not non_responders:
        raise ValueError(
            f"{population}: need subjects in both groups, got {len(responders)} responders "
            f"and {len(non_responders)} non-responders"
        )
    result = mannwhitneyu(responders, non_responders, alternative="two-sided")
    pair_count = len(responders) * len(non_responders)
    return {
        "population": population,
        "responders_n": len(responders),
        "non_responders_n": len(non_responders),
        "responders_median": median(responders),
        "non_responders_median": median(non_responders),
        "median_difference": median(responders) - median(non_responders),
        # SciPy's U counts the (responder, non-responder) pairs where the responder is
        # higher, so 2U / pairs - 1 rescales it to -1..1, centred on "no difference".
        "rank_biserial": 2 * float(result.statistic) / pair_count - 1,
        "u_statistic": float(result.statistic),
        "p_value": float(result.pvalue),
    }


def values_by_timepoint(samples: list[CohortSample]) -> dict[str, dict[str, GroupValues]]:
    """Per-subject values for the primary analysis (mean over all timepoints), then for
    each timepoint on its own, keyed by an analysis label such as "day 0".

    The per-timepoint values show whether a difference is already there at baseline
    (day 0, before treatment could act), which is what predicting response needs.
    """
    analyses = {ALL_TIMEPOINTS: values_per_subject(samples)}
    for day in cohort_days(samples):
        analyses[f"day {day}"] = values_per_subject(samples, day)
    return analyses


def compare_by_timepoint(
    values: dict[str, dict[str, GroupValues]],
) -> dict[str, list[PopulationComparison]]:
    """Run compare_responders on each analysis from values_by_timepoint.

    Each analysis is corrected for its own five tests, not for all of them together.
    """
    return {label: compare_responders(groups) for label, groups in values.items()}


def significant_populations(comparisons: list[PopulationComparison]) -> list[str]:
    return [c.population for c in comparisons if c.significant]
