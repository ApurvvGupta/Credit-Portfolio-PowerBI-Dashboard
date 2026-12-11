"""
End-to-End Pipeline & Deliverable Verification Tests
---------------------------------------------------
Verifies data cleaning invariants, SQL execution across all scripts,
4-tab Excel workbook formulas, 1-page PDF executive brief, 4 PNG charts,
and documentation quality (no em dashes).
"""

import math
import sqlite3
import sys
import zipfile
from pathlib import Path

import openpyxl
import pandas as pd
import pymupdf
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.run_cleaning import (
    CLEANING_SQL_PATH,
    RAW_CSV_PATH,
    load_raw_csv_to_sqlite,
)
CLEAN_CSV_PATH = REPO_ROOT / "data" / "clean_credit.csv"
EXCEL_PATH = REPO_ROOT / "reports" / "segment_report.xlsx"
PDF_PATH = REPO_ROOT / "reports" / "insights_brief.pdf"
ASSETS_DIR = REPO_ROOT / "assets"


def _strip_sql_comments(sql_text: str) -> str:
    """Remove single-line '--' SQL comments before splitting on semicolons."""
    return "\n".join(line for line in sql_text.splitlines() if not line.strip().startswith("--"))


@pytest.fixture(scope="module")
def clean_df() -> pd.DataFrame:
    assert CLEAN_CSV_PATH.exists(), "data/clean_credit.csv is missing."
    return pd.read_csv(CLEAN_CSV_PATH)


@pytest.fixture(scope="module")
def sqlite_conn():
    """Build an in-memory SQLite database from raw CSV + cleaning.sql for SQL tests."""
    assert RAW_CSV_PATH.exists(), "data/cs-training.csv is missing."
    conn = sqlite3.connect(":memory:")
    conn.create_function("LN", 1, math.log)
    load_raw_csv_to_sqlite(conn, RAW_CSV_PATH)
    conn.executescript(CLEANING_SQL_PATH.read_text(encoding="utf-8"))
    yield conn
    conn.close()


def test_clean_csv_invariants(clean_df: pd.DataFrame) -> None:
    """Check row count (149,730), defaults (9,879), and cleaning rules."""
    assert len(clean_df) == 149_730
    assert int(clean_df["SeriousDlqin2yrs"].sum()) == 9_879
    assert (clean_df["age"] < 18).sum() == 0
    assert (clean_df["NumberOfTime30_59DaysPastDueNotWorse"] >= 96).sum() == 0
    assert (clean_df["NumberOfTime60_89DaysPastDueNotWorse"] >= 96).sum() == 0
    assert (clean_df["NumberOfTimes90DaysLate"] >= 96).sum() == 0
    assert clean_df["dependents"].isna().sum() == 0
    assert set(clean_df["income_missing"].unique()) <= {0, 1}


def test_all_sql_scripts_execute(sqlite_conn: sqlite3.Connection) -> None:
    """Run every SELECT query in 01_data_quality_audit.sql and 02_portfolio_analytics.sql."""
    sql_files = [
        REPO_ROOT / "sql" / "01_data_quality_audit.sql",
        REPO_ROOT / "sql" / "02_portfolio_analytics.sql",
    ]
    for sql_file in sql_files:
        assert sql_file.exists(), f"Missing SQL file: {sql_file}"
        cleaned_sql = _strip_sql_comments(sql_file.read_text(encoding="utf-8"))
        statements = [s.strip() for s in cleaned_sql.split(";") if s.strip()]
        assert len(statements) >= 3
        for stmt in statements:
            rows = sqlite_conn.execute(stmt).fetchall()
            assert len(rows) > 0, f"Query returned zero rows in {sql_file.name}"

    # Verify KPI query output from 02_portfolio_analytics.sql Query 1
    analytics_sql = _strip_sql_comments((REPO_ROOT / "sql" / "02_portfolio_analytics.sql").read_text(encoding="utf-8"))
    kpi_stmt = [s.strip() for s in analytics_sql.split(";") if s.strip()][0]
    kpi_row = sqlite_conn.execute(kpi_stmt).fetchone()
    assert kpi_row[0] == 149_730
    assert kpi_row[1] == 9_879
    assert kpi_row[2] == pytest.approx(6.60, abs=0.01)


def test_excel_workbook_structure_and_formulas() -> None:
    """Verify segment_report.xlsx has 4 sheets, live formulas, and heatmap rule."""
    assert EXCEL_PATH.exists(), "reports/segment_report.xlsx is missing."
    # Stream in read_only mode so 149,730 rows load with minimal memory in CI
    wb = openpyxl.load_workbook(EXCEL_PATH, read_only=True, data_only=False)
    try:
        assert wb.sheetnames == [
            "Segment Report",
            "Delinquency & Rules",
            "Data Dictionary",
            "clean_credit",
        ]

        seg_ws = wb["Segment Report"]
        seg_rows = list(seg_ws.iter_rows(min_row=1, max_row=26, min_col=1, max_col=6, values_only=True))
        assert str(seg_rows[5][1]).startswith("=AVERAGEIFS(")
        assert str(seg_rows[13][1]).startswith("=COUNTIFS(")
        assert str(seg_rows[21][3]).startswith("=SUMIFS(")

        rules_ws = wb["Delinquency & Rules"]
        rule_rows = list(rules_ws.iter_rows(min_row=1, max_row=18, min_col=1, max_col=8, values_only=True))
        assert str(rule_rows[5][1]).startswith("=COUNTIFS(")
        assert str(rule_rows[5][3]).startswith("=SUMIFS(")
        assert str(rule_rows[15][1]).startswith("=COUNTIFS(")
        assert str(rule_rows[15][3]).startswith("=SUMIFS(")

        data_ws = wb["clean_credit"]
        row_count = sum(1 for _ in data_ws.iter_rows(min_col=1, max_col=1, values_only=True))
        assert row_count == 149_731
    finally:
        wb.close()

    # Verify the 3-color heatmap conditional formatting rule is present in Sheet 1 XML
    with zipfile.ZipFile(EXCEL_PATH, "r") as zf:
        sheet1_xml = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
        assert "conditionalFormatting" in sheet1_xml
        assert "colorScale" in sheet1_xml


def test_insights_brief_is_single_page() -> None:
    """Verify insights_brief.pdf exists and has exactly 1 page."""
    assert PDF_PATH.exists(), "reports/insights_brief.pdf is missing."
    with pymupdf.open(PDF_PATH) as doc:
        assert len(doc) == 1
        text = doc[0].get_text()
        assert "Util > 70% AND Any Past-Due" in text
        assert "\u2014" not in text


def test_four_visual_charts_exist() -> None:
    """Verify all 4 PNG charts exist and are non-empty."""
    expected_charts = [
        "01_utilization_delinquency_cliff.png",
        "02_age_util_risk_heatmap.png",
        "03_iv_feature_ranking_and_policy.png",
        "04_data_quality_anomalies.png",
    ]
    for name in expected_charts:
        p = ASSETS_DIR / name
        assert p.exists(), f"Missing chart: {p}"
        assert p.stat().st_size > 10_000, f"Chart looks empty: {p}"


def test_no_em_dashes_in_repo_files() -> None:
    """Enforce zero em dashes across docs, SQL, Python, Power BI, and tests."""
    paths_to_check = [
        REPO_ROOT / "README.md",
        REPO_ROOT / "INTERVIEW_NOTES.md",
        REPO_ROOT / "powerbi" / "BUILD_GUIDE.md",
        REPO_ROOT / "powerbi" / "power_query.m",
        REPO_ROOT / "powerbi" / "dax_measures.dax",
        REPO_ROOT / "sql" / "cleaning.sql",
        REPO_ROOT / "sql" / "01_data_quality_audit.sql",
        REPO_ROOT / "sql" / "02_portfolio_analytics.sql",
        REPO_ROOT / "scripts" / "run_cleaning.py",
        REPO_ROOT / "scripts" / "build_excel_report.py",
        REPO_ROOT / "scripts" / "build_visual_assets.py",
        REPO_ROOT / "scripts" / "build_insights_brief.py",
    ]
    for path in paths_to_check:
        content = path.read_text(encoding="utf-8")
        assert "\u2014" not in content, f"Found em dash in {path}"
