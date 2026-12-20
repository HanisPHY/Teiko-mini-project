"""Interactive dashboard for the Part 2-4 results.

Run with `make dashboard`, or `streamlit run dashboard/app.py` from the repository root,
after `make pipeline` has built cell_counts.db. Every number on the page is computed
from the database by the same functions run_analysis.py uses.
"""

import sys
from pathlib import Path

# `streamlit run dashboard/app.py` puts dashboard/ on the import path, not the
# repository root, so without this the analysis package couldn't be imported.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from datetime import datetime

import streamlit as st

from dashboard.components import TAB_KEY, TABS, start_on_requested_tab
from dashboard.data import Database, database_path, load_cohorts
from dashboard.views import frequencies, overview, responses, subset


def main() -> None:
    st.set_page_config(
        page_title="Loblaw Bio · Immune cell analysis",
        page_icon=":material/biotech:",
        layout="wide",
    )
    st.title("Immune cell populations in the miraclib trial")

    path = database_path()
    if not path.exists():
        st.error(f"No database at `{path}`. Run `make pipeline` first, then reload this page.")
        st.stop()
    db = Database.at(path)
    cohorts, days = load_cohorts(db)

    updated = datetime.fromtimestamp(db.version).strftime("%Y-%m-%d %H:%M")
    st.caption(f"Data: `{path.name}`, built {updated} by `make pipeline`.")

    start_on_requested_tab()
    # on_change="rerun" makes each tab report whether it is open, so only the open
    # tab's content runs: switching tabs stays fast, and so does the first page load.
    containers = st.tabs(list(TABS.values()), key=TAB_KEY, on_change="rerun")
    views = {
        "overview": lambda: overview.show(db),
        "part2": lambda: frequencies.show(db),
        "part3": lambda: responses.show(db, cohorts),
        "part4": lambda: subset.show(db, cohorts, days),
    }
    for slug, container in zip(TABS, containers, strict=True):
        if container.open:
            with container:
                views[slug]()


main()
