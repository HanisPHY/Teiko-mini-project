"""Part 4: the samples of a cohort at one timepoint, and who they come from.

Default question: melanoma PBMC samples at baseline (day 0) from patients treated with
miraclib, broken down by project, response and sex. The cohort and the day are
parameters, so the dashboard can ask the same questions of other subsets.
"""

from __future__ import annotations

import sqlite3
from typing import NamedTuple

from analysis.cohorts import Cohort
from analysis.db import load_sql

BASELINE_DAY = 0
BREAKDOWNS = ("project", "response", "sex")  # the order breakdowns are reported in


class SubsetSample(NamedTuple):
    sample_id: str
    subject_id: str
    project_id: str
    response: str | None  # None where response doesn't apply
    sex: str | None


class SubsetCount(NamedTuple):
    breakdown: str  # "project", "response" or "sex"
    category: str  # e.g. "prj1", "yes", "F"; "unknown" where the value is missing
    count: int
    unit: str  # "samples" or "subjects": what was counted


SAMPLE_COLUMNS = SubsetSample._fields
COUNT_COLUMNS = SubsetCount._fields


def subset_samples(
    conn: sqlite3.Connection, cohort: Cohort, day: int = BASELINE_DAY
) -> list[SubsetSample]:
    rows = conn.execute(_subset_query("subset_samples"), {**cohort.sql_params(), "day": day})
    return [SubsetSample(*row) for row in rows]


def subset_counts(
    conn: sqlite3.Connection, cohort: Cohort, day: int = BASELINE_DAY
) -> list[SubsetCount]:
    rows = conn.execute(_subset_query("subset_counts"), {**cohort.sql_params(), "day": day})
    counts = [SubsetCount(*row) for row in rows]
    return sorted(counts, key=lambda c: (BREAKDOWNS.index(c.breakdown), c.category))


def _subset_query(name: str) -> str:
    # subset.sql holds the filter; the named query reads FROM subset. Joining them here
    # means the filter exists once, and the sample list and the counts can't drift apart.
    return f"WITH subset AS (\n{load_sql('subset')}\n)\n{load_sql(name)}"
