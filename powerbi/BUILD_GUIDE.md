# Power BI & Excel Build Guide

This step-by-step guide walks you through building the 3-page Power BI Desktop dashboard (`.pbix`), exporting PDF/screenshots, and optionally inserting a native PivotTable inside `reports/segment_report.xlsx`.

---

## Part A: Load Data & Sort Columns in Power BI Desktop

1. Open **Power BI Desktop** on Windows and start a blank report.
2. Click **Home -> Get data -> Blank query**.
3. Open **Home -> Advanced Editor**, paste the entire contents of [`powerbi/power_query.m`](power_query.m), and update `CsvFilePath` to your local path to `data/clean_credit.csv` (for example, `D:\Credit-Portfolio-PowerBI-Dashboard\data\clean_credit.csv`).
4. Click **Done**, rename the query on the right pane from `Query1` to `clean_credit`, then click **Home -> Close & Apply**.
5. Set custom sort order so bands appear in logical order instead of alphabetical order:
   - Go to **Data view** (left sidebar table icon).
   - Select column `AgeBand` -> **Column tools -> Sort by column -> AgeBandSort**.
   - Select column `UtilBand` -> **Column tools -> Sort by column -> UtilBandSort**.
   - Select column `IncomeBand` -> **Column tools -> Sort by column -> IncomeBandSort**.
   - Select column `DelinquencyTier` -> **Column tools -> Sort by column -> DelinquencyTierSort**.

---

## Part B: Create the 8 Core KPI Measures

1. Switch to **Report view** and click **Home -> Enter data** to create an empty helper table named `_Measures` (optional, keeps measures organized), OR create measures directly inside `clean_credit`.
2. Click **Modeling -> New measure** and copy-paste each measure from [`powerbi/dax_measures.dax`](dax_measures.dax):
   - `Total Customers` -> Format as Whole Number (`#,##0`) -> expected `149,730`
   - `Default Rate` -> Format as Percentage (`0.00%`) -> expected `6.60%`
   - `30-59 Day Late Rate` -> Format as Percentage (`0.00%`) -> expected `15.84%`
   - `60-89 Day Late Rate` -> Format as Percentage (`0.00%`) -> expected `4.90%`
   - `90+ Day Late Rate` -> Format as Percentage (`0.00%`) -> expected `5.39%`
   - `Avg Utilisation (Capped)` -> Format as Percentage (`0.00%`) -> expected `31.80%`
   - `Median Debt Ratio` -> Format as Decimal (`0.00`) -> expected `0.37`
   - `Avg Monthly Income` -> Format as Currency (`$#,##0`) -> expected `$6,675`
   - Also add `Total Defaults` (`9,879`) and `Median Monthly Income` (`$5,400`) if you want extra tooltip context.

---

## Part C: Build the 3 Report Pages

### Page 1: Overview
1. Rename `Page 1` to `Overview`.
2. Add a title text box at the top: **Customer Portfolio Insights & KPI Dashboard**.
3. **Top Row (8 KPI Cards):** Add 8 **Card** visuals across the top in two rows of 4 (or one clean row of 8), placing one core KPI measure into each card:
   - `Total Customers`, `Default Rate`, `30-59 Day Late Rate`, `60-89 Day Late Rate`
   - `90+ Day Late Rate`, `Avg Utilisation (Capped)`, `Median Debt Ratio`, `Avg Monthly Income`
4. **Bottom Left Visual (Default Rate by AgeBand):**
   - Insert a **Clustered column chart**.
   - **X-axis:** `AgeBand`
   - **Y-axis:** `Default Rate`
   - **Tooltips:** `Total Customers`, `Total Defaults`
   - Turn **Data labels** ON so `11.21%`, `9.39%`, `6.99%`, `3.08%` are directly visible.
5. **Bottom Right Visual (Customers by IncomeBand):**
   - Insert a **Clustered bar chart**.
   - **Y-axis:** `IncomeBand`
   - **X-axis:** `Total Customers`
   - **Tooltips:** `Default Rate`, `Total Defaults`
   - Turn **Data labels** ON.

### Page 2: Segment Analysis
1. Add a new page and rename it to `Segment Analysis`.
2. **Top Slicer Bar (3 Slicers):** Add 3 **Slicer** visuals across the top (set Style to Dropdown or Tile in Format -> Slicer settings):
   - Slicer 1: `AgeBand`
   - Slicer 2: `IncomeBand`
   - Slicer 3: `DelinquencyTier`
3. **Main Matrix Visual (`AgeBand x UtilBand` Risk Matrix):**
   - Insert a **Matrix** visual filling the main canvas.
   - **Rows:** `AgeBand`
   - **Columns:** `UtilBand`
   - **Values:** `Default Rate`, `Total Customers` (optional: keep `Default Rate` primary and `Total Customers` in Tooltips or secondary value).
   - **Conditional Formatting (Heatmap):**
     - Click the dropdown next to `Default Rate` in the **Values** well -> **Conditional formatting -> Background color**.
     - Format style: **Gradient** (Lowest value: Soft Green `#DCFCE7`, Middle: Amber `#FEF3C7`, Highest value: Red `#FCA5A5`).
     - Click **OK**.
   - Under **Format -> Grid -> Values**, increase font size to 11 pt for clean readability.

### Page 3: Customer Detail (Drill-Through)
1. Add a new page and rename it to `Customer Detail`.
2. In the **Visualizations** pane, scroll down to **Drill through** and drag both `AgeBand` and `UtilBand` into **Add drill-through fields here**. Power BI automatically adds a Back button at the top-left.
3. Add a compact **Card** strip at the top showing `Total Customers`, `Total Defaults`, `Default Rate` for the selected segment.
4. Insert a **Table** visual below with customer-level columns:
   - `CustomerID`
   - `age`
   - `IncomeBand`
   - `MonthlyIncome`
   - `RevolvingUtilizationOfUnsecuredLines` (format as `0.0%`)
   - `DebtRatio` (format as `0.00`)
   - `NumberOfTime30_59DaysPastDueNotWorse`
   - `NumberOfTime60_89DaysPastDueNotWorse`
   - `NumberOfTimes90DaysLate`
   - `SeriousDlqin2yrs`
5. Test drill-through: Go to `Segment Analysis`, right-click any cell (e.g., `30-44` and `>100%`), and choose **Drill through -> Customer Detail**.

---

## Part D: Save `.pbix`, Export PDF & Screenshots

1. Save your Power BI file as `powerbi/Credit_Portfolio_Dashboard.pbix`.
2. Export PDF: **File -> Export -> Export to PDF** and save as `reports/powerbi_dashboard.pdf`.
3. Capture clean screenshots of all 3 pages (`Overview`, `Segment Analysis`, `Customer Detail`) using Windows Snipping Tool (`Win + Shift + S`) and save them as:
   - `assets/powerbi_overview.png`
   - `assets/powerbi_segment_analysis.png`
   - `assets/powerbi_customer_detail.png`
4. Once saved, the placeholder links in `README.md` will display your live dashboard images automatically.

---

## Part E: Insert a Native PivotTable in Excel (`reports/segment_report.xlsx`)

`openpyxl` cannot build a native Excel PivotCache from scratch without Microsoft Excel COM automation, so `reports/segment_report.xlsx` uses live `AVERAGEIFS`, `COUNTIFS`, and `SUMIFS` formulas. To add an interactive PivotTable in Excel in 30 seconds:

1. Open `reports/segment_report.xlsx` in **Microsoft Excel**.
2. Click the **`clean_credit`** tab and select cell `A1`.
3. Press **`Ctrl + T`** (optional, converts data to an Excel Table) or go straight to **Insert -> PivotTable -> From Table/Range**.
4. Confirm range `clean_credit!$A$1:$S$149731`, choose **New Worksheet** (rename it `Pivot Analysis`), and click **OK**.
5. Drag fields in the PivotTable Fields pane:
   - **Rows:** `AgeBand`
   - **Columns:** `UtilBand`
   - **Values:** `SeriousDlqin2yrs` -> click dropdown -> **Value Field Settings -> Average** -> **Number Format -> Percentage (2 decimals)**.
   - **Values (optional second metric):** `CustomerID` -> **Count** -> **Number Format -> #,##0**.
6. Add Slicers via **PivotTable Analyze -> Insert Slicer** -> check `IncomeBand` and `DelinquencyTier`, then save the workbook.
