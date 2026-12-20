"""Run the analysis on cell_counts.db and write the results to outputs/.

Usage:  python run_analysis.py      (run `python load_data.py` first)

Each part prints a short summary to the console and saves its full results in outputs/.
"""

from __future__ import annotations

import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from analysis.cohorts import MELANOMA_MIRACLIB_PBMC
from analysis.config import DB_PATH, OUTPUT_DIR
from analysis.db import connect_existing
from analysis.frequencies import FREQUENCY_COLUMNS, cell_frequencies
from analysis.plots import response_boxplot
from analysis.reporting import format_table, write_csv
from analysis.response_stats import (
    ALL_TIMEPOINTS,
    ALPHA,
    COMPARISON_COLUMNS,
    CohortSample,
    PopulationComparison,
    compare_by_timepoint,
    load_cohort,
    significant_populations,
    values_by_timepoint,
)
from analysis.sensitivity import (
    SENSITIVITY_COLUMNS,
    SETTING_SUMMARY_COLUMNS,
    run_sensitivity,
    summarize_settings,
)
from analysis.subsets import (
    BASELINE_DAY,
    COUNT_COLUMNS,
    SAMPLE_COLUMNS,
    subset_counts,
    subset_samples,
)

PREVIEW_ROWS = 10  # the full tables run to tens of thousands of rows; the CSVs hold them all
DAY_SUMMARY_COLUMNS = ("population", "median_difference", "rank_biserial", "p_value", "q_value")


def report_frequencies(conn: sqlite3.Connection, output_dir: Path) -> None:
    frequencies = cell_frequencies(conn)
    csv_path = write_csv(output_dir / "cell_frequencies.csv", FREQUENCY_COLUMNS, frequencies)
    sample_count = len({row.sample for row in frequencies})

    print("Part 2: relative frequency of each cell population per sample")
    print(f"{len(frequencies)} rows ({sample_count} samples). First {PREVIEW_ROWS}:\n")
    print(format_table(FREQUENCY_COLUMNS, frequencies[:PREVIEW_ROWS]))
    print(f"\nFull table: {csv_path}")


def report_part3(conn: sqlite3.Connection, output_dir: Path) -> None:
    samples = load_cohort(conn, MELANOMA_MIRACLIB_PBMC)
    report_response_comparison(samples, output_dir)
    report_sensitivity(samples, output_dir)


def report_response_comparison(samples: list[CohortSample], output_dir: Path) -> None:
    cohort = MELANOMA_MIRACLIB_PBMC
    values = values_by_timepoint(samples)
    analyses = compare_by_timepoint(values)
    primary = analyses[ALL_TIMEPOINTS]

    csv_path = write_csv(
        output_dir / "response_comparison.csv",
        ("analysis", *COMPARISON_COLUMNS),
        [(label, *row) for label, rows in analyses.items() for row in rows],
    )
    figure = response_boxplot(
        values,
        analyses,
        title=f"Responders vs non-responders by timepoint: {cohort.describe()}",
    )
    plot_path = output_dir / "response_boxplot.html"
    figure.write_html(plot_path, include_plotlyjs=True)  # self-contained: opens offline

    print(f"\nPart 3: responders vs non-responders, {cohort.describe()}")
    print(
        f"{primary[0].responders_n} responders, {primary[0].non_responders_n} non-responders. "
        "One value per subject (mean over timepoints); Mann-Whitney U, "
        f"Benjamini-Hochberg q < {ALPHA}.\n"
    )
    print(format_table(COMPARISON_COLUMNS, primary))
    for label, rows in analyses.items():
        if label != ALL_TIMEPOINTS:
            print(f"\n{label} only:")
            print(format_table(DAY_SUMMARY_COLUMNS, [_summary(row) for row in rows]))
    found = significant_populations(primary)
    print(f"\nSignificant (all timepoints): {', '.join(found) if found else 'none'}")
    print(f"Full results: {csv_path}\nBox plot: {plot_path}")


def report_sensitivity(samples: list[CohortSample], output_dir: Path) -> None:
    results = run_sensitivity(samples)
    csv_path = write_csv(output_dir / "sensitivity.csv", SENSITIVITY_COLUMNS, results)

    print("\nSensitivity: the primary comparison repeated with one choice changed at a time")
    print("(population with the lowest q in each setting, and every population with q < 0.05)\n")
    print(format_table(SETTING_SUMMARY_COLUMNS, summarize_settings(results)))
    print(f"\nFull results: {csv_path}")


def _summary(row: PopulationComparison) -> tuple[object, ...]:
    return tuple(getattr(row, column) for column in DAY_SUMMARY_COLUMNS)


def report_part4(conn: sqlite3.Connection, output_dir: Path) -> None:
    cohort, day = MELANOMA_MIRACLIB_PBMC, BASELINE_DAY
    samples = subset_samples(conn, cohort, day)
    counts = subset_counts(conn, cohort, day)
    samples_path = write_csv(output_dir / "baseline_samples.csv", SAMPLE_COLUMNS, samples)
    counts_path = write_csv(output_dir / "baseline_counts.csv", COUNT_COLUMNS, counts)
    subject_count = len({sample.subject_id for sample in samples})

    print(f"\nPart 4: {cohort.describe()} at day {day}")
    print(f"{len(samples)} samples from {subject_count} subjects. Response: yes = responder.\n")
    print(format_table(COUNT_COLUMNS, counts))
    print(f"\nSamples: {samples_path}\nCounts: {counts_path}")


def main(db_path: Path = DB_PATH, output_dir: Path = OUTPUT_DIR) -> int:
    try:
        with closing(connect_existing(db_path)) as conn:
            report_frequencies(conn, output_dir)
            report_part3(conn, output_dir)
            report_part4(conn, output_dir)
    except (OSError, sqlite3.Error, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
