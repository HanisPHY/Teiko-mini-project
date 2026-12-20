# Entry points for running the project, used by the grader in GitHub Codespaces.
#
#   make setup      create .venv and install every dependency
#   make pipeline   build cell_counts.db, then run Parts 2-4 into outputs/
#   make dashboard  serve the interactive dashboard on http://localhost:8501
#
# Extra targets: make test, make lint, make clean.

PYTHON ?= python3
VENV := .venv
PORT ?= 8501

# A virtual environment keeps its programs in Scripts/ on Windows and bin/ elsewhere.
# The .exe matters for the file check below: Windows runs `python` as python.exe,
# but a Make prerequisite has to name the file exactly.
ifeq ($(OS),Windows_NT)
  BIN := $(VENV)/Scripts
  EXE := .exe
else
  BIN := $(VENV)/bin
  EXE :=
endif
PY := $(BIN)/python$(EXE)

.PHONY: setup pipeline dashboard test lint clean

setup:
	@$(PYTHON) -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else f\"Python 3.12 or newer is required (the pinned SciPy needs it), found {sys.version.split()[0]}\")"
	$(PYTHON) -m venv $(VENV)
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -r requirements-dev.txt

pipeline: $(PY)
	$(PY) load_data.py
	$(PY) run_analysis.py

# Theme, headless mode and other settings live in .streamlit/config.toml.
dashboard: $(PY)
	$(PY) -m streamlit run dashboard/app.py --server.port $(PORT)

test: $(PY)
	$(PY) -m pytest

lint: $(PY)
	$(BIN)/ruff format --check .
	$(BIN)/ruff check .

clean:
	rm -rf $(VENV) outputs cell_counts.db .pytest_cache .ruff_cache .coverage

# Reached only when .venv is missing: point at the fix instead of a "No such file" error.
$(PY):
	@echo "No virtual environment found. Run 'make setup' first." >&2; exit 1
