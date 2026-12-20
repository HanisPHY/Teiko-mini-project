"""Cohort definitions: which subjects and samples an analysis looks at.

Shared by Part 3 (responder comparison), Part 4 (baseline subset) and the dashboard,
so all of them describe the same patients with the same filter.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from analysis.db import load_sql


@dataclass(frozen=True)
class Cohort:
    condition: str
    treatment: str
    sample_type: str

    def describe(self) -> str:
        return f"{self.condition} patients on {self.treatment}, {self.sample_type} samples"

    def sql_params(self) -> dict[str, str]:
        """The named parameters the cohort queries in analysis/sql/ expect."""
        return {
            "condition": self.condition,
            "treatment": self.treatment,
            "sample_type": self.sample_type,
        }


MELANOMA_MIRACLIB_PBMC = Cohort(condition="melanoma", treatment="miraclib", sample_type="PBMC")


COHORT_FIELDS = ("condition", "treatment", "sample_type")  # in the order a user narrows them


def existing_cohorts(conn: sqlite3.Connection) -> list[Cohort]:
    """Every cohort that has at least one sample."""
    return [Cohort(*row) for row in conn.execute(load_sql("existing_cohorts"))]


def field_options(cohorts: list[Cohort], field: str, **chosen: str) -> list[str]:
    """The values `field` takes among the cohorts that match every field already chosen.

    field_options(cohorts, "treatment", condition="healthy") gives only the treatments
    healthy subjects actually received, so a picker can't offer an empty combination.
    """
    return sorted(
        {
            getattr(cohort, field)
            for cohort in cohorts
            if all(getattr(cohort, name) == value for name, value in chosen.items())
        }
    )


def sample_days(conn: sqlite3.Connection) -> list[int]:
    """Every timepoint (days from treatment start) that has samples."""
    query = "SELECT DISTINCT time_from_treatment_start FROM samples ORDER BY 1"
    return [row[0] for row in conn.execute(query)]
