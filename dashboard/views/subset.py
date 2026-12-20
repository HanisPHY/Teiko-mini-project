"""Part 4 tab: the samples of a cohort at one timepoint, and who they come from."""

from __future__ import annotations

import streamlit as st

from analysis.cohorts import MELANOMA_MIRACLIB_PBMC, Cohort
from analysis.labels import value_label
from analysis.reporting import csv_text
from analysis.subsets import BASELINE_DAY, BREAKDOWNS, SAMPLE_COLUMNS, SubsetCount
from dashboard.components import (
    cohort_badge,
    cohort_picker,
    records,
    selected_cohort,
    text,
)
from dashboard.data import Database, load_subset

BREAKDOWN_TITLES = {
    "project": "Samples per project",
    "response": "Subjects by response",
    "sex": "Subjects by sex",
}
METHOD = """
**One filter, two queries.** The filter (condition, treatment, sample type and day) is
written once, in `analysis/sql/subset.sql`. It is placed in a `WITH subset AS (...)`
common table expression in front of two queries: one lists every sample, the other
counts them with `GROUP BY`. Both read the same filter, so the sample list and the
counts always describe the same samples.

**What is counted.**
- **Projects count samples**, because the question asks for samples per project.
- **Responses and sexes count distinct subjects**, because they describe people. At one
  timepoint a subject usually has one sample, so the numbers come out the same, but
  counting subjects keeps them right if a subject ever had two.
- **A missing response or sex counts as Unknown**, not dropped, so each breakdown adds up
  to the whole subset.

**Groups with no samples don't appear.** `GROUP BY` only sees rows that exist, so a
project with no samples in the subset has no tile rather than a 0.
"""
SAMPLE_TABLE = {
    "sample_id": text("Sample"),
    "subject_id": text("Subject"),
    "project_id": text("Project"),
    "response": text("Response"),
    "sex": text("Sex"),
}


def show(db: Database, cohorts: list[Cohort], days: list[int]) -> None:
    st.subheader("Which samples, and who do they come from?")
    cohort = selected_cohort(cohorts)
    day = st.columns([1, 3])[0].selectbox(
        "Day (time from treatment start)",
        days,
        index=days.index(BASELINE_DAY) if BASELINE_DAY in days else 0,
        format_func=lambda d: f"Day {d}" + (" (baseline)" if d == BASELINE_DAY else ""),
        key="p4_day",
    )
    cohort_badge(cohort, cohort == MELANOMA_MIRACLIB_PBMC and day == BASELINE_DAY)
    cohort_picker("p4", cohorts)

    samples, counts = load_subset(db, cohort, day)
    if not samples:
        st.info("No samples match this cohort and day.")
        return

    totals = st.columns(2)
    totals[0].metric("Samples", f"{len(samples):,}", border=True)
    totals[1].metric("Subjects", f"{len({s.subject_id for s in samples}):,}", border=True)

    for column, breakdown in zip(st.columns(len(BREAKDOWNS)), BREAKDOWNS, strict=True):
        with column:
            _show_breakdown(breakdown, [c for c in counts if c.breakdown == breakdown])

    st.caption(
        "A project with no samples in this subset has no tile: for the assignment's subset, "
        "prj2 is missing because all its samples are whole blood (WB)."
    )
    with st.expander("Method and reasoning"):
        st.markdown(METHOD)
    _show_sample_list(samples)


def _show_breakdown(breakdown: str, counts: list[SubsetCount]) -> None:
    st.markdown(f"**{BREAKDOWN_TITLES[breakdown]}**")
    total = sum(c.count for c in counts)
    for count in counts:
        share = 100 * count.count / total
        st.metric(
            f"{value_label(breakdown, count.category)} · {share:.1f}%",
            f"{count.count:,}",
            border=True,
        )


def _show_sample_list(samples: list) -> None:
    with st.expander(f"All {len(samples):,} samples in this subset"):
        st.dataframe(
            records(
                samples,
                response=lambda v: value_label("response", v),
                sex=lambda v: value_label("sex", v),
            ),
            hide_index=True,
            column_config=SAMPLE_TABLE,
        )
        st.download_button(
            "Download as CSV",
            csv_text(SAMPLE_COLUMNS, samples),
            file_name="subset_samples.csv",
            mime="text/csv",
            on_click="ignore",
            key="p4_download",
        )
