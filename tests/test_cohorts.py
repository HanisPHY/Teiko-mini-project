"""Tests for cohort lookups: which cohorts exist, and the dependent picker options."""

from contextlib import closing

from analysis.cohorts import (
    MELANOMA_MIRACLIB_PBMC,
    Cohort,
    existing_cohorts,
    field_options,
    sample_days,
)
from analysis.db import connect_existing

COHORTS = [
    Cohort("carcinoma", "miraclib", "PBMC"),
    Cohort("healthy", "none", "PBMC"),
    Cohort("melanoma", "miraclib", "PBMC"),
    Cohort("melanoma", "miraclib", "WB"),
    Cohort("melanoma", "phauximab", "PBMC"),
]


def test_existing_cohorts_lists_each_combination_with_samples_once(cohort_db):
    with closing(connect_existing(cohort_db)) as conn:
        cohorts = existing_cohorts(conn)

    # cohort_rows(): the melanoma/miraclib/PBMC cohort plus one subject for each way
    # of falling outside it.
    assert cohorts == sorted(COHORTS, key=lambda c: (c.condition, c.treatment, c.sample_type))


def test_sample_days_lists_every_timepoint(cohort_db):
    with closing(connect_existing(cohort_db)) as conn:
        assert sample_days(conn) == [0, 7]


def test_field_options_without_choices_lists_every_value():
    assert field_options(COHORTS, "condition") == ["carcinoma", "healthy", "melanoma"]


def test_field_options_only_offers_values_that_exist_with_earlier_choices():
    assert field_options(COHORTS, "treatment", condition="healthy") == ["none"]
    assert field_options(COHORTS, "treatment", condition="melanoma") == ["miraclib", "phauximab"]
    assert field_options(COHORTS, "sample_type", condition="melanoma", treatment="phauximab") == [
        "PBMC"
    ]


def test_sql_params_name_every_cohort_field():
    assert MELANOMA_MIRACLIB_PBMC.sql_params() == {
        "condition": "melanoma",
        "treatment": "miraclib",
        "sample_type": "PBMC",
    }
