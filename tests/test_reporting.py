"""Tests for the shared CSV export and console table helpers."""

import csv

from analysis.reporting import format_cell, format_table, write_csv


def test_write_csv_writes_header_and_rows_and_creates_folder(tmp_path):
    path = write_csv(tmp_path / "new" / "out.csv", ("name", "value"), [("a", 1), ("b", 2.5)])

    with open(path, newline="", encoding="utf-8") as csv_file:
        assert list(csv.reader(csv_file)) == [["name", "value"], ["a", "1"], ["b", "2.5"]]


def test_write_csv_keeps_full_precision(tmp_path):
    path = write_csv(tmp_path / "out.csv", ("x",), [(1 / 3,)])

    assert str(1 / 3) in path.read_text(encoding="utf-8")


def test_format_cell_rounds_floats_and_marks_missing_values():
    assert format_cell(6.666666) == "6.67"
    assert format_cell(None) == "-"
    assert format_cell(1500) == "1500"
    assert format_cell("b_cell") == "b_cell"


def test_format_cell_keeps_significant_digits_for_values_below_one():
    assert format_cell(0.01334) == "0.013"
    assert format_cell(0.000412) == "0.00041"
    assert format_cell(-0.0441) == "-0.044"
    assert format_cell(0.0) == "0.00"


def test_format_table_aligns_text_left_and_numbers_right():
    table = format_table(("population", "count"), [("b_cell", 5), ("cd8_t_cell", 1500)])

    assert table.splitlines() == [
        "population  count",
        "----------  -----",
        "b_cell          5",
        "cd8_t_cell   1500",
    ]


def test_format_table_with_no_rows_prints_only_the_header():
    assert format_table(("a", "b"), []).splitlines() == ["a  b", "-  -"]
