"""Tests for Part 2: relative frequency of each population per sample."""

from contextlib import closing

import pytest

from analysis.config import CELL_POPULATIONS
from analysis.db import connect_existing
from analysis.frequencies import (
    FREQUENCY_COLUMNS,
    cell_frequencies,
    mean_composition,
    sample_frequencies,
)
from analysis.loader import build_database
from tests.factories import make_row, write_csv


def frequencies_from(db_path):
    with closing(connect_existing(db_path)) as conn:
        return cell_frequencies(conn)


def test_columns_match_the_required_output():
    assert FREQUENCY_COLUMNS == ("sample", "total_count", "population", "count", "percentage")


def test_one_row_per_sample_and_population(built_db):
    rows = frequencies_from(built_db)

    assert len(rows) == 3 * len(CELL_POPULATIONS)


def test_rows_are_ordered_by_sample_then_csv_population_order(built_db):
    rows = frequencies_from(built_db)

    assert [row.sample for row in rows[:5]] == ["s1"] * 5
    assert [row.population for row in rows[:5]] == list(CELL_POPULATIONS)
    assert [row.sample for row in rows[::5]] == ["s1", "s2", "s3"]


def test_total_count_is_the_sum_of_all_populations(built_db):
    # s1 uses the factory defaults: 100 + 200 + 300 + 400 + 500.
    s1_rows = [row for row in frequencies_from(built_db) if row.sample == "s1"]

    assert {row.total_count for row in s1_rows} == {1500}


def test_percentage_is_count_over_sample_total(built_db):
    rows = {(row.sample, row.population): row for row in frequencies_from(built_db)}

    assert rows[("s1", "b_cell")].percentage == pytest.approx(100 / 1500 * 100)
    # s2 has b_cell = 150, so its total is 1550.
    assert rows[("s2", "b_cell")].count == 150
    assert rows[("s2", "b_cell")].percentage == pytest.approx(150 / 1550 * 100)


def test_percentages_of_each_sample_add_up_to_100(built_db):
    totals = {}
    for row in frequencies_from(built_db):
        totals[row.sample] = totals.get(row.sample, 0) + row.percentage

    assert totals == pytest.approx({"s1": 100, "s2": 100, "s3": 100})


def test_sample_with_zero_cells_has_no_percentage(tmp_path, db_path):
    zero_counts = {population: "0" for population in CELL_POPULATIONS}
    build_database(write_csv(tmp_path / "zero.csv", [make_row(**zero_counts)]), db_path)

    rows = frequencies_from(db_path)

    assert {row.total_count for row in rows} == {0}
    assert {row.percentage for row in rows} == {None}


# --- sample_frequencies and mean_composition ----------------------------------------


def test_sample_frequencies_attach_subject_and_sample_fields(built_db):
    with closing(connect_existing(built_db)) as conn:
        rows = sample_frequencies(conn)

    first = rows[0]
    assert (first.sample, first.population) == ("s1", "b_cell")
    assert (first.subject_id, first.condition, first.treatment) == (
        "sbj000",
        "melanoma",
        "miraclib",
    )
    assert (first.sample_type, first.day, first.response, first.sex) == ("PBMC", 0, "no", "M")


def test_sample_frequencies_match_the_part_2_numbers(built_db):
    with closing(connect_existing(built_db)) as conn:
        plain = cell_frequencies(conn)
        detailed = sample_frequencies(conn)

    assert [(r.sample, r.population, r.percentage) for r in detailed] == [
        (r.sample, r.population, r.percentage) for r in plain
    ]


def test_mean_composition_averages_each_population_and_adds_up_to_100(built_db):
    with closing(connect_existing(built_db)) as conn:
        composition = mean_composition(cell_frequencies(conn))

    assert list(composition) == list(CELL_POPULATIONS)
    assert sum(composition.values()) == pytest.approx(100)
    # b_cell: s1 100/1500, s2 150/1550, s3 100/1500.
    expected = (100 / 1500 + 150 / 1550 + 100 / 1500) / 3 * 100
    assert composition["b_cell"] == pytest.approx(expected)


def test_mean_composition_skips_samples_without_cells(tmp_path, db_path):
    zero = {population: "0" for population in CELL_POPULATIONS}
    rows = [make_row(sample="empty", **zero), make_row(sample="full")]
    build_database(write_csv(tmp_path / "mixed.csv", rows), db_path)
    with closing(connect_existing(db_path)) as conn:
        composition = mean_composition(cell_frequencies(conn))

    assert composition["b_cell"] == pytest.approx(100 / 1500 * 100)  # only "full" counts
