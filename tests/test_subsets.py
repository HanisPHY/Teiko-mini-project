"""Tests for Part 4: the baseline subset and its breakdowns."""

from contextlib import closing

import pytest

from analysis.cohorts import MELANOMA_MIRACLIB_PBMC, Cohort
from analysis.db import connect_existing
from analysis.loader import build_database
from analysis.subsets import BREAKDOWNS, subset_counts, subset_samples
from tests.factories import make_row, write_csv


def subset_rows():
    """Five baseline melanoma/miraclib/PBMC samples from four subjects, plus one row for
    each way a sample can fall outside the subset.

    In the subset (day 0):
      a  prj1  yes  F   two baseline samples (a1, a2)
      b  prj1  no   M
      c  prj2  yes  M
      d  prj2  -    F   no response recorded
    """
    in_subset = [
        make_row(subject="a", project="prj1", response="yes", sex="F", sample="a1"),
        make_row(subject="a", project="prj1", response="yes", sex="F", sample="a2"),
        make_row(subject="b", project="prj1", response="no", sex="M", sample="b1"),
        make_row(subject="c", project="prj2", response="yes", sex="M", sample="c1"),
        make_row(subject="d", project="prj2", response="", sex="F", sample="d1"),
    ]
    outside = [
        make_row(
            subject="a",
            project="prj1",
            response="yes",
            sex="F",
            sample="a_day7",
            time_from_treatment_start="7",
        ),
        make_row(subject="x1", condition="carcinoma", sample="x1"),
        make_row(subject="x2", treatment="phauximab", sample="x2"),
        make_row(subject="x3", sample_type="WB", sample="x3"),
    ]
    return in_subset + outside


@pytest.fixture
def subset_db(tmp_path):
    db_path = tmp_path / "subset.db"
    build_database(write_csv(tmp_path / "subset.csv", subset_rows()), db_path)
    return db_path


def samples_in(db_path, cohort=MELANOMA_MIRACLIB_PBMC, day=0):
    with closing(connect_existing(db_path)) as conn:
        return subset_samples(conn, cohort, day)


def counts_in(db_path, cohort=MELANOMA_MIRACLIB_PBMC, day=0):
    with closing(connect_existing(db_path)) as conn:
        return {(c.breakdown, c.category): c for c in subset_counts(conn, cohort, day)}


# --- subset_samples ------------------------------------------------------------


def test_subset_keeps_only_matching_samples_at_the_requested_day(subset_db):
    # Excluded: a's day 7 sample, and the carcinoma, phauximab and WB subjects.
    assert [s.sample_id for s in samples_in(subset_db)] == ["a1", "a2", "b1", "c1", "d1"]


def test_subset_rows_carry_the_subject_fields(subset_db):
    first = samples_in(subset_db)[0]

    assert (first.subject_id, first.project_id, first.response, first.sex) == (
        "a",
        "prj1",
        "yes",
        "F",
    )


def test_missing_response_comes_back_as_none(subset_db):
    d1 = {s.sample_id: s for s in samples_in(subset_db)}["d1"]

    assert d1.response is None


def test_other_days_and_cohorts_can_be_asked_for(subset_db):
    assert [s.sample_id for s in samples_in(subset_db, day=7)] == ["a_day7"]
    wb = Cohort(condition="melanoma", treatment="miraclib", sample_type="WB")
    assert [s.sample_id for s in samples_in(subset_db, cohort=wb)] == ["x3"]


def test_empty_subset_gives_no_samples_and_no_counts(subset_db):
    assert samples_in(subset_db, day=99) == []
    assert counts_in(subset_db, day=99) == {}


# --- subset_counts -------------------------------------------------------------


def test_projects_count_samples(subset_db):
    counts = counts_in(subset_db)

    # prj1 has subject a's two baseline samples plus b's.
    assert counts[("project", "prj1")].count == 3
    assert counts[("project", "prj2")].count == 2
    assert counts[("project", "prj1")].unit == "samples"


def test_responses_count_subjects_not_samples(subset_db):
    counts = counts_in(subset_db)

    # Subject a has two baseline samples but is one responder.
    assert counts[("response", "yes")].count == 2  # a and c
    assert counts[("response", "no")].count == 1  # b
    assert counts[("response", "yes")].unit == "subjects"


def test_missing_response_is_counted_as_unknown(subset_db):
    assert counts_in(subset_db)[("response", "unknown")].count == 1  # d


def test_sexes_count_subjects(subset_db):
    counts = counts_in(subset_db)

    assert counts[("sex", "F")].count == 2  # a and d, though a has two samples
    assert counts[("sex", "M")].count == 2  # b and c


def test_breakdowns_add_up_to_the_whole_subset(subset_db):
    samples = samples_in(subset_db)
    counts = counts_in(subset_db).values()
    subject_total = len({s.subject_id for s in samples})

    def total(breakdown):
        return sum(c.count for c in counts if c.breakdown == breakdown)

    assert total("project") == len(samples)
    assert total("response") == subject_total
    assert total("sex") == subject_total


def test_counts_are_ordered_by_breakdown_then_category(subset_db):
    with closing(connect_existing(subset_db)) as conn:
        counts = subset_counts(conn, MELANOMA_MIRACLIB_PBMC)

    keys = [(BREAKDOWNS.index(c.breakdown), c.category) for c in counts]
    assert keys == sorted(keys)
    assert [c.breakdown for c in counts][0] == "project"
