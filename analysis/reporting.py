"""Turning result rows into a CSV file or a console table. Shared by every analysis part."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Sequence
from pathlib import Path

Row = Sequence[object]


def csv_text(columns: Sequence[str], rows: Iterable[Row]) -> str:
    """The rows as CSV text with a header. The dashboard's download buttons use this
    directly; write_csv saves the same text, so files and downloads are identical."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(columns)
    writer.writerows(rows)
    return buffer.getvalue()


def write_csv(path: Path, columns: Sequence[str], rows: Iterable[Row]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    # newline="" keeps the csv module's own line endings instead of translating them.
    path.write_text(csv_text(columns, rows), encoding="utf-8", newline="")
    return path


def format_cell(value: object, decimals: int = 2) -> str:
    # Rounding happens only here, for display. The data and the CSV keep full precision,
    # so rounding errors never feed into later calculations.
    if value is None:
        return "-"
    if isinstance(value, float):
        # Fixed decimals would print a p-value of 0.013 as 0.01 and 0.0004 as 0.00,
        # so values below 1 keep two significant digits instead.
        if 0 < abs(value) < 1:
            return f"{value:.2g}"
        return f"{value:.{decimals}f}"
    return str(value)


def format_table(columns: Sequence[str], rows: Iterable[Row]) -> str:
    """Render rows as a plain-text table. Numbers are right-aligned, text left-aligned."""
    cells = [[format_cell(value) for value in row] for row in rows]
    widths = [
        max([len(column)] + [len(row[index]) for row in cells])
        for index, column in enumerate(columns)
    ]
    numeric = [_is_numeric_column(index, cells) for index in range(len(columns))]

    def render(values: Sequence[str]) -> str:
        return "  ".join(
            value.rjust(width) if is_number else value.ljust(width)
            for value, width, is_number in zip(values, widths, numeric, strict=True)
        ).rstrip()

    lines = [render(columns), render(["-" * width for width in widths])]
    lines.extend(render(row) for row in cells)
    return "\n".join(lines)


def _is_numeric_column(index: int, cells: list[list[str]]) -> bool:
    values = [row[index] for row in cells if row[index] != "-"]
    return bool(values) and all(_looks_numeric(value) for value in values)


def _looks_numeric(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True
