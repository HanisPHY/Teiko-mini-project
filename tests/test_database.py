"""Tests for reading the CSV file and building the SQLite database from it."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from analysis.db import connect, connect_existing
from analysis.loader import DataValidationError, build_database, read_csv_rows
from tests.factories import COLUMNS, make_row, write_csv


def query(db_path, sql, params=()):
    with closing(connect(db_path)) as conn:
        return conn.execute(sql, params).fetchall()


# --- read_csv_rows -------------------------------------------------------------


def test_read_csv_rows_returns_one_dict_per_data_row(csv_path):
    rows = read_csv_rows(csv_path)

    assert len(rows) == 3
    assert rows[0]["sample"] == "s1"


def test_read_csv_rows_names_missing_columns(tmp_path):
    columns = [c for c in COLUMNS if c not in ("response", "nk_cell")]
    path = write_csv(tmp_path / "partial.csv", [make_row()], columns=columns)

    with pytest.raises(DataValidationError, match="missing columns: response, nk_cell"):
        read_csv_rows(path)


def test_read_csv_rows_rejects_file_with_header_only(tmp_path):
    path = write_csv(tmp_path / "empty.csv", [])

    with pytest.raises(DataValidationError, match="no data rows"):
        read_csv_rows(path)


def test_read_csv_rows_rejects_completely_empty_file(tmp_path):
    path = tmp_path / "blank.csv"
    path.write_text("", encoding="utf-8")

    with pytest.raises(DataValidationError, match="missing columns"):
        read_csv_rows(path)


# --- build_database ------------------------------------------------------------


def test_build_database_returns_row_count_per_table(csv_path, db_path):
    row_counts = build_database(csv_path, db_path)

    assert row_counts == {
        "subjects": 2,
        "samples": 3,
        "cell_counts": 15,  # 3 samples x 5 populations
    }


def test_build_database_stores_counts_one_row_per_population(csv_path, db_path):
    build_database(csv_path, db_path)

    rows = query(
        db_path,
        "SELECT population, count FROM cell_counts WHERE sample_id = ? ORDER BY population",
        ("s2",),
    )
    assert rows == [
        ("b_cell", 150),
        ("cd4_t_cell", 300),
        ("cd8_t_cell", 200),
        ("monocyte", 500),
        ("nk_cell", 400),
    ]


def test_build_database_stores_healthy_response_as_null(csv_path, db_path):
    build_database(csv_path, db_path)

    rows = query(db_path, "SELECT response FROM subjects WHERE subject_id = ?", ("sbj001",))
    assert rows == [(None,)]


def test_build_database_links_samples_to_their_subject(csv_path, db_path):
    build_database(csv_path, db_path)

    rows = query(
        db_path,
        "SELECT sample_id FROM samples WHERE subject_id = ? ORDER BY time_from_treatment_start",
        ("sbj000",),
    )
    assert rows == [("s1",), ("s2",)]


def test_build_database_replaces_previous_contents(tmp_path, csv_path, db_path):
    build_database(csv_path, db_path)
    smaller_csv = write_csv(tmp_path / "smaller.csv", [make_row(sample="only")])

    row_counts = build_database(smaller_csv, db_path)

    assert row_counts["samples"] == 1
    assert query(db_path, "SELECT sample_id FROM samples") == [("only",)]


def test_build_database_keeps_previous_database_when_input_is_invalid(tmp_path, csv_path, db_path):
    build_database(csv_path, db_path)
    bad_csv = write_csv(tmp_path / "bad.csv", [make_row(b_cell="not a number")])

    with pytest.raises(DataValidationError):
        build_database(bad_csv, db_path)

    assert query(db_path, "SELECT COUNT(*) FROM samples") == [(3,)]
    assert not (tmp_path / "cell_counts.db.tmp").exists()


def test_build_database_creates_no_file_when_input_is_invalid(tmp_path, db_path):
    bad_csv = write_csv(tmp_path / "bad.csv", [make_row(sex="unknown")])

    with pytest.raises(DataValidationError):
        build_database(bad_csv, db_path)

    assert not db_path.exists()


def test_build_database_cleans_up_when_writing_fails_midway(
    tmp_path, csv_path, db_path, monkeypatch
):
    build_database(csv_path, db_path)

    def fail_during_insert(conn, data):
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr("analysis.loader.insert_trial_data", fail_during_insert)

    with pytest.raises(sqlite3.OperationalError):
        build_database(csv_path, db_path)

    assert query(db_path, "SELECT COUNT(*) FROM samples") == [(3,)]
    assert not (tmp_path / "cell_counts.db.tmp").exists()


def test_build_database_raises_when_csv_is_missing(tmp_path, db_path):
    with pytest.raises(FileNotFoundError):
        build_database(tmp_path / "nope.csv", db_path)


# --- connect -------------------------------------------------------------------


def test_connect_enforces_foreign_keys(csv_path, db_path):
    build_database(csv_path, db_path)

    with (
        closing(connect(db_path)) as conn,
        pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"),
    ):
        conn.execute(
            "INSERT INTO samples (sample_id, subject_id, sample_type, time_from_treatment_start)"
            " VALUES ('orphan', 'no_such_subject', 'PBMC', 0)"
        )


def test_connect_existing_accepts_a_relative_path(built_db, monkeypatch):
    monkeypatch.chdir(built_db.parent)

    with closing(connect_existing(Path(built_db.name))) as conn:
        assert conn.execute("SELECT COUNT(*) FROM samples").fetchone() == (3,)


def test_connect_existing_opens_read_only(built_db):
    with closing(connect_existing(built_db)) as conn, pytest.raises(sqlite3.OperationalError):
        conn.execute("DELETE FROM samples")
