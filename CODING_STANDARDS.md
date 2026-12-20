# Coding Standards

The rules all code in this repository follows. They aim at code a reviewer can run and understand quickly, not at maximum tooling.

## 1. Project layout

- **Thin entry points at the root.** Scripts the assignment requires in the root (for example `load_data.py`) only wire things together. The logic they call lives in a package.
- **Reusable logic lives in one package.** Code used in more than one place, such as database access, frequency calculations and statistics, goes into a package (for example `analysis/`) with one module per responsibility.
- **One folder per concern.** The dashboard goes in `dashboard/`, tests in `tests/`, and the schema and analysis queries in `analysis/sql/`. Short INSERT statements may stay next to the Python that fills their parameters.
- **Generated files stay out of version control.** The SQLite database is rebuilt by `load_data.py` and is git-ignored.

## 2. Dependencies

- `requirements.txt` lists the runtime dependencies, with pinned versions.
- `requirements-dev.txt` lists the development-only tools (pytest, ruff). Runtime and development dependencies stay separate.
- Use the standard library when it does the job. Add a package only when it removes real work.
- Python 3.12 or newer, the minimum the pinned SciPy and NumPy releases support.

## 3. Readability

- **Short, single-purpose functions** whose names say what they do. If a function needs a comment to divide it into sections, split it.
- **The more widely a name is used, the more descriptive it is.** A loop index can be `i`; a module-level constant cannot.
- **Type hints** on every public function.
- **Comments explain why, not how.** The code shows how. A comment records a reason, a constraint or a trade-off the code cannot show.
- **No duplication.** Logic repeated in two places is extracted before a third copy appears.
- **No dead code** and no commented-out code.

## 4. Error handling

- **Validate at the boundaries and fail fast.** Input files, missing columns, inconsistent records and missing paths produce one clear error message that names the problem and where it is.
- **Don't wrap everything in `try/except`.** Catch an exception only where something useful can be done: clean up, add context, or recover.
- **Leave nothing half-done.** A failed run leaves no partial output behind, such as a half-built database.
- **Always pass values as SQL parameters.** Never put a value into SQL with string formatting. The only exception is an identifier, such as a table name, taken from a fixed list in the code.

## 5. Testing

- Tests use **pytest** and small fixture files in `tests/`, never the full dataset.
- **Core logic is covered:** loading, relative frequency calculation, subset queries and statistical tests.
- **Edge cases and error paths are covered:** empty or zero totals, missing columns, and conflicting records.
- Every test asserts something specific. A test that only checks "no exception was raised" doesn't count.
- About 80% coverage on core logic is a reference point, not a target. Tests should protect behavior, not pad a number.

## 6. Linting and formatting

- **Ruff** handles both linting and formatting. Its configuration lives in `pyproject.toml`.
- Ruff rule `C901` caps cyclomatic complexity, which keeps nesting shallow.
- Code merges with zero lint errors.
- mypy is optional. If it runs, it must pass.

```bash
pip install -r requirements-dev.txt
ruff format .
ruff check .
pytest
```

## 7. Performance and security

- Database writes go in a single transaction, using `executemany`.
- Optimize only what is measured to be slow. At this dataset's size (about 10,000 samples), clarity comes first.
- No secrets, credentials or personal data in the repository.

## 8. Out of scope

These are deliberately left out as more process than this project needs:

- Hard coverage gates
- Cognitive-complexity tooling beyond Ruff
- Dependency vulnerability scanning
- Multi-stage CI pipelines

A minimal CI job that runs `ruff check` and `pytest` is welcome but optional.
