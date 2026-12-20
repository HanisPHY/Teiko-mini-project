"""Overview tab: the answer to each part at a glance, with a way into the details."""

from __future__ import annotations

import streamlit as st

from analysis.cohorts import MELANOMA_MIRACLIB_PBMC
from analysis.frequencies import mean_composition
from analysis.labels import value_label
from analysis.plots import composition_chart
from analysis.subsets import BASELINE_DAY, BREAKDOWNS, SubsetCount
from dashboard.components import open_tab_button
from dashboard.data import (
    Database,
    load_response_results,
    load_sample_frequencies,
    load_subset,
    load_summary,
)
from dashboard.views.responses import describe_result


def show(db: Database) -> None:
    summary = load_summary(db)
    for column, (label, value) in zip(
        st.columns(4),
        [
            ("Samples", summary.samples),
            ("Subjects", summary.subjects),
            ("Projects", summary.projects),
            ("Cell populations", summary.populations),
        ],
        strict=True,
    ):
        column.metric(label, f"{value:,}", border=True)

    part2, part3, part4 = st.columns(3, gap="medium")
    with part2, st.container(border=True, height="stretch"):
        _part2_card(db)
    with part3, st.container(border=True, height="stretch"):
        _part3_card(db)
    with part4, st.container(border=True, height="stretch"):
        _part4_card(db)
    st.caption(
        "Parts 3 and 4 here use the assignment's cohort: melanoma patients on miraclib, "
        "PBMC samples. Every number is computed live from the database."
    )


def _part2_card(db: Database) -> None:
    st.markdown("#### Part 2 · Cell frequencies")
    composition = mean_composition(load_sample_frequencies(db))
    largest = max(composition, key=composition.get)
    smallest = min(composition, key=composition.get)
    st.markdown(
        f"In an average sample, **{largest}** make up the largest share "
        f"({composition[largest]:.0f}%) and **{smallest}** the smallest "
        f"({composition[smallest]:.0f}%)."
    )
    st.plotly_chart(composition_chart(composition), theme=None, key="overview_bar")
    open_tab_button("part2", "Explore every sample →")


def _part3_card(db: Database) -> None:
    st.markdown("#### Part 3 · Responders vs non-responders")
    verdict = describe_result(load_response_results(db, MELANOMA_MIRACLIB_PBMC))
    (st.success if verdict.significant else st.info)(verdict.headline)
    if verdict.caveat:
        st.warning(verdict.caveat)
    open_tab_button("part3", "See the box plots and statistics →")


def _part4_card(db: Database) -> None:
    st.markdown("#### Part 4 · Baseline subset")
    samples, counts = load_subset(db, MELANOMA_MIRACLIB_PBMC, BASELINE_DAY)
    st.markdown(
        f"**{len(samples):,} samples** at baseline (day {BASELINE_DAY}), "
        f"from {len({s.subject_id for s in samples}):,} subjects."
    )
    for breakdown in BREAKDOWNS:
        st.markdown(_breakdown_line(breakdown, [c for c in counts if c.breakdown == breakdown]))
    open_tab_button("part4", "See the breakdowns →")


def _breakdown_line(breakdown: str, counts: list[SubsetCount]) -> str:
    parts = [f"{value_label(breakdown, c.category)} **{c.count:,}**" for c in counts]
    return "- " + " · ".join(parts)
