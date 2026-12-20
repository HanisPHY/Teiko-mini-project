"""Pieces every dashboard view shares: tab switching, the cohort picker, table formats."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence

import streamlit as st

from analysis.cohorts import COHORT_FIELDS, MELANOMA_MIRACLIB_PBMC, Cohort, field_options
from analysis.labels import field_label

# URL slug -> tab label. ?tab=part3 opens that tab, so the README can link to each part.
TABS = {
    "overview": "Overview",
    "part2": "Part 2 · Cell frequencies",
    "part3": "Part 3 · Responders vs non-responders",
    "part4": "Part 4 · Baseline subset",
}
TAB_KEY = "active_tab"


# --- tabs -------------------------------------------------------------------------


def start_on_requested_tab() -> None:
    """On a session's first run, open the tab named in the URL (?tab=...), if any."""
    if TAB_KEY not in st.session_state:
        st.session_state[TAB_KEY] = TABS.get(st.query_params.get("tab", ""), TABS["overview"])


def open_tab(slug: str) -> None:
    """Button callback: switch to another tab. Runs before the tabs are drawn again."""
    st.session_state[TAB_KEY] = TABS[slug]


def open_tab_button(slug: str, label: str) -> None:
    st.button(label, on_click=open_tab, args=(slug,), key=f"open_{slug}", type="tertiary")


# --- cohort picker ------------------------------------------------------------------
# Parts 3 and 4 share one chosen cohort. It lives in plain session state, not in the
# dropdowns: only the open tab's widgets exist on a given run, and Streamlit forgets the
# value of a widget that isn't drawn, so switching tabs would otherwise lose the choice.
# Each tab's dropdowns start from the stored cohort and write back to it when changed.

_COHORT_STATE = "cohort"


def _assignment_fields() -> dict[str, str]:
    return {field: getattr(MELANOMA_MIRACLIB_PBMC, field) for field in COHORT_FIELDS}


def reset_cohort() -> None:
    st.session_state[_COHORT_STATE] = _assignment_fields()


def selected_cohort(cohorts: list[Cohort]) -> Cohort:
    """The chosen cohort, starting on the assignment's. A value ruled out by a choice
    above it (say, a treatment the new condition never had) falls back to the first
    value that exists."""
    stored = st.session_state.setdefault(_COHORT_STATE, _assignment_fields())
    valid: dict[str, str] = {}
    for field in COHORT_FIELDS:
        options = field_options(cohorts, field, **valid)
        valid[field] = stored[field] if stored[field] in options else options[0]
    stored.update(valid)
    return Cohort(**valid)


def _store_choice(widget_key: str, field: str) -> None:
    st.session_state[_COHORT_STATE][field] = st.session_state[widget_key]


def cohort_picker(key: str, cohorts: list[Cohort]) -> None:
    """A collapsed "Change cohort" panel: condition, then treatment, then sample type,
    each listing only values that exist with the choices before it."""
    cohort = selected_cohort(cohorts)
    with st.expander("Change cohort"):
        st.caption("Parts 3 and 4 share this choice. Each list only offers values that exist.")
        chosen: dict[str, str] = {}
        for column, field in zip(st.columns(len(COHORT_FIELDS)), COHORT_FIELDS, strict=True):
            widget_key = f"{key}_cohort_{field}"
            st.session_state[widget_key] = getattr(cohort, field)
            column.selectbox(
                field_label(field),
                field_options(cohorts, field, **chosen),
                key=widget_key,
                on_change=_store_choice,
                args=(widget_key, field),
            )
            chosen[field] = getattr(cohort, field)
        st.button(
            "Reset to the assignment's cohort",
            on_click=reset_cohort,
            disabled=cohort == MELANOMA_MIRACLIB_PBMC,
            key=f"{key}_cohort_reset",
        )


def cohort_badge(cohort: Cohort, matches_assignment: bool) -> None:
    badge = ":blue-badge[Assignment's cohort]" if matches_assignment else ":orange-badge[Custom]"
    st.markdown(f"{badge} {cohort.describe()}")


# --- tables -------------------------------------------------------------------------


def number(label: str, decimals: int = 0) -> st.column_config.NumberColumn:
    # Whole numbers get thousands separators ("93,214"); decimals a fixed precision.
    return st.column_config.NumberColumn(
        label, format="localized" if decimals == 0 else f"%.{decimals}f"
    )


def text(label: str) -> st.column_config.TextColumn:
    return st.column_config.TextColumn(label)


def records(
    rows: Iterable,
    fields: Sequence[str] | None = None,
    **replace: Callable[[object], object],
) -> list[dict[str, object]]:
    """Rows as dicts for st.dataframe, keeping only `fields` (all fields if None).

    Each keyword maps a field to a function that rewrites its value for display,
    for example significant=yes_no.
    """
    result = []
    for row in rows:
        record = row._asdict()
        if fields is not None:
            record = {field: record[field] for field in fields}
        for field, rewrite in replace.items():
            record[field] = rewrite(record[field])
        result.append(record)
    return result


def yes_no(flag: bool) -> str:
    return "Yes" if flag else "No"
