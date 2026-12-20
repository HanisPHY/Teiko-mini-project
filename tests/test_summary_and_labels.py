"""Tests for the dataset summary and the on-screen labels."""

from contextlib import closing

from analysis.db import connect_existing
from analysis.labels import field_label, value_label
from analysis.summary import DatasetSummary, dataset_summary


def test_dataset_summary_counts_the_whole_database(built_db):
    with closing(connect_existing(built_db)) as conn:
        summary = dataset_summary(conn)

    # two_subject_rows(): 3 samples from 2 subjects in 2 projects.
    assert summary == DatasetSummary(samples=3, subjects=2, projects=2, populations=5)


def test_coded_values_read_as_words():
    assert value_label("response", "yes") == "Responder"
    assert value_label("response", "no") == "Non-responder"
    assert value_label("sex", "F") == "Female"


def test_missing_values_read_as_unknown():
    assert value_label("response", None) == "Unknown"
    assert value_label("sex", "unknown") == "Unknown"  # the SQL's COALESCE value


def test_other_values_pass_through_unchanged():
    assert value_label("project", "prj1") == "prj1"
    assert value_label("day", 7) == "7"


def test_field_labels_read_as_words():
    assert field_label("sample_type") == "Sample type"
    assert field_label("time_from_treatment_start") == "Time from treatment start"
