"""Project-wide constants: file locations and the measured cell populations."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = PROJECT_ROOT / "cell-count.csv"
DB_PATH = PROJECT_ROOT / "cell_counts.db"
OUTPUT_DIR = PROJECT_ROOT / "outputs"

# Same order as the CSV columns, so every output lists populations the way the source data does.
CELL_POPULATIONS = ("b_cell", "cd8_t_cell", "cd4_t_cell", "nk_cell", "monocyte")
