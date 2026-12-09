"""
Step 7: Build Excel Portfolio Report (reports/segment_report.xlsx)
------------------------------------------------------------------
Creates a 4-tab Excel workbook using openpyxl with live Excel formulas
(AVERAGEIFS, COUNTIFS, SUMIFS), conditional formatting heatmaps, and clean
executive formatting:
  1. Segment Report       (AgeBand x UtilBand matrix + counts + IncomeBand table)
  2. Delinquency & Rules  (Delinquency ladder + 5 early-warning rule comparisons)
  3. Data Dictionary      (Plain-English guide to every column and cleaning rule)
  4. clean_credit         (149,730 cleaned records + derived segment columns)
"""

from pathlib import Path
import pandas as pd
import openpyxl
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

REPO_ROOT = Path(__file__).resolve().parent.parent
CLEAN_CSV_PATH = REPO_ROOT / "data" / "clean_credit.csv"
OUT_XLSX_PATH = REPO_ROOT / "reports" / "segment_report.xlsx"

# Palette: Navy header, soft slate zebra/subheaders, teal accent for recommendation
NAVY_FILL = PatternFill("solid", fgColor="1E293B")
SUBHEADER_FILL = PatternFill("solid", fgColor="E2E8F0")
TOTAL_FILL = PatternFill("solid", fgColor="F1F5F9")
RECOMMEND_FILL = PatternFill("solid", fgColor="CCFBF1")

HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
TITLE_FONT = Font(name="Calibri", size=15, bold=True, color="0F172A")
SUBTITLE_FONT = Font(name="Calibri", size=10, italic=True, color="475569")
SECTION_FONT = Font(name="Calibri", size=12, bold=True, color="0F172A")
BOLD_FONT = Font(name="Calibri", size=11, bold=True, color="0F172A")
BODY_FONT = Font(name="Calibri", size=10, color="1E293B")

THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)

AGE_BANDS = ["18-29", "30-44", "45-59", "60+"]
UTIL_BANDS = ["<30%", "30-70%", "70-100%", ">100%"]
INCOME_BANDS = ["Low (<4k)", "Mid (4k-7,999)", "High (>=8k)", "Unknown"]
DELINQ_TIERS = ["None", "30-59 only", "60-89 (no 90+)", "90+ days late"]


def add_derived_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Add business segment columns used by Excel COUNTIFS/AVERAGEIFS and PivotTables."""
    out = df.copy()

    # AgeBand
    age = out["age"]
    out["AgeBand"] = "60+"
    out.loc[age <= 59, "AgeBand"] = "45-59"
    out.loc[age <= 44, "AgeBand"] = "30-44"
    out.loc[age <= 29, "AgeBand"] = "18-29"

    # UtilBand
    util = out["RevolvingUtilizationOfUnsecuredLines"]
    out["UtilBand"] = ">100%"
    out.loc[util <= 1.00, "UtilBand"] = "70-100%"
    out.loc[util < 0.70, "UtilBand"] = "30-70%"
    out.loc[util < 0.30, "UtilBand"] = "<30%"

    # IncomeBand
    inc = out["MonthlyIncome"]
    out["IncomeBand"] = "High (>=8k)"
    out.loc[inc < 8000, "IncomeBand"] = "Mid (4k-7,999)"
    out.loc[inc < 4000, "IncomeBand"] = "Low (<4k)"
    out.loc[inc.isna(), "IncomeBand"] = "Unknown"

    # Mutually exclusive worst delinquency tier
    out["DelinquencyTier"] = "None"
    out.loc[out["NumberOfTime30_59DaysPastDueNotWorse"] > 0, "DelinquencyTier"] = "30-59 only"
    out.loc[out["NumberOfTime60_89DaysPastDueNotWorse"] > 0, "DelinquencyTier"] = "60-89 (no 90+)"
    out.loc[out["NumberOfTimes90DaysLate"] > 0, "DelinquencyTier"] = "90+ days late"

    # Simple 0/1 flag if customer ever had any past-due event (30-59, 60-89, or 90+)
    out["AnyPastDue"] = (
        (out["NumberOfTime30_59DaysPastDueNotWorse"] > 0)
        | (out["NumberOfTime60_89DaysPastDueNotWorse"] > 0)
        | (out["NumberOfTimes90DaysLate"] > 0)
    ).astype(int)

    return out


def style_range(ws, min_col, min_row, max_col, max_row, font=None, fill=None, num_format=None, align=None):
    """Apply consistent styling across a rectangular cell block."""
    for row in ws.iter_rows(min_row=min_row, max_row=max_row, min_col=min_col, max_col=max_col):
        for cell in row:
            cell.border = THIN_BORDER
            if font is not None:
                cell.font = font
            if fill is not None:
                cell.fill = fill
            if num_format is not None:
                cell.number_format = num_format
            if align is not None:
                cell.alignment = align


def build_segment_report_tab(wb: openpyxl.Workbook, n_rows: int) -> None:
    """Create Tab 1: Segment Report with live AVERAGEIFS/COUNTIFS/SUMIFS formulas."""
    ws = wb.create_sheet("Segment Report")
    ws.views.sheetView[0].showGridLines = True

    last_row = n_rows + 1
    # Column references in 'clean_credit' tab:
    # B = SeriousDlqin2yrs, O = AgeBand, P = UtilBand, Q = IncomeBand
    target_rng = f"clean_credit!$B$2:$B${last_row}"
    age_rng = f"clean_credit!$O$2:$O${last_row}"
    util_rng = f"clean_credit!$P$2:$P${last_row}"
    inc_rng = f"clean_credit!$Q$2:$Q${last_row}"

    ws["A1"] = "Customer Portfolio Insights & KPI Dashboard - Segment Report"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = (
        f"Source: clean_credit tab ({n_rows:,} cleaned accounts). "
        "All tables below use live AVERAGEIFS, COUNTIFS, and SUMIFS formulas."
    )
    ws["A2"].font = SUBTITLE_FONT

    # --- Table 1: AgeBand x UtilBand Default Rate Matrix (AVERAGEIFS + 3-color heatmap) ---
    ws["A4"] = "1. Default Rate Matrix (AgeBand x UtilBand) - Live AVERAGEIFS"
    ws["A4"].font = SECTION_FONT

    ws["A5"] = "AgeBand \\ UtilBand"
    for idx, uband in enumerate(UTIL_BANDS, start=2):
        ws.cell(row=5, column=idx, value=uband)
    ws.cell(row=5, column=6, value="Overall AgeBand")
    style_range(ws, 1, 5, 6, 5, font=HEADER_FONT, fill=NAVY_FILL, align=Alignment(horizontal="center"))
    ws["A5"].alignment = Alignment(horizontal="left")

    for r_idx, aband in enumerate(AGE_BANDS, start=6):
        ws.cell(row=r_idx, column=1, value=aband).font = BOLD_FONT
        for c_idx in range(2, 6):
            col_let = get_column_letter(c_idx)
            formula = f"=AVERAGEIFS({target_rng}, {age_rng}, $A{r_idx}, {util_rng}, {col_let}$5)"
            ws.cell(row=r_idx, column=c_idx, value=formula)
        ws.cell(row=r_idx, column=6, value=f"=AVERAGEIFS({target_rng}, {age_rng}, $A{r_idx})")

    ws.cell(row=10, column=1, value="Overall Portfolio")
    for c_idx in range(2, 6):
        col_let = get_column_letter(c_idx)
        ws.cell(row=10, column=c_idx, value=f"=AVERAGEIFS({target_rng}, {util_rng}, {col_let}$5)")
    ws.cell(row=10, column=6, value=f"=AVERAGE({target_rng})")

    style_range(ws, 2, 6, 6, 9, font=BODY_FONT, num_format="0.00%", align=Alignment(horizontal="right"))
    style_range(ws, 1, 6, 1, 9, font=BOLD_FONT, fill=TOTAL_FILL, align=Alignment(horizontal="left"))
    style_range(ws, 1, 10, 6, 10, font=BOLD_FONT, fill=TOTAL_FILL, num_format="0.00%", align=Alignment(horizontal="right"))
    ws["A10"].alignment = Alignment(horizontal="left")
    style_range(ws, 6, 6, 6, 9, font=BOLD_FONT, fill=TOTAL_FILL, num_format="0.00%", align=Alignment(horizontal="right"))

    # Apply 3-color heatmap across the 4x4 AgeBand x UtilBand matrix (B6:E9)
    heatmap_rule = ColorScaleRule(
        start_type="min", start_color="63BE7B",
        mid_type="percentile", mid_value=50, mid_color="FFEB84",
        end_type="max", end_color="F8696B",
    )
    ws.conditional_formatting.add("B6:E9", heatmap_rule)

    # --- Table 2: AgeBand x UtilBand Customer Counts (COUNTIFS) ---
    ws["A12"] = "2. Customer Count Matrix (AgeBand x UtilBand) - Live COUNTIFS"
    ws["A12"].font = SECTION_FONT

    ws["A13"] = "AgeBand \\ UtilBand"
    for idx, uband in enumerate(UTIL_BANDS, start=2):
        ws.cell(row=13, column=idx, value=uband)
    ws.cell(row=13, column=6, value="Total Customers")
    style_range(ws, 1, 13, 6, 13, font=HEADER_FONT, fill=NAVY_FILL, align=Alignment(horizontal="center"))
    ws["A13"].alignment = Alignment(horizontal="left")

    for r_idx, aband in enumerate(AGE_BANDS, start=14):
        ws.cell(row=r_idx, column=1, value=aband)
        for c_idx in range(2, 6):
            col_let = get_column_letter(c_idx)
            formula = f"=COUNTIFS({age_rng}, $A{r_idx}, {util_rng}, {col_let}$13)"
            ws.cell(row=r_idx, column=c_idx, value=formula)
        ws.cell(row=r_idx, column=6, value=f"=SUM(B{r_idx}:E{r_idx})")

    ws.cell(row=18, column=1, value="Total Customers")
    for c_idx in range(2, 7):
        col_let = get_column_letter(c_idx)
        ws.cell(row=18, column=c_idx, value=f"=SUM({col_let}14:{col_let}17)")

    style_range(ws, 2, 14, 6, 18, font=BODY_FONT, num_format="#,##0", align=Alignment(horizontal="right"))
    style_range(ws, 1, 14, 1, 17, font=BOLD_FONT, fill=TOTAL_FILL, align=Alignment(horizontal="left"))
    style_range(ws, 1, 18, 6, 18, font=BOLD_FONT, fill=TOTAL_FILL, num_format="#,##0", align=Alignment(horizontal="right"))
    ws["A18"].alignment = Alignment(horizontal="left")
    style_range(ws, 6, 14, 6, 17, font=BOLD_FONT, fill=TOTAL_FILL, num_format="#,##0", align=Alignment(horizontal="right"))

    # --- Table 3: IncomeBand Summary Table ---
    ws["A20"] = "3. Portfolio Breakdown by IncomeBand - Live COUNTIFS / SUMIFS / AVERAGEIFS"
    ws["A20"].font = SECTION_FONT

    inc_headers = ["IncomeBand", "Customers", "% of Portfolio", "Defaults", "% of Defaults", "Default Rate"]
    for c_idx, h in enumerate(inc_headers, start=1):
        ws.cell(row=21, column=c_idx, value=h)
    style_range(ws, 1, 21, 6, 21, font=HEADER_FONT, fill=NAVY_FILL, align=Alignment(horizontal="center"))
    ws["A21"].alignment = Alignment(horizontal="left")

    for r_idx, iband in enumerate(INCOME_BANDS, start=22):
        ws.cell(row=r_idx, column=1, value=iband)
        ws.cell(row=r_idx, column=2, value=f"=COUNTIFS({inc_rng}, $A{r_idx})")
        ws.cell(row=r_idx, column=3, value=f"=B{r_idx}/$B$26")
        ws.cell(row=r_idx, column=4, value=f"=SUMIFS({target_rng}, {inc_rng}, $A{r_idx})")
        ws.cell(row=r_idx, column=5, value=f"=D{r_idx}/$D$26")
        ws.cell(row=r_idx, column=6, value=f"=AVERAGEIFS({target_rng}, {inc_rng}, $A{r_idx})")

    ws.cell(row=26, column=1, value="Total / Portfolio")
    ws.cell(row=26, column=2, value="=SUM(B22:B25)")
    ws.cell(row=26, column=3, value="=SUM(C22:C25)")
    ws.cell(row=26, column=4, value="=SUM(D22:D25)")
    ws.cell(row=26, column=5, value="=SUM(E22:E25)")
    ws.cell(row=26, column=6, value="=D26/B26")

    style_range(ws, 1, 22, 1, 25, font=BOLD_FONT, fill=TOTAL_FILL, align=Alignment(horizontal="left"))
    style_range(ws, 2, 22, 2, 25, font=BODY_FONT, num_format="#,##0", align=Alignment(horizontal="right"))
    style_range(ws, 3, 22, 3, 25, font=BODY_FONT, num_format="0.00%", align=Alignment(horizontal="right"))
    style_range(ws, 4, 22, 4, 25, font=BODY_FONT, num_format="#,##0", align=Alignment(horizontal="right"))
    style_range(ws, 5, 22, 6, 25, font=BODY_FONT, num_format="0.00%", align=Alignment(horizontal="right"))

    style_range(ws, 1, 26, 6, 26, font=BOLD_FONT, fill=TOTAL_FILL)
    ws["A26"].alignment = Alignment(horizontal="left")
    ws["B26"].number_format = "#,##0"
    ws["C26"].number_format = "0.00%"
    ws["D26"].number_format = "#,##0"
    ws["E26"].number_format = "0.00%"
    ws["F26"].number_format = "0.00%"

    col_widths = {"A": 24, "B": 15, "C": 15, "D": 15, "E": 15, "F": 18}
    for col, width in col_widths.items():
        ws.column_dimensions[col].width = width


def build_delinquency_and_rules_tab(wb: openpyxl.Workbook, n_rows: int) -> None:
    """Create Tab 2: Delinquency & Rules with live COUNTIFS/SUMIFS policy formulas."""
    ws = wb.create_sheet("Delinquency & Rules")
    ws.views.sheetView[0].showGridLines = True

    last_row = n_rows + 1
    # Column references in 'clean_credit' tab:
    # B = SeriousDlqin2yrs, C = RevolvingUtilizationOfUnsecuredLines, I = NumberOfTimes90DaysLate,
    # R = DelinquencyTier, S = AnyPastDue
    target_rng = f"clean_credit!$B$2:$B${last_row}"
    util_rng = f"clean_credit!$C$2:$C${last_row}"
    late90_rng = f"clean_credit!$I$2:$I${last_row}"
    tier_rng = f"clean_credit!$R$2:$R${last_row}"
    any_pd_rng = f"clean_credit!$S$2:$S${last_row}"

    ws["A1"] = "Delinquency Escalation Ladder & Early-Warning Policy Comparison"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = "All counts and capture rates are computed dynamically via COUNTIFS and SUMIFS."
    ws["A2"].font = SUBTITLE_FONT

    # --- Table 1: Mutually Exclusive Delinquency Ladder ---
    ws["A4"] = "1. Mutually Exclusive Delinquency Ladder (Worst Historical Tier)"
    ws["A4"].font = SECTION_FONT

    lad_headers = ["Worst Past-Due Tier", "Customers", "% of Portfolio", "Defaults", "% of Defaults", "Default Rate"]
    for c_idx, h in enumerate(lad_headers, start=1):
        ws.cell(row=5, column=c_idx, value=h)
    style_range(ws, 1, 5, 6, 5, font=HEADER_FONT, fill=NAVY_FILL, align=Alignment(horizontal="center"))
    ws["A5"].alignment = Alignment(horizontal="left")

    for r_idx, tier in enumerate(DELINQ_TIERS, start=6):
        ws.cell(row=r_idx, column=1, value=tier)
        ws.cell(row=r_idx, column=2, value=f"=COUNTIFS({tier_rng}, $A{r_idx})")
        ws.cell(row=r_idx, column=3, value=f"=B{r_idx}/$B$10")
        ws.cell(row=r_idx, column=4, value=f"=SUMIFS({target_rng}, {tier_rng}, $A{r_idx})")
        ws.cell(row=r_idx, column=5, value=f"=D{r_idx}/$D$10")
        ws.cell(row=r_idx, column=6, value=f"=AVERAGEIFS({target_rng}, {tier_rng}, $A{r_idx})")

    ws.cell(row=10, column=1, value="Total / Portfolio")
    ws.cell(row=10, column=2, value="=SUM(B6:B9)")
    ws.cell(row=10, column=3, value="=SUM(C6:C9)")
    ws.cell(row=10, column=4, value="=SUM(D6:D9)")
    ws.cell(row=10, column=5, value="=SUM(E6:E9)")
    ws.cell(row=10, column=6, value="=D10/B10")

    style_range(ws, 1, 6, 1, 9, font=BOLD_FONT, fill=TOTAL_FILL, align=Alignment(horizontal="left"))
    style_range(ws, 2, 6, 2, 9, font=BODY_FONT, num_format="#,##0", align=Alignment(horizontal="right"))
    style_range(ws, 3, 6, 3, 9, font=BODY_FONT, num_format="0.00%", align=Alignment(horizontal="right"))
    style_range(ws, 4, 6, 4, 9, font=BODY_FONT, num_format="#,##0", align=Alignment(horizontal="right"))
    style_range(ws, 5, 6, 6, 9, font=BODY_FONT, num_format="0.00%", align=Alignment(horizontal="right"))

    style_range(ws, 1, 10, 6, 10, font=BOLD_FONT, fill=TOTAL_FILL)
    ws["A10"].alignment = Alignment(horizontal="left")
    ws["B10"].number_format = "#,##0"
    ws["C10"].number_format = "0.00%"
    ws["D10"].number_format = "#,##0"
    ws["E10"].number_format = "0.00%"
    ws["F10"].number_format = "0.00%"

    # --- Table 2: Early-Warning Policy Rules (5 Rules) ---
    ws["A12"] = "2. Early-Warning Rules Policy Comparison (Impact vs Effort Trade-Off)"
    ws["A12"].font = SECTION_FONT

    rule_headers = [
        "Early-Warning Rule",
        "Customers Flagged",
        "% Customers Flagged",
        "Defaults Captured",
        "% Defaults Captured",
        "Precision (Flagged Def. Rate)",
        "Lift vs Baseline",
        "Decision Note",
    ]
    for c_idx, h in enumerate(rule_headers, start=1):
        ws.cell(row=13, column=c_idx, value=h)
    style_range(ws, 1, 13, 8, 13, font=HEADER_FONT, fill=NAVY_FILL, align=Alignment(horizontal="center"))
    ws["A13"].alignment = Alignment(horizontal="left")

    # Exact COUNTIFS / SUMIFS formulas (OR rules use inclusion-exclusion: A + B - (A AND B))
    rules_spec = [
        (
            "Util > 100%",
            f'=COUNTIFS({util_rng}, ">1.0")',
            f'=SUMIFS({target_rng}, {util_rng}, ">1.0")',
            "High precision, misses 87% of losses",
        ),
        (
            "90+ late history",
            f'=COUNTIFS({late90_rng}, ">0")',
            f'=SUMIFS({target_rng}, {late90_rng}, ">0")',
            "Highest precision, reactive (already 90d late)",
        ),
        (
            "Util > 70% AND any past-due",
            f'=COUNTIFS({util_rng}, ">0.7", {any_pd_rng}, 1)',
            f'=SUMIFS({target_rng}, {util_rng}, ">0.7", {any_pd_rng}, 1)',
            "RECOMMENDED: Best impact-vs-effort balance",
        ),
        (
            "Util > 70% OR 90+ late",
            f'=COUNTIFS({util_rng}, ">0.7") + COUNTIFS({late90_rng}, ">0") - COUNTIFS({util_rng}, ">0.7", {late90_rng}, ">0")',
            f'=SUMIFS({target_rng}, {util_rng}, ">0.7") + SUMIFS({target_rng}, {late90_rng}, ">0") - SUMIFS({target_rng}, {util_rng}, ">0.7", {late90_rng}, ">0")',
            "2.6x more workload than recommended rule",
        ),
        (
            "Util > 70% OR any past-due",
            f'=COUNTIFS({util_rng}, ">0.7") + COUNTIFS({any_pd_rng}, 1) - COUNTIFS({util_rng}, ">0.7", {any_pd_rng}, 1)',
            f'=SUMIFS({target_rng}, {util_rng}, ">0.7") + SUMIFS({target_rng}, {any_pd_rng}, 1) - SUMIFS({target_rng}, {util_rng}, ">0.7", {any_pd_rng}, 1)',
            "Flags 31.5% of book (too noisy for ops)",
        ),
    ]

    for idx, (r_name, flag_f, cap_f, note) in enumerate(rules_spec, start=14):
        ws.cell(row=idx, column=1, value=r_name)
        ws.cell(row=idx, column=2, value=flag_f)
        ws.cell(row=idx, column=3, value=f"=B{idx}/$B$10")
        ws.cell(row=idx, column=4, value=cap_f)
        ws.cell(row=idx, column=5, value=f"=D{idx}/$D$10")
        ws.cell(row=idx, column=6, value=f"=D{idx}/B{idx}")
        ws.cell(row=idx, column=7, value=f"=F{idx}/$F$10")
        ws.cell(row=idx, column=8, value=note)

        is_rec = idx == 16
        row_fill = RECOMMEND_FILL if is_rec else None
        row_font = BOLD_FONT if is_rec else BODY_FONT
        style_range(ws, 1, idx, 8, idx, font=row_font, fill=row_fill)
        ws.cell(row=idx, column=1).alignment = Alignment(horizontal="left")
        ws.cell(row=idx, column=2).number_format = "#,##0"
        ws.cell(row=idx, column=3).number_format = "0.00%"
        ws.cell(row=idx, column=4).number_format = "#,##0"
        ws.cell(row=idx, column=5).number_format = "0.00%"
        ws.cell(row=idx, column=6).number_format = "0.00%"
        ws.cell(row=idx, column=7).number_format = "0.00\"x\""
        ws.cell(row=idx, column=8).alignment = Alignment(horizontal="left")

    col_widths = {"A": 28, "B": 18, "C": 20, "D": 18, "E": 20, "F": 24, "G": 16, "H": 42}
    for col, width in col_widths.items():
        ws.column_dimensions[col].width = width


def build_data_dictionary_tab(wb: openpyxl.Workbook) -> None:
    """Create Tab 3: Data Dictionary documenting every field and cleaning rule."""
    ws = wb.create_sheet("Data Dictionary")
    ws.views.sheetView[0].showGridLines = True

    ws["A1"] = "Data Dictionary & Cleaning Decisions"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = "Plain-English reference for every column in the clean_credit dataset."
    ws["A2"].font = SUBTITLE_FONT

    headers = ["Column Name", "Data Type", "Source / Derived", "Business Description & Data Quality Note"]
    for c_idx, h in enumerate(headers, start=1):
        ws.cell(row=4, column=c_idx, value=h)
    style_range(ws, 1, 4, 4, 4, font=HEADER_FONT, fill=NAVY_FILL, align=Alignment(horizontal="left"))

    rows = [
        ("CustomerID", "Integer", "Raw index", "Unique customer row identifier (renamed from unnamed index column)."),
        ("SeriousDlqin2yrs", "Binary (0/1)", "Raw target", "1 = customer experienced 90+ days past due within 2 years (Default / Loss)."),
        ("RevolvingUtilizationOfUnsecuredLines", "Float", "Raw", "Balance divided by credit limit. Values >10x (~241 rows) behave like normal accounts (data artifacts), so KPI averages cap at 1.0 (100%)."),
        ("age", "Integer", "Raw", "Borrower age in years. 1 invalid row with age = 0 was removed during cleaning."),
        ("NumberOfTime30_59DaysPastDueNotWorse", "Integer", "Raw (renamed)", "Count of 30-59 days late events. Bureau error codes 96 and 98 (269 rows) removed."),
        ("DebtRatio", "Float", "Raw", "Monthly debt payments divided by gross income. When income is missing or 0, stores raw dollar debt instead of a ratio; use median (~0.37) not mean (~353.63)."),
        ("MonthlyIncome", "Float (nullable)", "Raw", "Gross monthly income in USD. Literal 'NA' converted to SQL NULL (29,610 clean rows)."),
        ("NumberOfOpenCreditLinesAndLoans", "Integer", "Raw", "Count of open loans and revolving credit lines."),
        ("NumberOfTimes90DaysLate", "Integer", "Raw", "Count of 90+ days late events. Filtering 30-59 < 96 also removed all 96/98 codes here."),
        ("NumberRealEstateLoansOrLines", "Integer", "Raw", "Count of mortgage and real estate loans."),
        ("NumberOfTime60_89DaysPastDueNotWorse", "Integer", "Raw (renamed)", "Count of 60-89 days late events. Filtering 30-59 < 96 also removed all 96/98 codes here."),
        ("NumberOfDependents", "Integer (nullable)", "Raw", "Raw dependents count excluding borrower; literal 'NA' converted to SQL NULL."),
        ("income_missing", "Binary (0/1)", "Derived (SQL)", "1 if MonthlyIncome is NULL, else 0. Avoids fake zero-imputation."),
        ("dependents", "Integer", "Derived (SQL)", "COALESCE(NumberOfDependents, 0) so no NULL dependents remain."),
        ("AgeBand", "Text", "Derived (Excel/BI)", "Age cohort: 18-29, 30-44, 45-59, 60+."),
        ("UtilBand", "Text", "Derived (Excel/BI)", "Credit utilisation bucket: <30%, 30-70%, 70-100%, >100%."),
        ("IncomeBand", "Text", "Derived (Excel/BI)", "Income tier: Low (<4k), Mid (4k-7,999), High (>=8k), Unknown."),
        ("DelinquencyTier", "Text", "Derived (Excel)", "Mutually exclusive worst delinquency history: None, 30-59 only, 60-89 (no 90+), 90+ days late."),
        ("AnyPastDue", "Binary (0/1)", "Derived (Excel)", "1 if customer has any prior 30-59, 60-89, or 90+ late event; used in policy formulas."),
    ]

    for idx, row_vals in enumerate(rows, start=5):
        for c_idx, val in enumerate(row_vals, start=1):
            ws.cell(row=idx, column=c_idx, value=val)
        style_range(ws, 1, idx, 4, idx, font=BODY_FONT, align=Alignment(horizontal="left", wrap_text=True))
        ws.cell(row=idx, column=1).font = BOLD_FONT

    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 18
    ws.column_dimensions["C"].width = 18
    ws.column_dimensions["D"].width = 88


def build_clean_credit_tab(wb: openpyxl.Workbook, df_enriched: pd.DataFrame) -> None:
    """Create Tab 4: clean_credit holding all 149,730 cleaned records."""
    ws = wb.create_sheet("clean_credit")
    ws.freeze_panes = "A2"

    headers = list(df_enriched.columns)
    ws.append(headers)

    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = HEADER_FONT
        cell.fill = NAVY_FILL
        cell.alignment = Alignment(horizontal="center")

    # Convert NaN to None so Excel writes blank cells instead of literal 'nan'
    records = df_enriched.where(pd.notna(df_enriched), None).values.tolist()
    for row in records:
        ws.append(row)

    for col_idx, col_name in enumerate(headers, start=1):
        col_let = get_column_letter(col_idx)
        ws.column_dimensions[col_let].width = max(len(col_name) + 4, 14)


def main() -> None:
    if not CLEAN_CSV_PATH.exists():
        raise FileNotFoundError(f"Missing {CLEAN_CSV_PATH}. Run scripts/run_cleaning.py first.")

    df = pd.read_csv(CLEAN_CSV_PATH)
    df_enriched = add_derived_columns(df)

    wb = openpyxl.Workbook()
    # Remove default blank sheet after building custom tabs
    default_sheet = wb.active

    n_rows = len(df_enriched)
    build_segment_report_tab(wb, n_rows)
    build_delinquency_and_rules_tab(wb, n_rows)
    build_data_dictionary_tab(wb)
    build_clean_credit_tab(wb, df_enriched)

    wb.remove(default_sheet)
    OUT_XLSX_PATH.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT_XLSX_PATH)
    print(f"Saved 4-tab Excel workbook ({n_rows:,} data rows) to {OUT_XLSX_PATH}")


if __name__ == "__main__":
    main()
