"""Build cell_counts.db from cell-count.csv.

Usage:  python load_data.py

Rebuilds the database from scratch on every run. The work happens in
analysis/loader.py; this script only reports the result.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

from analysis.config import CSV_PATH, DB_PATH
from analysis.loader import DataValidationError, build_database


def main(csv_path: Path = CSV_PATH, db_path: Path = DB_PATH) -> int:
    try:
        row_counts = build_database(csv_path, db_path)
    except (DataValidationError, OSError, sqlite3.Error) as error:
        # Problems with the input or the file system are reported in one line;
        # a full traceback would only add noise for whoever runs the script.
        print(f"error: {error}", file=sys.stderr)
        return 1

    print(f"Built {db_path.name} from {csv_path.name}")
    for table, count in row_counts.items():
        print(f"  {table:<17}{count:>7}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
