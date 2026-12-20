"""Part 3 tab: do responders and non-responders differ in their cell populations?"""

from __future__ import annotations

from typing import NamedTuple

import streamlit as st

from analysis.cohorts import MELANOMA_MIRACLIB_PBMC, Cohort
from analysis.plots import analysis_display_name, response_boxplot
from analysis.response_stats import ALL_TIMEPOINTS, ALPHA, significant_populations
from analysis.sensitivity import summarize_settings
from dashboard.components import (
    cohort_badge,
    cohort_picker,
    number,
    records,
    selected_cohort,
    text,
    yes_no,
)
from dashboard.data import Database, ResponseResults, load_response_results

COMPARISON_COLUMNS = {
    "population": text("Population"),
    "responders_n": number("Responders (n)"),
    "non_responders_n": number("Non-responders (n)"),
    "responders_median": number("Responders median (%)", 2),
    "non_responders_median": number("Non-responders median (%)", 2),
    "median_difference": number("Difference (points)", 2),
    "rank_biserial": number("Effect size (rank-biserial)", 3),
    "u_statistic": number("U"),
    "p_value": number("p", 4),
    "q_value": number("q (BH)", 4),
    "significant": text(f"Significant (q < {ALPHA})"),
}
SENSITIVITY_COLUMNS = {
    "setting": text("Setting"),
    "lowest_q_population": text("Lowest-q population"),
    "p_value": number("p", 4),
    "q_value": number("q", 4),
    "significant_populations": text("Significant populations"),
}
HOW_TO_READ = """
- **Box plots.** Each box holds one value per subject: blue for responders, orange for
  non-responders. The line in the box is the median and the box spans the middle half
  of subjects. Boxes that sit at the same height mean the groups look alike.
- **Mean** averages each subject's three samples. It is the primary analysis;
  the single days are exploratory.
- **p and q.** p is the Mann-Whitney U test. q is p adjusted for testing five
  populations at once (Benjamini-Hochberg). A population counts as significant when
  q < 0.05. A non-significant result means no evidence of a difference was found.
- **Effect size** (rank-biserial, -1 to 1) shows how large a difference is: 0 means
  the groups overlap completely, 1 means every responder is higher.
- **Sensitivity** repeats the primary comparison with one method choice changed. If a
  setting disagrees with the primary result, the result depends on the method.
"""


METHOD = """
**One value per subject.** Response belongs to the subject: all three samples of a
subject carry the same response, so each subject counts once.

**Primary analysis: the mean of each subject's three timepoints.** Chosen before looking
at the results, for two reasons: averaging three measurements reduces the noise of any
single measurement, and one question gets one test, so there is no choice to make
afterwards between days that may disagree.

**Each day on its own** (day 0, 7, 14) is a secondary analysis. A predictor of response
has to work at baseline (day 0), before treatment can change the immune profile. Each
day is corrected only for its own five tests, not for all fifteen, so these results are
exploratory.

**Mann-Whitney U test, two-sided**, per population. It compares the two groups without
assuming the percentages are normally distributed.

**Benjamini-Hochberg correction** across the five populations. Testing five populations
at 0.05 would give about a 23% chance of at least one false positive. A population is
significant when its adjusted q-value is below 0.05.

**Effect size.** The median difference (percentage points) and the rank-biserial
correlation show how large a difference is. A non-significant result only means no
evidence of a difference was found; the effect size shows whether the difference is small.

**Sensitivity analyses** repeat the primary comparison with one choice changed at a
time: samples treated as independent (no per-subject step), the subject median instead
of the mean, Holm or Bonferroni instead of Benjamini-Hochberg, and a Welch t-test
instead of Mann-Whitney. A setting that disagrees is reported, not adopted: the primary
analysis was fixed before the results were seen, and switching to whichever setting
gives significance would be selective reporting.
"""


class Verdict(NamedTuple):
    significant: bool
    headline: str
    caveat: str | None  # set when a sensitivity setting disagrees with the primary result


def describe_result(results: ResponseResults) -> Verdict:
    """The primary result in one sentence, plus any sensitivity setting that disagrees."""
    primary = results.analyses[ALL_TIMEPOINTS]
    found = significant_populations(primary)
    if found:
        headline = f"Significant in the primary analysis (q < {ALPHA}): {', '.join(found)}."
    else:
        closest = min(primary, key=lambda row: row.q_value)
        headline = (
            f"No population differs significantly (all q ≥ {ALPHA}). "
            f"Closest: {closest.population}, q = {closest.q_value:.3f}."
        )
    disagreeing = [
        f"{row.setting} ({row.significant_populations})"
        for row in summarize_settings(results.sensitivity)
        if (row.significant_populations != "none") != bool(found)
    ]
    caveat = (
        "The result depends on the method. Settings that disagree: " + "; ".join(disagreeing) + "."
        if disagreeing
        else None
    )
    return Verdict(bool(found), headline, caveat)


def show(db: Database, cohorts: list[Cohort]) -> None:
    st.subheader("Do responders and non-responders differ?")
    cohort = selected_cohort(cohorts)
    cohort_badge(cohort, cohort == MELANOMA_MIRACLIB_PBMC)
    cohort_picker("p3", cohorts)
    try:
        results = load_response_results(db, cohort)
    except ValueError as error:
        st.warning(
            f"This cohort can't be compared: {error}. "
            "Change the cohort to one with both responders and non-responders."
        )
        return

    verdict = describe_result(results)
    (st.success if verdict.significant else st.info)(verdict.headline)
    if verdict.caveat:
        st.warning(verdict.caveat)
    reading, method = st.columns(2)
    with reading.expander("How to read this"):
        st.markdown(HOW_TO_READ)
    with method.expander("Method and reasoning"):
        st.markdown(METHOD)

    plots, statistics, sensitivity = st.tabs(["Box plots", "Statistics", "Sensitivity"])
    with plots:
        st.plotly_chart(
            response_boxplot(
                results.values, results.analyses, title="Relative frequency by timepoint"
            ),
            theme=None,  # keep the figure's own colorblind-safe colors
            key="p3_boxplot",
        )
    with statistics:
        _show_statistics(results)
    with sensitivity:
        _show_sensitivity(results)


def _show_statistics(results: ResponseResults) -> None:
    analysis = st.radio(
        "Analysis",
        list(results.analyses),
        format_func=lambda a: (
            analysis_display_name(a) + (" (primary)" if a == ALL_TIMEPOINTS else "")
        ),
        horizontal=True,
        key="p3_analysis",
    )
    st.dataframe(
        records(results.analyses[analysis], significant=yes_no),
        hide_index=True,
        column_config=COMPARISON_COLUMNS,
    )


def _show_sensitivity(results: ResponseResults) -> None:
    st.caption("The primary comparison repeated with one method choice changed at a time.")
    st.dataframe(
        records(summarize_settings(results.sensitivity)),
        hide_index=True,
        column_config=SENSITIVITY_COLUMNS,
    )
