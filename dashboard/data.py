"""Database reads for the dashboard, cached so changing a widget doesn't rerun queries.

Every loader takes the database path and its modification time. The time is part of
the cache key, so after `make pipeline` rebuilds the database the dashboard picks up
the new data instead of serving stale cached results.
"""

from __future__ import annotations

import os
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

from analysis.cohorts import Cohort, existing_cohorts, sample_days
from analysis.config import DB_PATH
from analysis.db import connect_existing
from analysis.frequencies import SampleFrequency, sample_frequencies
from analysis.response_stats import (
    GroupValues,
    PopulationComparison,
    compare_by_timepoint,
    load_cohort,
    values_by_timepoint,
)
from analysis.sensitivity import SensitivityResult, run_sensitivity
from analysis.subsets import SubsetCount, SubsetSample, subset_counts, subset_samples
from analysis.summary import DatasetSummary, dataset_summary


def database_path() -> Path:
    # CELL_COUNTS_DB lets the tests point the dashboard at a small fixture database.
    return Path(os.environ.get("CELL_COUNTS_DB") or DB_PATH)


@dataclass(frozen=True)
class Database:
    """Which database to read, and which version of it (its modification time)."""

    path: str
    version: float

    @classmethod
    def at(cls, path: Path) -> Database:
        return cls(str(path), path.stat().st_mtime)


@dataclass(frozen=True)
class ResponseResults:
    values: dict[str, dict[str, GroupValues]]  # per analysis, per population
    analyses: dict[str, list[PopulationComparison]]
    sensitivity: list[SensitivityResult]


@st.cache_data(show_spinner=False)
def load_summary(db: Database) -> DatasetSummary:
    with closing(connect_existing(Path(db.path))) as conn:
        return dataset_summary(conn)


@st.cache_data(show_spinner=False)
def load_cohorts(db: Database) -> tuple[list[Cohort], list[int]]:
    """Every cohort with samples, and every timepoint, for building pickers."""
    with closing(connect_existing(Path(db.path))) as conn:
        return existing_cohorts(conn), sample_days(conn)


@st.cache_data(show_spinner="Loading frequencies...")
def load_sample_frequencies(db: Database) -> list[SampleFrequency]:
    with closing(connect_existing(Path(db.path))) as conn:
        return sample_frequencies(conn)


@st.cache_data(show_spinner="Running statistics...")
def load_response_results(db: Database, cohort: Cohort) -> ResponseResults:
    """Raises ValueError when the cohort lacks responders or non-responders."""
    with closing(connect_existing(Path(db.path))) as conn:
        samples = load_cohort(conn, cohort)
    values = values_by_timepoint(samples)
    return ResponseResults(values, compare_by_timepoint(values), run_sensitivity(samples))


@st.cache_data(show_spinner=False)
def load_subset(
    db: Database, cohort: Cohort, day: int
) -> tuple[list[SubsetSample], list[SubsetCount]]:
    with closing(connect_existing(Path(db.path))) as conn:
        return subset_samples(conn, cohort, day), subset_counts(conn, cohort, day)
