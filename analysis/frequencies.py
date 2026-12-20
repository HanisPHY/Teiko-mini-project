"""Part 2: relative frequency of each cell population in each sample."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from statistics import mean
from typing import NamedTuple, Protocol

from analysis.config import CELL_POPULATIONS
from analysis.db import load_sql

# Listing populations in CSV column order, not alphabetically, makes each sample's rows
# read the same way as the source data.
_POPULATION_ORDER = {population: index for index, population in enumerate(CELL_POPULATIONS)}


class PopulationFrequency(NamedTuple):
    sample: str
    total_count: int
    population: str
    count: int
    percentage: float | None  # None when the sample's total count is 0


FREQUENCY_COLUMNS = PopulationFrequency._fields


class SampleFrequency(NamedTuple):
    """A PopulationFrequency row with its sample's subject and sample fields attached."""

    sample: str
    subject_id: str
    project_id: str
    condition: str
    treatment: str
    response: str | None
    sex: str | None
    sample_type: str
    day: int
    total_count: int
    population: str
    count: int
    percentage: float | None


class _HasPercentage(Protocol):
    sample: str
    population: str
    percentage: float | None


def cell_frequencies(conn: sqlite3.Connection) -> list[PopulationFrequency]:
    rows = [PopulationFrequency(*row) for row in conn.execute(load_sql("cell_frequencies"))]
    return _in_csv_order(rows)


def sample_frequencies(conn: sqlite3.Connection) -> list[SampleFrequency]:
    rows = [SampleFrequency(*row) for row in conn.execute(load_sql("sample_frequencies"))]
    return _in_csv_order(rows)


def mean_composition(rows: Iterable[_HasPercentage]) -> dict[str, float]:
    """Average percentage of each population across the given rows, in CSV order.

    Each sample's five percentages add up to 100, so when every population of each sample
    is included these averages do too: the composition of an average sample. Samples with
    no cells (no percentage) are skipped.
    """
    by_population: dict[str, list[float]] = {population: [] for population in CELL_POPULATIONS}
    for row in rows:
        if row.percentage is not None:
            by_population[row.population].append(row.percentage)
    return {population: mean(values) for population, values in by_population.items() if values}


def _in_csv_order(rows: list) -> list:
    return sorted(rows, key=lambda row: (row.sample, _POPULATION_ORDER[row.population]))
