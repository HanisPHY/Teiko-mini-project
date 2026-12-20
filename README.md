# Loblaw Bio: immune cell population analysis

Analysis of immune cell counts from a clinical trial, backed by a SQLite database.

## Running the project

Three `make` targets reproduce everything, in this order:

```bash
make setup       # create .venv and install the pinned dependencies (Python 3.12+)
make pipeline    # build cell_counts.db, then run Parts 2-4 and write outputs/
make dashboard   # serve the interactive dashboard at http://localhost:8501
```

**In GitHub Codespaces.** Open the repository in a codespace. [.devcontainer/devcontainer.json](.devcontainer/devcontainer.json) gives it Python 3.12, so the three commands above run as they are. When `make dashboard` starts, Codespaces forwards port 8501 and offers to open it in the browser; it is also listed in the **Ports** tab.

What each step does:

- `make setup` stops with a clear message if Python is older than 3.12 (the pinned SciPy needs it), then installs `requirements-dev.txt`, which includes the runtime `requirements.txt`.
- `make pipeline` runs [load_data.py](load_data.py), which rebuilds `cell_counts.db` from `cell-count.csv`, then [run_analysis.py](run_analysis.py), which opens the database read-only, prints a summary of each part and saves the full results in `outputs/`. No manual steps. If the CSV is invalid, loading stops with one line naming the CSV line and column, and any existing database is left unchanged.
- `make dashboard` serves the dashboard from the database the pipeline built. It needs `make pipeline` to have run first, and says so if it hasn't.

Without `make`, the same steps are:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt   # Windows: .venv\Scripts\pip
.venv/bin/python load_data.py
.venv/bin/python run_analysis.py
.venv/bin/python -m streamlit run dashboard/app.py
```

## Dashboard

**Link: [http://localhost:8501](http://localhost:8501)**, after `make dashboard` (in Codespaces, the forwarded address for port 8501). Each tab can also be opened directly: [Overview](http://localhost:8501/?tab=overview), [Part 2](http://localhost:8501/?tab=part2), [Part 3](http://localhost:8501/?tab=part3), [Part 4](http://localhost:8501/?tab=part4).

The dashboard ([dashboard/](dashboard/)) reads `cell_counts.db` and computes every number with the same functions as `run_analysis.py`, so it always matches the pipeline's output. Parts 3 and 4 have a **Method and reasoning** panel with the full method; [Analysis](#analysis) below summarises the conclusions.

- **Overview** (opens first). The size of the dataset and one card per part with its answer: the average sample's composition, the Part 3 conclusion with its caveat, and the Part 4 counts. Each card has a button that opens its part.
- **Part 2 · Cell frequencies.**
  - **Distribution:** box plots of each population's share across samples, which can be split by condition, treatment, sample type, response or sex.
  - **One sample:** pick any sample to see its composition.
  - **The table:** readable columns, filters for sample ID, population, condition, treatment, sample type and day, and a CSV download of the filtered rows (the Part 2 columns).
- **Part 3 · Responders vs non-responders.**
  - **The result:** stated in plain language, with a warning when a sensitivity setting disagrees, and a "How to read this" guide.
  - **Three sub-tabs:** box plots (day 0, 7, 14 and the per-subject mean), the statistics for each analysis, and the sensitivity analyses.
- **Part 4 · Baseline subset.** Sample and subject totals, and each breakdown (project, response, sex) as counts with their share of the subset, plus the full sample list with a download. The day can be changed.

**Changing the cohort.** Parts 3 and 4 open on the assignment's cohort (melanoma, miraclib, PBMC). A collapsed "Change cohort" panel at the top of each lets you pick another; the two parts share the choice. The dropdowns narrow each other: condition, then treatment, then sample type, each listing only values that exist with the choices above it, so an empty combination such as healthy subjects on miraclib can't be picked. "Reset to the assignment's cohort" goes back. A badge on each part says whether it shows the assignment's cohort or a custom one.

Only the open tab is computed, and results are cached until the database changes, so switching tabs is quick.

## Analysis

The conclusions in brief. The dashboard has the detail: every table and chart, and a **Method and reasoning** panel in Parts 3 and 4. `make pipeline` also writes every result to `outputs/`.

### Part 2: Relative frequency of each cell population

Each population's count is divided by its sample's total (the five populations added up), giving one row per sample and population: 52,500 rows from 10,500 samples. The percentage is defined once, as the `population_frequencies` view in [schema.sql](analysis/sql/schema.sql), and Parts 3 and 4 use the same definition. Output: `outputs/cell_frequencies.csv`.

### Part 3: Responders vs non-responders

Melanoma patients on miraclib, PBMC samples: 331 responders and 325 non-responders, each sampled on days 0, 7 and 14. Each subject's three timepoints are averaged into one value. The groups are compared per population with a Mann-Whitney U test, with Benjamini-Hochberg correction across the five populations (significant when q < 0.05). The comparison is also run for each day on its own and under five sensitivity settings.

**Conclusion: no cell population differs significantly between responders and non-responders.** CD4 T cells come closest (responders slightly higher; p = 0.012, q = 0.062), but they are a borderline signal:

- **The effect is small**: a 0.4 percentage-point shift in the median, rank-biserial 0.11.
- **It depends on the test.** Only a Welch t-test brings q below 0.05 (q = 0.023). Mann-Whitney stays the primary test because it was chosen before the results were seen.
- **No difference was found at baseline** (day 0: p = 0.80), so CD4 T cells can't predict response before treatment.

On this data, no population is a reliable baseline predictor of response to miraclib. CD4 T cells are worth following up in a larger study.

Outputs: `outputs/response_comparison.csv` (every statistic, overall and per day), `outputs/sensitivity.csv`, `outputs/response_boxplot.html`.

### Part 4: Baseline subset

Melanoma PBMC samples at baseline (day 0) from patients treated with miraclib: **656 samples from 656 subjects**.

| Breakdown | Counts |
|---|---|
| Samples per project | prj1 384, prj3 272 |
| Subjects by response | 331 responders, 325 non-responders |
| Subjects by sex | 312 female, 344 male |

prj2 has no samples in the subset: all of its samples are whole blood (WB). Projects count samples; response and sex count distinct subjects. Outputs: `outputs/baseline_samples.csv`, `outputs/baseline_counts.csv`.

## Development

```bash
make test             # pytest, including the dashboard (run headless with Streamlit's AppTest)
make lint             # ruff format check and lint, including a complexity limit
make clean            # remove .venv, outputs/ and the database
```

With the virtual environment active, `pytest --cov` adds a coverage report.

Code conventions are in [CODING_STANDARDS.md](CODING_STANDARDS.md).

## Repository layout

```
.
├── load_data.py              # entry point: builds cell_counts.db and reports the result
├── run_analysis.py           # entry point: runs the analysis, writes outputs/
├── Makefile                  # setup, pipeline, dashboard (plus test, lint, clean)
├── dashboard/                # Streamlit dashboard for Parts 2-4
│   ├── app.py                #   page setup and tabs (runs only the open tab)
│   ├── data.py               #   cached database reads
│   ├── components.py         #   shared pieces: tab switching, cohort picker, table formats
│   └── views/                #   one module per tab: overview, frequencies, responses, subset
├── analysis/                 # reusable logic, imported by the entry points
│   ├── config.py             #   file paths and the list of cell populations
│   ├── db.py                 #   connections, schema creation, SQL file loading
│   ├── loader.py             #   CSV reading, validation, and database writes
│   ├── cohorts.py            #   cohort definitions and lookups, shared by Parts 3-4 and the dashboard
│   ├── summary.py            #   headline counts for the whole dataset
│   ├── labels.py             #   on-screen words for field names and coded values
│   ├── frequencies.py        #   Part 2: relative frequency per sample
│   ├── response_stats.py     #   Part 3: responder vs non-responder statistics
│   ├── sensitivity.py        #   Part 3: the comparison repeated under other method choices
│   ├── multiple_testing.py   #   BH, Holm and Bonferroni corrections
│   ├── subsets.py            #   Part 4: baseline subset and its breakdowns
│   ├── plots.py              #   Plotly figures, shared with the dashboard
│   ├── reporting.py          #   CSV export and console tables, shared by all parts
│   └── sql/
│       ├── schema.sql        #   tables, the population_frequencies view, indexes
│       ├── cell_frequencies.sql     # Part 2
│       ├── cohort_frequencies.sql   # Part 3
│       ├── subset.sql               # Part 4: the filter, used as a CTE
│       ├── subset_samples.sql
│       ├── subset_counts.sql
│       ├── sample_frequencies.sql   # dashboard: Part 2 rows with sample fields
│       ├── existing_cohorts.sql     # dashboard: cohorts that have samples
│       └── dataset_summary.sql      # dashboard: headline counts
├── tests/                    # pytest suite, run on small generated CSVs
│   ├── conftest.py           #   shared fixtures: sample CSV and built database
│   ├── factories.py          #   builders for test rows and CSV files
│   └── test_*.py             #   one file per module or entry point
├── cell-count.csv            # input data, one row per biological sample
├── requirements.txt          # runtime dependencies: scipy, plotly, streamlit (pinned)
├── requirements-dev.txt      # pytest, pytest-cov, ruff (pinned)
├── pyproject.toml            # ruff, pytest and coverage settings
├── .devcontainer/            # Codespaces environment: Python 3.12, port 8501 forwarded
├── .streamlit/config.toml    # dashboard theme (the charts' blue) and headless mode
├── CODING_STANDARDS.md
└── README.md
```

`cell_counts.db`, `outputs/` and `.venv/` are generated and git-ignored.

## Database schema

```
subjects (subject_id PK, project_id, condition, age, sex, treatment, response)
    │ 1:N
samples (sample_id PK, subject_id FK, sample_type, time_from_treatment_start)
    │ 1:N
cell_counts (sample_id FK, population, count)   PK = (sample_id, population)
```

Design choices:

- **Each fact is stored at its own level.** In the CSV, a subject's condition, age, sex, treatment and response repeat on every one of that subject's samples. Here they are stored once in `subjects`. The loader stops with an error if a subject's rows disagree.
- **Cell counts are stored in long format**, one row per sample and population, not one column per population. Adding a population means adding rows, not changing the schema. It also makes per-population totals and relative frequencies a single `GROUP BY`.
- **`response` is NULL for subjects where it doesn't apply.** Healthy controls have no response. A `CHECK` constraint limits other values to `yes` or `no`.
- **Projects and populations are text columns, not lookup tables.** Neither has attributes of its own, so a separate table would add a join without adding information. The loader only writes the populations listed in `analysis/config.py`.
- **Indexes** cover the common filters: project, condition and treatment, sample type and timepoint, and the subject→sample join.

The same structure grows with more projects, subjects and samples: a new project or population is just a new value in an existing column, and every join goes through a primary or foreign key.
