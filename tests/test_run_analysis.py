"""Tests for the run_analysis.py entry point: output files, console output, exit codes."""

import csv

from run_analysis import main


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as csv_file:
        return list(csv.reader(csv_file))


def test_main_writes_every_output_and_returns_0(cohort_db, tmp_path, capsys):
    output_dir = tmp_path / "outputs"

    exit_code = main(cohort_db, output_dir)

    assert exit_code == 0
    assert (output_dir / "cell_frequencies.csv").exists()
    assert (output_dir / "response_boxplot.html").exists()
    assert (output_dir / "sensitivity.csv").exists()
    assert (output_dir / "baseline_samples.csv").exists()
    assert (output_dir / "baseline_counts.csv").exists()
    output = capsys.readouterr().out
    assert "Part 2" in output
    assert "Part 3" in output
    assert "2 responders, 2 non-responders" in output
    assert "Sensitivity" in output
    assert "Part 4" in output


def test_frequency_csv_has_required_columns_and_one_row_per_sample_population(built_db, tmp_path):
    # built_db has no responders, so Part 3 fails after Part 2 has been written.
    main(built_db, tmp_path)

    rows = read_csv(tmp_path / "cell_frequencies.csv")
    assert rows[0] == ["sample", "total_count", "population", "count", "percentage"]
    assert len(rows) == 1 + 15  # header + 3 samples x 5 populations


def test_response_csv_holds_overall_and_per_day_results(cohort_db, tmp_path):
    main(cohort_db, tmp_path)

    rows = read_csv(tmp_path / "response_comparison.csv")
    assert rows[0][:2] == ["analysis", "population"]
    assert "q_value" in rows[0]
    assert {row[0] for row in rows[1:]} == {"all timepoints", "day 0", "day 7"}
    assert len(rows) == 1 + 3 * 5  # header + 3 analyses x 5 populations


def test_main_reports_a_cohort_without_both_groups(built_db, tmp_path, capsys):
    exit_code = main(built_db, tmp_path)

    assert exit_code == 1
    assert "need subjects in both groups" in capsys.readouterr().err


def test_main_explains_how_to_fix_a_missing_database(tmp_path, capsys):
    exit_code = main(tmp_path / "missing.db", tmp_path / "outputs")

    assert exit_code == 1
    assert "Run `python load_data.py` first" in capsys.readouterr().err
    assert not (tmp_path / "missing.db").exists()


def test_sensitivity_csv_has_one_row_per_setting_and_population(cohort_db, tmp_path):
    main(cohort_db, tmp_path)

    rows = read_csv(tmp_path / "sensitivity.csv")
    assert rows[0] == ["setting", "population", "p_value", "q_value", "significant"]
    assert len(rows) == 1 + 6 * 5  # header + 6 settings x 5 populations


def test_baseline_outputs_hold_the_day_0_cohort_and_its_counts(cohort_db, tmp_path, capsys):
    main(cohort_db, tmp_path)

    samples = read_csv(tmp_path / "baseline_samples.csv")
    assert samples[0] == ["sample_id", "subject_id", "project_id", "response", "sex"]
    # cohort_rows(): r1, r2, n1, n2 each have one day-0 sample in the cohort.
    assert [row[0] for row in samples[1:]] == ["n1_d0", "n2_d0", "r1_d0", "r2_d0"]

    counts = read_csv(tmp_path / "baseline_counts.csv")
    assert counts[0] == ["breakdown", "category", "count", "unit"]
    assert ["response", "yes", "2", "subjects"] in counts
    assert "4 samples from 4 subjects" in capsys.readouterr().out
