"""Tests for turning CSV rows into validated Subject and Sample records."""

import pytest

from analysis.loader import DataValidationError, parse_rows, parse_sample, parse_subject
from tests.factories import make_row

# --- parse_subject -------------------------------------------------------------


def test_parse_subject_reads_every_field():
    subject = parse_subject(make_row())

    assert subject.subject_id == "sbj000"
    assert subject.project_id == "prj1"
    assert subject.condition == "melanoma"
    assert subject.age == 57
    assert subject.sex == "M"
    assert subject.treatment == "miraclib"
    assert subject.response == "no"


def test_parse_subject_stores_blank_response_as_none():
    subject = parse_subject(make_row(condition="healthy", treatment="none", response=""))

    assert subject.response is None


def test_parse_subject_stores_blank_age_as_none():
    assert parse_subject(make_row(age="")).age is None


def test_parse_subject_strips_surrounding_whitespace():
    subject = parse_subject(make_row(subject="  sbj000 ", response=" yes "))

    assert subject.subject_id == "sbj000"
    assert subject.response == "yes"


@pytest.mark.parametrize(
    ("column", "value", "message"),
    [
        ("sex", "X", "column 'sex' must be one of"),
        ("response", "maybe", "column 'response' must be one of"),
        ("age", "fifty", "column 'age' must be a whole number"),
        ("condition", "", "column 'condition' is empty"),
    ],
)
def test_parse_subject_rejects_invalid_values(column, value, message):
    with pytest.raises(ValueError, match=message):
        parse_subject(make_row(**{column: value}))


# --- parse_sample --------------------------------------------------------------


def test_parse_sample_reads_fields_and_counts_per_population():
    sample = parse_sample(make_row())

    assert sample.sample_id == "sample00000"
    assert sample.subject_id == "sbj000"
    assert sample.sample_type == "PBMC"
    assert sample.time_from_treatment_start == 0
    assert sample.cell_counts == {
        "b_cell": 100,
        "cd8_t_cell": 200,
        "cd4_t_cell": 300,
        "nk_cell": 400,
        "monocyte": 500,
    }


def test_parse_sample_accepts_zero_count():
    assert parse_sample(make_row(nk_cell="0")).cell_counts["nk_cell"] == 0


@pytest.mark.parametrize(
    ("column", "value", "message"),
    [
        ("b_cell", "12.5", "column 'b_cell' must be a whole number"),
        ("monocyte", "-1", "column 'monocyte' must not be negative"),
        ("cd4_t_cell", "", "column 'cd4_t_cell' is empty"),
        ("time_from_treatment_start", "day 7", "column 'time_from_treatment_start' must be"),
        ("sample", "", "column 'sample' is empty"),
    ],
)
def test_parse_sample_rejects_invalid_values(column, value, message):
    with pytest.raises(ValueError, match=message):
        parse_sample(make_row(**{column: value}))


def test_parse_sample_treats_missing_trailing_field_as_empty():
    # csv.DictReader gives None, not "", for fields missing from a short row.
    with pytest.raises(ValueError, match="column 'monocyte' is empty"):
        parse_sample(make_row(monocyte=None))


# --- parse_rows ----------------------------------------------------------------


def test_parse_rows_stores_a_repeated_subject_once():
    data = parse_rows([make_row(sample="s1"), make_row(sample="s2")])

    assert list(data.subjects) == ["sbj000"]
    assert list(data.samples) == ["s1", "s2"]


def test_parse_rows_reports_csv_line_number_of_bad_row():
    rows = [make_row(sample="s1"), make_row(sample="s2", b_cell="oops")]

    # Line 1 is the header, so the second data row is line 3.
    with pytest.raises(DataValidationError, match=r"^line 3: column 'b_cell'"):
        parse_rows(rows)


def test_parse_rows_rejects_subject_whose_fields_disagree_across_rows():
    rows = [make_row(sample="s1", age="57"), make_row(sample="s2", age="58")]

    with pytest.raises(DataValidationError, match="line 3: subject sbj000 has different"):
        parse_rows(rows)


def test_parse_rows_rejects_duplicate_sample_id():
    rows = [make_row(sample="s1"), make_row(sample="s1")]

    with pytest.raises(DataValidationError, match="line 3: sample s1 appears twice"):
        parse_rows(rows)
