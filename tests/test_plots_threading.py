"""Regression test: figures must not break while another thread is importing pandas.

Plotly reads pandas straight from sys.modules without waiting for it to finish
importing. In the dashboard, browser sessions run in parallel threads, so one session
importing pandas for the first time while another builds a figure used to crash with
"partially initialized module 'pandas' has no attribute 'Series'".

It runs in a fresh interpreter because this test process has usually imported pandas
already, and the bug needs pandas to be imported for the first time during the test.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SCRIPT = """
import sys, threading
sys.path.insert(0, sys.argv[1])

from analysis.plots import composition_chart   # what the dashboard imports first

errors, pandas_ready = [], threading.Event()

def import_pandas():                 # like a session drawing its first table
    import pandas  # noqa: F401
    pandas_ready.set()

def draw_figures():                  # like another session drawing a chart meanwhile
    while not pandas_ready.is_set():
        try:
            composition_chart({"b_cell": 10.0, "nk_cell": 90.0})
        except AttributeError as error:
            errors.append(str(error))
            return

threads = [threading.Thread(target=draw_figures), threading.Thread(target=import_pandas)]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
print(errors[0] if errors else "no error")
"""


def test_figures_survive_pandas_being_imported_in_another_thread():
    result = subprocess.run(
        [sys.executable, "-c", SCRIPT, str(ROOT)],
        capture_output=True,
        text=True,
        timeout=120,
        check=True,
    )

    assert result.stdout.strip() == "no error"
