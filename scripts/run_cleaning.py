"""
Step 1: Data Cleaning Pipeline (SQLite + Python)
------------------------------------------------
Loads raw Kaggle "Give Me Some Credit" CSV (data/cs-training.csv) into SQLite,
executes sql/cleaning.sql to standardize NULLs and build the `clean` view,
prints a before/after data quality summary table, and exports data/clean_credit.csv.
"""

import csv
import math
import sqlite3
import sys
from pathlib import Path

# Project paths anchored to repository root so script works from any directory
REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_CSV_PATH = REPO_ROOT / "data" / "cs-training.csv"
CLEAN_CSV_PATH = REPO_ROOT / "data" / "clean_credit.csv"
DB_PATH = REPO_ROOT / "data" / "credit_portfolio.db"
CLEANING_SQL_PATH = REPO_ROOT / "sql" / "cleaning.sql"

# Map raw CSV headers to clean SQL-safe column names (no hyphens or unnamed columns)
COLUMN_RENAME_MAP = {
    "": "CustomerID",
    "Unnamed: 0": "CustomerID",
    "NumberOfTime30-59DaysPastDueNotWorse": "NumberOfTime30_59DaysPastDueNotWorse",
    "NumberOfTime60-89DaysPastDueNotWorse": "NumberOfTime60_89DaysPastDueNotWorse",
}

RAW_TABLE_COLUMNS = [
    "CustomerID",
    "SeriousDlqin2yrs",
    "RevolvingUtilizationOfUnsecuredLines",
    "age",
    "NumberOfTime30_59DaysPastDueNotWorse",
    "DebtRatio",
    "MonthlyIncome",
    "NumberOfOpenCreditLinesAndLoans",
    "NumberOfTimes90DaysLate",
    "NumberRealEstateLoansOrLines",
    "NumberOfTime60_89DaysPastDueNotWorse",
    "NumberOfDependents",
]


def load_raw_csv_to_sqlite(conn: sqlite3.Connection, csv_path: Path) -> None:
    """Create table `raw` and bulk-load all rows from cs-training.csv."""
    conn.execute("DROP TABLE IF EXISTS raw;")
    conn.execute(
        """
        CREATE TABLE raw (
            CustomerID INTEGER PRIMARY KEY,
            SeriousDlqin2yrs INTEGER NOT NULL,
            RevolvingUtilizationOfUnsecuredLines REAL NOT NULL,
            age INTEGER NOT NULL,
            NumberOfTime30_59DaysPastDueNotWorse INTEGER NOT NULL,
            DebtRatio REAL NOT NULL,
            MonthlyIncome REAL,
            NumberOfOpenCreditLinesAndLoans INTEGER NOT NULL,
            NumberOfTimes90DaysLate INTEGER NOT NULL,
            NumberRealEstateLoansOrLines INTEGER NOT NULL,
            NumberOfTime60_89DaysPastDueNotWorse INTEGER NOT NULL,
            NumberOfDependents INTEGER
        );
        """
    )

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        raw_header = next(reader)
        mapped_header = [COLUMN_RENAME_MAP.get(col, col) for col in raw_header]

        if mapped_header != RAW_TABLE_COLUMNS:
            raise ValueError(
                f"Unexpected CSV columns.\nExpected: {RAW_TABLE_COLUMNS}\nFound:    {mapped_header}"
            )

        # Keep literal 'NA' / '' values intact so sql/cleaning.sql handles NULL conversion
        rows = list(reader)

    placeholders = ", ".join(["?"] * len(RAW_TABLE_COLUMNS))
    col_list = ", ".join(RAW_TABLE_COLUMNS)
    conn.executemany(f"INSERT INTO raw ({col_list}) VALUES ({placeholders});", rows)
    conn.commit()


def export_clean_csv(conn: sqlite3.Connection, out_path: Path) -> list[str]:
    """Export all rows from SQLite view `clean` into data/clean_credit.csv."""
    cursor = conn.execute("SELECT * FROM clean ORDER BY CustomerID;")
    headers = [desc[0] for desc in cursor.description]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(headers)
        for row in cursor:
            # Write NULLs as empty strings in CSV (standard for pandas and Power BI)
            writer.writerow(["" if val is None else val for val in row])

    return headers


def get_stage_metrics(conn: sqlite3.Connection, relation: str) -> dict:
    """Collect row counts, defaults, and anomaly counts for raw or clean."""
    row = conn.execute(
        f"""
        SELECT
            COUNT(*) AS total_rows,
            SUM(SeriousDlqin2yrs) AS defaults,
            100.0 * AVG(SeriousDlqin2yrs) AS default_rate_pct,
            SUM(CASE WHEN age < 18 THEN 1 ELSE 0 END) AS age_lt_18,
            SUM(CASE WHEN NumberOfTime30_59DaysPastDueNotWorse >= 96 THEN 1 ELSE 0 END) AS err_30_59,
            SUM(CASE WHEN NumberOfTime60_89DaysPastDueNotWorse >= 96 THEN 1 ELSE 0 END) AS err_60_89,
            SUM(CASE WHEN NumberOfTimes90DaysLate >= 96 THEN 1 ELSE 0 END) AS err_90_plus,
            SUM(CASE WHEN MonthlyIncome IS NULL THEN 1 ELSE 0 END) AS missing_income,
            SUM(CASE WHEN NumberOfDependents IS NULL THEN 1 ELSE 0 END) AS missing_dependents
        FROM {relation};
        """
    ).fetchone()
    return {
        "total_rows": row[0],
        "defaults": row[1],
        "default_rate_pct": row[2],
        "age_lt_18": row[3],
        "err_30_59": row[4],
        "err_60_89": row[5],
        "err_90_plus": row[6],
        "missing_income": row[7],
        "missing_dependents": row[8],
    }


def print_before_after_table(raw_stats: dict, clean_stats: dict) -> None:
    """Print a plain-text comparison table showing exact cleaning impact."""
    print("\n=== DATA CLEANING SUMMARY (BEFORE vs AFTER) ===")
    print(f"{'Metric':<34} | {'Raw Table':>12} | {'Clean View':>12} | {'Removed / Diff':>14}")
    print("-" * 80)

    metrics = [
        ("Total Customers", "total_rows", "int"),
        ("Defaults (SeriousDlqin2yrs=1)", "defaults", "int"),
        ("Default Rate (%)", "default_rate_pct", "pct"),
        ("Invalid Age (< 18)", "age_lt_18", "int"),
        ("30-59d Error Codes (96/98)", "err_30_59", "int"),
        ("60-89d Error Codes (96/98)", "err_60_89", "int"),
        ("90+d Error Codes (96/98)", "err_90_plus", "int"),
        ("Missing MonthlyIncome (NULL)", "missing_income", "int"),
        ("Missing Dependents (NULL)", "missing_dependents", "int"),
    ]

    for label, key, fmt in metrics:
        r_val = raw_stats[key]
        c_val = clean_stats[key]
        diff = c_val - r_val
        if fmt == "pct":
            print(f"{label:<34} | {r_val:>11.2f}% | {c_val:>11.2f}% | {diff:>+13.2f}%")
        else:
            print(f"{label:<34} | {r_val:>12,d} | {c_val:>12,d} | {diff:>+14,d}")

    print("-" * 80)
    print(
        f"Verification: 60-89d error codes left = {clean_stats['err_60_89']}, "
        f"90+d error codes left = {clean_stats['err_90_plus']}."
    )


def run_cleaning_pipeline() -> dict:
    """Run the full SQLite load, SQL cleaning script, verification, and CSV export."""
    if not RAW_CSV_PATH.exists():
        print(
            f"ERROR: Missing input dataset at {RAW_CSV_PATH}.\n"
            "Please download cs-training.csv from Kaggle ('Give Me Some Credit') "
            "and place it inside the data/ folder before running.",
            file=sys.stderr,
        )
        sys.exit(1)

    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    # Register natural log so any analytics SQL scripts can share the same DB connection
    conn.create_function("LN", 1, math.log)

    try:
        load_raw_csv_to_sqlite(conn, RAW_CSV_PATH)
        raw_before_sql = get_stage_metrics(conn, "raw")

        cleaning_sql = CLEANING_SQL_PATH.read_text(encoding="utf-8")
        conn.executescript(cleaning_sql)
        conn.commit()

        # Re-read raw after NULL normalization (so missing_income reflects real NULLs)
        raw_after_null_norm = get_stage_metrics(conn, "raw")
        clean_stats = get_stage_metrics(conn, "clean")

        # Keep raw_before_sql total counts while showing NULL counts accurately
        raw_after_null_norm["total_rows"] = raw_before_sql["total_rows"]

        headers = export_clean_csv(conn, CLEAN_CSV_PATH)
        print_before_after_table(raw_after_null_norm, clean_stats)
        print(f"\nExported {clean_stats['total_rows']:,} clean rows ({len(headers)} columns) to {CLEAN_CSV_PATH}")

        if clean_stats["err_60_89"] != 0 or clean_stats["err_90_plus"] != 0:
            raise RuntimeError("Cleaning verification failed: 96/98 codes still exist in 60-89 or 90+ columns.")

        return clean_stats
    finally:
        conn.close()


if __name__ == "__main__":
    run_cleaning_pipeline()
