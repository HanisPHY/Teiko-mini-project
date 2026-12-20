"""Validate cell-count.csv and load it into a fresh SQLite database.

The CSV has one row per sample, with the subject's fields repeated on each row.
Parsing splits each row into a Subject and a Sample and checks that the
repeated subject fields agree, so the database can store each fact once.
"""

from __future__ import annotations

import csv
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from analysis.config import CELL_POPULATIONS
from analysis.db import connect, count_rows, create_schema

SUBJECT_COLUMNS = ("project", "subject", "condition", "age", "sex", "treatment", "response")
SAMPLE_COLUMNS = ("sample", "sample_type", "time_from_treatment_start")
REQUIRED_COLUMNS = SUBJECT_COLUMNS + SAMPLE_COLUMNS + CELL_POPULATIONS

# These repeat the CHECK constraints in schema.sql. Checking in Python too means a bad
# value is reported with its CSV line number, not as a bare SQLite IntegrityError.
VALID_SEXES = frozenset({"M", "F"})
VALID_RESPONSES = frozenset({"yes", "no"})

FIRST_DATA_LINE = 2  # line 1 of the CSV is the header


class DataValidationError(Exception):
    """The input CSV is malformed or contradicts itself."""


@dataclass(frozen=True)
class Subject:
    subject_id: str
    project_id: str
    condition: str
    age: int | None
    sex: str | None
    treatment: str
    response: str | None  # None where response doesn't apply, e.g. healthy controls


@dataclass(frozen=True)
class Sample:
    sample_id: str
    subject_id: str
    sample_type: str
    time_from_treatment_start: int
    cell_counts: dict[str, int]  # population -> count


@dataclass
class TrialData:
    subjects: dict[str, Subject]
    samples: dict[str, Sample]


# --- Reading -----------------------------------------------------------------


def read_csv_rows(csv_path: Path) -> list[dict[str, str]]:
    with open(csv_path, newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        _check_columns(reader.fieldnames or [], csv_path)
        rows = list(reader)
    if not rows:
        raise DataValidationError(f"{csv_path.name} has a header but no data rows")
    return rows


def _check_columns(fieldnames: list[str], csv_path: Path) -> None:
    missing = [column for column in REQUIRED_COLUMNS if column not in fieldnames]
    if missing:
        raise DataValidationError(f"{csv_path.name} is missing columns: {', '.join(missing)}")


# --- Parsing -----------------------------------------------------------------
# The field helpers raise ValueError naming only the column. parse_rows adds the
# line number, because only it knows which line is being read.


def _optional_text(row: dict[str, str], column: str) -> str | None:
    # A short CSV row gives None for its missing trailing fields, so handle that as blank.
    return (row[column] or "").strip() or None


def _required_text(row: dict[str, str], column: str) -> str:
    value = _optional_text(row, column)
    if value is None:
        raise ValueError(f"column '{column}' is empty")
    return value


def _to_int(text: str, column: str) -> int:
    try:
        return int(text)
    except ValueError:
        raise ValueError(f"column '{column}' must be a whole number, got {text!r}") from None


def _required_non_negative_int(row: dict[str, str], column: str) -> int:
    value = _to_int(_required_text(row, column), column)
    if value < 0:
        raise ValueError(f"column '{column}' must not be negative, got {value}")
    return value


def _optional_choice(row: dict[str, str], column: str, allowed: frozenset[str]) -> str | None:
    value = _optional_text(row, column)
    if value is not None and value not in allowed:
        raise ValueError(f"column '{column}' must be one of {sorted(allowed)}, got {value!r}")
    return value


def parse_subject(row: dict[str, str]) -> Subject:
    age_text = _optional_text(row, "age")
    return Subject(
        subject_id=_required_text(row, "subject"),
        project_id=_required_text(row, "project"),
        condition=_required_text(row, "condition"),
        age=_to_int(age_text, "age") if age_text is not None else None,
        sex=_optional_choice(row, "sex", VALID_SEXES),
        treatment=_required_text(row, "treatment"),
        response=_optional_choice(row, "response", VALID_RESPONSES),
    )


def parse_sample(row: dict[str, str]) -> Sample:
    return Sample(
        sample_id=_required_text(row, "sample"),
        subject_id=_required_text(row, "subject"),
        sample_type=_required_text(row, "sample_type"),
        time_from_treatment_start=_to_int(
            _required_text(row, "time_from_treatment_start"), "time_from_treatment_start"
        ),
        cell_counts={
            population: _required_non_negative_int(row, population)
            for population in CELL_POPULATIONS
        },
    )


def parse_rows(rows: list[dict[str, str]]) -> TrialData:
    data = TrialData(subjects={}, samples={})
    for line_no, row in enumerate(rows, start=FIRST_DATA_LINE):
        try:
            subject = parse_subject(row)
            sample = parse_sample(row)
        except ValueError as error:
            raise DataValidationError(f"line {line_no}: {error}") from None
        _add_subject(data, subject, line_no)
        _add_sample(data, sample, line_no)
    return data


def _add_subject(data: TrialData, subject: Subject, line_no: int) -> None:
    known = data.subjects.setdefault(subject.subject_id, subject)
    if known != subject:
        raise DataValidationError(
            f"line {line_no}: subject {subject.subject_id} has different subject fields "
            f"({', '.join(SUBJECT_COLUMNS)}) than on its earlier rows"
        )


def _add_sample(data: TrialData, sample: Sample, line_no: int) -> None:
    if sample.sample_id in data.samples:
        raise DataValidationError(f"line {line_no}: sample {sample.sample_id} appears twice")
    data.samples[sample.sample_id] = sample


# --- Writing -----------------------------------------------------------------


def insert_trial_data(conn: sqlite3.Connection, data: TrialData) -> None:
    with conn:  # one transaction: all rows are written, or none are
        conn.executemany(
            "INSERT INTO subjects"
            " (subject_id, project_id, condition, age, sex, treatment, response)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (s.subject_id, s.project_id, s.condition, s.age, s.sex, s.treatment, s.response)
                for s in data.subjects.values()
            ],
        )
        conn.executemany(
            "INSERT INTO samples"
            " (sample_id, subject_id, sample_type, time_from_treatment_start)"
            " VALUES (?, ?, ?, ?)",
            [
                (s.sample_id, s.subject_id, s.sample_type, s.time_from_treatment_start)
                for s in data.samples.values()
            ],
        )
        conn.executemany(
            "INSERT INTO cell_counts (sample_id, population, count) VALUES (?, ?, ?)",
            [
                (sample.sample_id, population, count)
                for sample in data.samples.values()
                for population, count in sample.cell_counts.items()
            ],
        )


def build_database(csv_path: Path, db_path: Path) -> dict[str, int]:
    """Rebuild db_path from csv_path and return the row count of each table."""
    # Validate the whole file before touching disk, so bad input never replaces a good database.
    data = parse_rows(read_csv_rows(csv_path))

    # Build next to the target and swap it in only once it is complete. A run that
    # fails partway leaves the previous database as it was, not half-built.
    temp_path = db_path.with_name(db_path.name + ".tmp")
    temp_path.unlink(missing_ok=True)
    try:
        with closing(connect(temp_path)) as conn:
            create_schema(conn)
            insert_trial_data(conn, data)
            row_counts = count_rows(conn)
        temp_path.replace(db_path)
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise
    return row_counts
