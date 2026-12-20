"""Builders for small, hand-sized CSV inputs used across the tests."""

from __future__ import annotations

import csv
from pathlib import Path

# One valid row, with columns in the same order as the real cell-count.csv.
VALID_ROW = {
    "project": "prj1",
    "subject": "sbj000",
    "condition": "melanoma",
    "age": "57",
    "sex": "M",
    "treatment": "miraclib",
    "response": "no",
    "sample": "sample00000",
    "sample_type": "PBMC",
    "time_from_treatment_start": "0",
    "b_cell": "100",
    "cd8_t_cell": "200",
    "cd4_t_cell": "300",
    "nk_cell": "400",
    "monocyte": "500",
}
COLUMNS = list(VALID_ROW)


def make_row(**overrides: str | None) -> dict[str, str | None]:
    return {**VALID_ROW, **overrides}


def write_csv(path: Path, rows: list[dict[str, str]], columns: list[str] = COLUMNS) -> Path:
    with open(path, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return path


def two_subject_rows() -> list[dict[str, str]]:
    """A treated subject with two timepoints plus a healthy control with no response."""
    return [
        make_row(sample="s1", time_from_treatment_start="0"),
        make_row(sample="s2", time_from_treatment_start="7", b_cell="150"),
        make_row(
            project="prj2",
            subject="sbj001",
            condition="healthy",
            treatment="none",
            response="",
            sample="s3",
        ),
    ]


def cohort_rows() -> list[dict[str, str]]:
    """Melanoma + miraclib + PBMC subjects in both response groups, two timepoints each,
    plus one subject for each way a row can fall outside that cohort.

    Responders have clearly more CD4 T cells (400+ vs ~300); every other count is equal.
    """
    rows = []
    for subject, response, cd4 in (
        ("r1", "yes", "400"),
        ("r2", "yes", "420"),
        ("n1", "no", "300"),
        ("n2", "no", "310"),
    ):
        for day in ("0", "7"):
            rows.append(
                make_row(
                    subject=subject,
                    response=response,
                    sample=f"{subject}_d{day}",
                    time_from_treatment_start=day,
                    cd4_t_cell=cd4,
                )
            )
    rows += [
        make_row(subject="h1", condition="healthy", treatment="none", response="", sample="h1"),
        make_row(subject="c1", condition="carcinoma", response="yes", sample="c1"),
        make_row(subject="p1", treatment="phauximab", response="yes", sample="p1"),
        make_row(subject="w1", sample_type="WB", response="yes", sample="w1"),
    ]
    return rows
