"""Headline counts for the whole dataset, shown at the top of the dashboard."""

from __future__ import annotations

import sqlite3
from typing import NamedTuple

from analysis.db import load_sql


class DatasetSummary(NamedTuple):
    samples: int
    subjects: int
    projects: int
    populations: int


def dataset_summary(conn: sqlite3.Connection) -> DatasetSummary:
    return DatasetSummary(*conn.execute(load_sql("dataset_summary")).fetchone())
