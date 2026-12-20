"""Tests for the Streamlit dashboard, run headless with Streamlit's AppTest.

Each test points the dashboard at a small fixture database through CELL_COUNTS_DB,
runs the page on one tab (only the open tab's content runs), and checks what it shows.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from analysis.loader import build_database
from dashboard.components import TAB_KEY, TABS
from tests.factories import cohort_rows, write_csv

APP = Path(__file__).resolve().parent.parent / "dashboard" / "app.py"
TAB_LABELS = [
    "Overview",
    "Part 2 · Cell frequencies",
    "Part 3 · Responders vs non-responders",
    "Part 4 · Baseline subset",
]


@pytest.fixture
def dashboard_db(tmp_path):
    db_path = tmp_path / "dashboard.db"
    build_database(write_csv(tmp_path / "dashboard.csv", cohort_rows()), db_path)
    return db_path


@pytest.fixture
def run_app(monkeypatch):
    """Return a function that runs the dashboard on a database, opened on a given tab."""

    def run(db_path: Path, tab: str = "overview") -> AppTest:
        monkeypatch.setenv("CELL_COUNTS_DB", str(db_path))
        app = AppTest.from_file(str(APP), default_timeout=60)
        app.query_params["tab"] = tab
        return app.run()

    return run


def metrics(app: AppTest) -> dict[str, str]:
    return {metric.label: metric.value for metric in app.metric}


# --- page -------------------------------------------------------------------------


@pytest.mark.parametrize("tab", ["overview", "part2", "part3", "part4"])
def test_every_tab_runs_without_errors(run_app, dashboard_db, tab):
    app = run_app(dashboard_db, tab)

    assert not app.exception
    # app.tabs also lists tabs nested inside a part, so check the main ones are all there.
    assert set(TAB_LABELS) <= {t.label for t in app.tabs}


def test_missing_database_explains_how_to_build_it(run_app, tmp_path):
    app = run_app(tmp_path / "missing.db")

    assert "Run `make pipeline` first" in app.error[0].value
    assert not app.tabs


def test_only_the_open_tab_runs(run_app, dashboard_db):
    overview = run_app(dashboard_db, "overview")
    subset = run_app(dashboard_db, "part4")

    assert "Cell populations" in metrics(overview)  # an overview-only tile
    assert "Cell populations" not in metrics(subset)


# --- overview -----------------------------------------------------------------------


def test_overview_shows_dataset_totals(run_app, dashboard_db):
    totals = metrics(run_app(dashboard_db))

    # cohort_rows(): 12 samples from 8 subjects in one project.
    assert totals == {"Samples": "12", "Subjects": "8", "Projects": "1", "Cell populations": "5"}


def test_overview_button_opens_its_part(run_app, dashboard_db):
    app = run_app(dashboard_db)

    app.button(key="open_part4").click().run()

    assert "Responder · 50.0%" in metrics(app)  # Part 4 content is now on screen


# --- cohort picker ------------------------------------------------------------------


def cohort_value(app: AppTest, tab: str, field: str) -> str:
    return app.selectbox(key=f"{tab}_cohort_{field}").value


def test_no_sidebar_is_shown(run_app, dashboard_db):
    app = run_app(dashboard_db, "part3")

    assert not app.sidebar.children


def test_picker_starts_on_the_assignment_cohort(run_app, dashboard_db):
    app = run_app(dashboard_db, "part3")

    picked = [cohort_value(app, "p3", f) for f in ("condition", "treatment", "sample_type")]
    assert picked == ["melanoma", "miraclib", "PBMC"]
    assert app.expander[0].label == "Change cohort"


def test_picker_only_offers_combinations_that_exist(run_app, dashboard_db):
    app = run_app(dashboard_db, "part3")

    app.selectbox(key="p3_cohort_condition").set_value("healthy").run()

    treatment = app.selectbox(key="p3_cohort_treatment")
    assert treatment.options == ["none"]  # healthy subjects received no treatment
    assert treatment.value == "none"


def test_reset_returns_to_the_assignment_cohort(run_app, dashboard_db):
    app = run_app(dashboard_db, "part3")
    app.selectbox(key="p3_cohort_condition").set_value("healthy").run()

    app.button(key="p3_cohort_reset").click().run()

    assert cohort_value(app, "p3", "condition") == "melanoma"
    assert cohort_value(app, "p3", "treatment") == "miraclib"


def test_parts_3_and_4_share_the_chosen_cohort(run_app, dashboard_db):
    app = run_app(dashboard_db, "part3")
    app.selectbox(key="p3_cohort_condition").set_value("carcinoma").run()

    app.session_state[TAB_KEY] = TABS["part4"]  # switch tabs, as a click would
    app.run()

    assert cohort_value(app, "p4", "condition") == "carcinoma"
    assert any("carcinoma patients" in md.value for md in app.markdown)


# --- Part 2 -------------------------------------------------------------------------


def test_frequency_table_lists_every_sample_and_population(run_app, dashboard_db):
    table = run_app(dashboard_db, "part2").dataframe[0].value

    assert len(table) == 12 * 5  # cohort_rows(): 12 samples x 5 populations
    assert list(table.columns)[:5] == ["sample", "total_count", "population", "count", "percentage"]


def test_frequency_filters_narrow_the_table(run_app, dashboard_db):
    app = run_app(dashboard_db, "part2")

    app.text_input(key="p2_search").input("r1_").run()
    app.multiselect(key="p2_populations").set_value(["b_cell"]).run()
    app.multiselect(key="p2_day").set_value([7]).run()

    table = app.dataframe[0].value
    assert list(table["sample"]) == ["r1_d7"]
    assert list(table["population"]) == ["b_cell"]


def test_filters_that_match_nothing_say_so(run_app, dashboard_db):
    app = run_app(dashboard_db, "part2")

    app.text_input(key="p2_search").input("no-such-sample").run()

    assert "No rows match these filters." in app.info[0].value


def test_distribution_can_be_split_by_a_field(run_app, dashboard_db):
    app = run_app(dashboard_db, "part2")

    app.radio(key="p2_split").set_value("condition").run()

    assert not app.exception


# --- Part 3 -------------------------------------------------------------------------


def test_response_tab_states_the_primary_result(run_app, dashboard_db):
    app = run_app(dashboard_db, "part3")

    # Two subjects per group can't reach significance, so the page says so.
    assert any("No population differs significantly" in info.value for info in app.info)


def test_response_tab_warns_when_a_cohort_cannot_be_compared(run_app, dashboard_db):
    app = run_app(dashboard_db, "part3")

    app.selectbox(key="p3_cohort_condition").set_value("healthy").run()

    assert any("can't be compared" in warning.value for warning in app.warning)
    assert not app.exception


def test_statistics_show_significance_as_words(run_app, dashboard_db):
    table = run_app(dashboard_db, "part3").dataframe[0].value

    assert set(table["significant"]) <= {"Yes", "No"}


# --- Part 4 -------------------------------------------------------------------------


def test_subset_tab_shows_counts_with_shares(run_app, dashboard_db):
    shown = metrics(run_app(dashboard_db, "part4"))

    # cohort_rows(): r1, r2, n1, n2 each have one day-0 sample in the cohort.
    assert shown["Samples"] == "4"
    assert shown["Responder · 50.0%"] == "2"
    assert shown["Non-responder · 50.0%"] == "2"


def test_subset_tab_follows_the_chosen_day(run_app, dashboard_db):
    app = run_app(dashboard_db, "part4")

    app.selectbox(key="p4_day").set_value(7).run()

    assert metrics(app)["Samples"] == "4"
    assert not any("Assignment" in md.value for md in app.markdown if "badge" in md.value)


@pytest.mark.parametrize(
    ("tab", "phrase"),
    [("part3", "Mann-Whitney U test"), ("part4", "Projects count samples")],
)
def test_parts_3_and_4_explain_their_method(run_app, dashboard_db, tab, phrase):
    app = run_app(dashboard_db, tab)

    method = next(e for e in app.expander if e.label == "Method and reasoning")
    assert phrase in method.markdown[0].value
