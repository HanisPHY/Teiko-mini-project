"""Tests for the load_data.py entry point: exit codes and what it prints."""

from load_data import main
from tests.factories import make_row, two_subject_rows, write_csv


def test_main_builds_database_and_prints_summary(tmp_path, capsys):
    csv_path = write_csv(tmp_path / "cell-count.csv", two_subject_rows())
    db_path = tmp_path / "cell_counts.db"

    exit_code = main(csv_path, db_path)

    assert exit_code == 0
    assert db_path.exists()
    output = capsys.readouterr().out
    assert "Built cell_counts.db from cell-count.csv" in output
    assert "samples" in output


def test_main_reports_invalid_data_on_stderr_and_returns_1(tmp_path, capsys):
    csv_path = write_csv(tmp_path / "cell-count.csv", [make_row(age="old")])
    db_path = tmp_path / "cell_counts.db"

    exit_code = main(csv_path, db_path)

    assert exit_code == 1
    assert "error: line 2: column 'age'" in capsys.readouterr().err
    assert not db_path.exists()


def test_main_reports_missing_csv_and_returns_1(tmp_path, capsys):
    exit_code = main(tmp_path / "missing.csv", tmp_path / "cell_counts.db")

    assert exit_code == 1
    assert "missing.csv" in capsys.readouterr().err
