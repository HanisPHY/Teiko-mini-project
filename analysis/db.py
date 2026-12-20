"""SQLite connections, schema setup and SQL file loading, shared by the loader and the analysis."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SQL_DIR = Path(__file__).with_name("sql")
TABLES = ("subjects", "samples", "cell_counts")


def load_sql(name: str) -> str:
    """Return the text of analysis/sql/<name>.sql."""
    return (SQL_DIR / f"{name}.sql").read_text(encoding="utf-8")


def connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    # SQLite leaves foreign keys off by default, one connection at a time. Without this,
    # the REFERENCES clauses in schema.sql are documentation only.
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def connect_existing(db_path: Path) -> sqlite3.Connection:
    """Open a database that load_data.py has already built, read-only."""
    # sqlite3.connect would silently create an empty file at a wrong path, and every
    # query would then fail with a confusing "no such table". Fail here with the fix instead.
    if not db_path.exists():
        raise FileNotFoundError(f"{db_path} not found. Run `python load_data.py` first.")
    # Read-only, because analysis code should never change the source data.
    # as_uri() only accepts absolute paths, hence resolve().
    return sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)


def create_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(load_sql("schema"))


def count_rows(conn: sqlite3.Connection) -> dict[str, int]:
    # Table names come from the fixed TABLES tuple, never from user input,
    # so putting them into the SQL string is safe.
    return {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in TABLES}
