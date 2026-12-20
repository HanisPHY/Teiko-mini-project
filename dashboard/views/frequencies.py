"""Part 2 tab: the relative frequency of each cell population in each sample."""

from __future__ import annotations

import streamlit as st

from analysis.config import CELL_POPULATIONS
from analysis.frequencies import FREQUENCY_COLUMNS, SampleFrequency
from analysis.labels import field_label
from analysis.plots import composition_chart, distribution_boxplot
from analysis.reporting import csv_text
from dashboard.components import number, records, text
from dashboard.data import Database, load_sample_frequencies

FILTER_FIELDS = ("condition", "treatment", "sample_type", "day")
SPLIT_FIELDS = (None, "condition", "treatment", "sample_type", "response", "sex")
TABLE_COLUMNS = {
    "sample": text("Sample"),
    "total_count": number("Total cells"),
    "population": text("Population"),
    "count": number("Count"),
    "percentage": number("Percentage (%)", 2),
    "condition": text("Condition"),
    "treatment": text("Treatment"),
    "sample_type": text("Sample type"),
    "day": number("Day"),
}


def show(db: Database) -> None:
    st.subheader("What share of each sample's cells is each population?")
    st.caption(
        "Total cells = the five populations added up; percentage = count / total x 100. "
        "The percentage is defined once, in the database view population_frequencies, "
        "and Parts 3 and 4 use the same definition."
    )
    rows = load_sample_frequencies(db)
    shown = _filtered(rows)
    if not shown:
        st.info("No rows match these filters.")
        return

    sample_count = len({r.sample for r in shown})
    st.caption(f"Showing {len(shown):,} of {len(rows):,} rows from {sample_count:,} samples.")

    distribution, composition = st.columns([3, 2], gap="large")
    with distribution:
        _show_distribution(shown)
    with composition:
        _show_one_sample(rows, shown)

    st.markdown("**The table**: one row per sample and population")
    st.dataframe(
        records(shown, fields=list(TABLE_COLUMNS)),
        hide_index=True,
        height=380,
        column_config=TABLE_COLUMNS,
    )
    st.download_button(
        "Download these rows as CSV",
        csv_text(FREQUENCY_COLUMNS, [_part2_columns(r) for r in shown]),
        file_name="cell_frequencies.csv",
        mime="text/csv",
        on_click="ignore",
        key="p2_download",
    )


def _filtered(rows: list[SampleFrequency]) -> list[SampleFrequency]:
    """Draw the filter widgets and return the rows that pass every filter.

    An empty multiselect means no filter on that field, so everything shows at first.
    """
    search_column, population_column = st.columns([1, 2])
    search = search_column.text_input("Sample ID contains", key="p2_search").strip().lower()
    populations = population_column.multiselect(
        "Populations", CELL_POPULATIONS, placeholder="All populations", key="p2_populations"
    )
    chosen = {}
    for column, field in zip(st.columns(len(FILTER_FIELDS)), FILTER_FIELDS, strict=True):
        values = sorted({getattr(r, field) for r in rows})
        chosen[field] = column.multiselect(
            field_label(field),
            values,
            placeholder="All",
            format_func=lambda v, f=field: f"Day {v}" if f == "day" else str(v),
            key=f"p2_{field}",
        )
    return [
        r
        for r in rows
        if search in r.sample.lower()
        and (not populations or r.population in populations)
        and all(not picked or getattr(r, field) in picked for field, picked in chosen.items())
    ]


def _show_distribution(shown: list[SampleFrequency]) -> None:
    st.markdown("**Across samples**: how each population's share varies")
    split_by = st.radio(
        "Split by",
        SPLIT_FIELDS,
        format_func=lambda f: "Nothing" if f is None else field_label(f),
        horizontal=True,
        key="p2_split",
    )
    st.plotly_chart(distribution_boxplot(shown, split_by), theme=None, key="p2_distribution")


def _show_one_sample(rows: list[SampleFrequency], shown: list[SampleFrequency]) -> None:
    st.markdown("**One sample**: its composition")
    sample_ids = list(dict.fromkeys(r.sample for r in shown))
    sample_id = st.selectbox("Sample", sample_ids, key="p2_sample")
    # All five populations, even if the population filter hides some, so the bar adds to 100%.
    sample_rows = [r for r in rows if r.sample == sample_id]
    first = sample_rows[0]
    st.plotly_chart(
        composition_chart(
            {r.population: r.percentage for r in sample_rows if r.percentage is not None},
            title=f"{first.condition}, {first.treatment}, {first.sample_type}, day {first.day}",
        ),
        theme=None,
        key="p2_composition",
    )
    st.caption(f"{first.total_count:,} cells in total, from subject {first.subject_id}.")


def _part2_columns(row: SampleFrequency) -> tuple[object, ...]:
    # The download keeps exactly the Part 2 columns, matching outputs/cell_frequencies.csv.
    return tuple(getattr(row, column) for column in FREQUENCY_COLUMNS)
