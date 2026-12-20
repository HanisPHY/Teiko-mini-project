"""Fixtures shared across test modules: a small CSV and the database built from it."""

import pytest

from analysis.loader import build_database
from tests.factories import cohort_rows, two_subject_rows, write_csv


@pytest.fixture
def csv_path(tmp_path):
    return write_csv(tmp_path / "cell-count.csv", two_subject_rows())


@pytest.fixture
def db_path(tmp_path):
    return tmp_path / "cell_counts.db"


@pytest.fixture
def built_db(csv_path, db_path):
    """Path to a database loaded from two_subject_rows()."""
    build_database(csv_path, db_path)
    return db_path


@pytest.fixture
def cohort_db(tmp_path):
    """Path to a database loaded from cohort_rows()."""
    db_path = tmp_path / "cohort.db"
    build_database(write_csv(tmp_path / "cohort.csv", cohort_rows()), db_path)
    return db_path
