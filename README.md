# Customer Portfolio Insights & KPI Dashboard

End-to-end consumer credit risk analytics and early-warning policy project on 150,000 borrower accounts, built with SQLite, Python, Excel, and Power BI (Power Query M + DAX).

![CI](https://img.shields.io/badge/CI-pytest%20verified-0D9488)
![SQL](https://img.shields.io/badge/SQL-SQLite%20CTEs%20%26%20Window%20Functions-1E293B)
![Excel](https://img.shields.io/badge/Excel-Live%20Formulas%20%26%20Heatmap-217346)
![Power BI](https://img.shields.io/badge/Power%20BI-Power%20Query%20M%20%2B%20DAX-F59E0B)

---

## At a Glance

| Headline Metric | Value | What It Means |
| --- | --- | --- |
| **Records Analyzed** | **150,000 -> 149,730** | Cleaned dataset after removing 1 invalid age row and 269 bureau error rows |
| **Core Portfolio KPIs** | **8 Metrics** | `6.60%` default rate, `31.80%` capped utilisation, `0.37` median debt ratio, `$6,675` avg income |
| **Risk Concentration** | **20% -> 59% of Losses** | Borrowers above `70%` utilisation (`19.82%` of book) generate `58.78%` of all defaults |
| **Early-Warning Rule** | **8.4% -> 44% Captured** | `Util > 70% AND any past-due` flags `8.38%` of accounts and catches `44.46%` of losses (`5.30x` lift) |

---

## Business Problem

A consumer lending team wants to answer three practical questions before defaults occur (`SeriousDlqin2yrs = 1`, meaning 90+ days past due within 2 years):

1. **What is the true baseline health of the portfolio** across delinquency rates, credit usage, debt load, and borrower income?
2. **Which customer segments drive most of the credit losses** so collections and credit-line teams focus on the highest-risk pockets?
3. **Which simple early-warning rule catches the largest share of future defaults** without overwhelming operations teams with false alarms?

---

## Approach

`clean -> audit -> KPIs -> segment -> rank drivers -> test rules -> recommend`

1. **Clean (`sql/cleaning.sql`, `scripts/run_cleaning.py`):** Load `data/cs-training.csv` into SQLite, standardize `CustomerID` and column names, convert literal `'NA'` strings into SQL `NULL`, drop invalid rows (`age = 0` and `96/98` error codes), add `income_missing` and `dependents`, and export `data/clean_credit.csv`.
2. **Audit (`sql/01_data_quality_audit.sql`):** Test `DebtRatio` by income status and `RevolvingUtilizationOfUnsecuredLines` extremes so broken outliers do not distort executive KPIs.
3. **Measure 8 KPIs (`sql/02_portfolio_analytics.sql`):** Compute total customers, default rate, 30-59 / 60-89 / 90+ day late rates, capped utilisation, median debt ratio, and average monthly income.
4. **Segment (`sql/02_portfolio_analytics.sql`):** Build `AgeBand`, `UtilBand`, `IncomeBand`, a ranked `AgeBand x UtilBand` matrix using `RANK()`, and a mutually exclusive delinquency escalation ladder.
5. **Rank Drivers (`sql/02_portfolio_analytics.sql`):** Calculate Information Value (IV) across all 10 features to rank predictive strength (`Weak`, `Medium`, `Strong`).
6. **Test Early-Warning Rules (`sql/02_portfolio_analytics.sql`):** Compare 5 practical policy rules on `% flagged` (effort), `% defaults captured` (impact), precision, and lift.
7. **Deliver (`reports/`, `assets/`, `powerbi/`):** Build a 4-tab Excel workbook with live formulas, 4 visual charts, a 1-page executive PDF brief, Power BI M/DAX scripts, interview Q&A notes, and automated pytest + GitHub Actions verification.

---

## Portfolio KPIs (`n = 149,730` Clean Accounts)

| # | KPI | Result | Context |
| --- | --- | ---: | --- |
| 1 | **Total Customers** | **149,730** | Down from 150,000 raw records (270 invalid/error rows removed) |
| 2 | **Default Rate** | **6.60%** | 9,879 defaults (`SeriousDlqin2yrs = 1`) |
| 3 | **30-59 Day Late Rate** | **15.84%** | Accounts with 1+ prior 30-59 day delinquency (`23,712` accounts) |
| 4 | **60-89 Day Late Rate** | **4.90%** | Accounts with 1+ prior 60-89 day delinquency (`7,335` accounts) |
| 5 | **90+ Day Late Rate** | **5.39%** | Accounts with 1+ prior 90+ day delinquency (`8,069` accounts) |
| 6 | **Avg Utilisation (Capped at 100%)** | **31.80%** | Raw uncapped mean is `6.06` (606%) due to 241 data artifacts `>10x` |
| 7 | **Median Debt Ratio** | **0.37** | Raw mean is `353.63` due to dollar-debt encoding; median among positive earners is `0.29` |
| 8 | **Avg Monthly Income** | **$6,675** | Excludes `29,610` NULL rows; median monthly income is `$5,400` |

---

## Key Insights

- **Credit utilisation acts like a risk cliff:** Default rates climb from **`2.22%`** (`<30%` utilisation) and **`7.40%`** (`30-70%`) to **`17.34%`** (`70-100%`) and **`37.25%`** (`>100%`). Just **`19.82%`** of borrowers (`>70%` utilisation) generate **`58.78%`** of all defaults (`5,807` of `9,879`).
- **Past-due history escalates monotonically:** Separating borrowers by worst historical tier shows default rates jumping from **`2.73%`** (no past-due) to **`11.99%`** (30-59 days only), **`25.50%`** (60-89 days, no 90+), and **`41.21%`** (90+ days late).
- **Age x Utilisation reveals a 29x risk gap:** Borrowers aged `30-44` above `100%` utilisation default at **`40.52%`** (`n = 1,372`), compared to **`1.38%`** for borrowers aged `60+` under `30%` utilisation (`n = 37,119`).
- **Top risk drivers by Information Value (IV):** Utilisation (`IV = 1.0925`), 90+ days late (`0.8473`), 30-59 days late (`0.7250`), and 60-89 days late (`0.5666`) are all **Strong** predictors; Age (`0.2512`) is **Medium**; DebtRatio, MonthlyIncome, OpenCreditLines, RealEstateLoans, and dependents (`0.0365` to `0.0825`) are **Weak**.

---

## Recommendation: Early-Warning Policy Comparison

| Early-Warning Rule | Flagged Customers | % Customers Flagged (Effort) | Defaults Captured | % Defaults Captured (Impact) | Precision | Lift vs Baseline |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `Util > 100%` | 3,321 | 2.22% | 1,237 | 12.52% | 37.25% | 5.65x |
| `90+ late history` | 8,069 | 5.39% | 3,325 | 33.66% | 41.21% | 6.25x |
| **`Util > 70% AND any past-due` (Recommended)** | **12,549** | **8.38%** | **4,392** | **44.46%** | **35.00%** | **5.30x** |
| `Util > 70% OR 90+ late` | 32,468 | 21.68% | 6,622 | 67.03% | 20.40% | 3.09x |
| `Util > 70% OR any past-due` | 47,222 | 31.54% | 8,030 | 81.28% | 17.00% | 2.58x |

**Why recommend `Util > 70% AND any past-due`:**
- It captures **44.46%** of all future defaults while requiring outreach to only **8.38%** of the customer base (`12,549` accounts), with **35.00%** precision (**1 in 3** flagged borrowers defaults, **5.30x** higher than the `6.60%` average).
- Narrower rules (`Util > 100%`) miss 87% of defaults, while broader `OR` rules (`21.68%` to `31.54%` flagged) double or triple outreach workload while cutting precision nearly in half (`20.40%` and `17.00%`).

---

## Data Quality Findings (Plain English)

1. **Missing-Income `DebtRatio` Trap:** When `MonthlyIncome` is missing (`29,610` clean rows) or `$0` (`1,627` rows), the raw dataset records **monthly dollar debt** inside `DebtRatio` instead of a true debt-to-income ratio (median `1,170` for missing income and `939` for zero income, versus `0.29` for positive-income earners). That error inflates the portfolio mean `DebtRatio` to **`353.63`**, so we report the **median (`0.37`)** instead.
2. **Bureau Error Codes `96` and `98`:** `269` rows contain `96` or `98` in all three past-due columns (`30-59`, `60-89`, `90+`). These are credit-bureau missing/other codes, not 96 late payments. Filtering `NumberOfTime30_59DaysPastDueNotWorse < 96` (plus `age >= 18`, which drops 1 `age = 0` row) cleanly removes all 269 error rows across all three delinquency columns.
3. **Utilisation `>10x` Artifacts:** While accounts between `1.0` and `10.0` default at **`39.61%`** (real over-limit stress), the `241` accounts above `10.0` default at just **`7.05%`**, behaving like normal accounts with misrecorded small credit limits. Capping utilisation at `1.0` (`100%`) gives a realistic portfolio average of **`31.80%`** instead of `6.06` (`606%`).

---

## Visual Charts

### 1. Revolving Utilisation Risk Cliff & Delinquency Ladder
![Utilisation Risk Cliff and Delinquency Ladder](assets/01_utilization_delinquency_cliff.png)

### 2. AgeBand x UtilBand Risk Heatmap
![AgeBand x UtilBand Risk Heatmap](assets/02_age_util_risk_heatmap.png)

### 3. Feature Importance (Information Value) & Early-Warning Rule Comparison
![IV Ranking and Early-Warning Rules](assets/03_iv_feature_ranking_and_policy.png)

### 4. Data Quality Audit: DebtRatio Distortion & Utilisation Outliers
![Data Quality Anomalies](assets/04_data_quality_anomalies.png)

---

## Power BI Dashboard Screenshots (After Local Build)

Follow [`powerbi/BUILD_GUIDE.md`](powerbi/BUILD_GUIDE.md) in Power BI Desktop on Windows, then save your exported screenshots to `assets/` so they render here:

- **Page 1 - Overview:** `assets/powerbi_overview.png` *(placeholder until `.pbix` export)*
- **Page 2 - Segment Analysis:** `assets/powerbi_segment_analysis.png` *(placeholder until `.pbix` export)*
- **Page 3 - Customer Detail (Drill-Through):** `assets/powerbi_customer_detail.png` *(placeholder until `.pbix` export)*

---

## Deliverables

| Deliverable | Link | Description |
| --- | --- | --- |
| Cleaning SQL | [`sql/cleaning.sql`](sql/cleaning.sql) | Standardizes `NULL`s, removes `age = 0` and `96/98` codes, adds `income_missing` & `dependents` |
| Data Quality Audit SQL | [`sql/01_data_quality_audit.sql`](sql/01_data_quality_audit.sql) | `DebtRatio` by income group, utilisation outlier buckets, raw vs clean check |
| Portfolio Analytics SQL | [`sql/02_portfolio_analytics.sql`](sql/02_portfolio_analytics.sql) | 8 KPIs, `AgeBand`/`UtilBand`/`IncomeBand`, `RANK()` matrix, delinquency ladder, IV, 5 rules |
| Python Pipeline Scripts | [`scripts/`](scripts/) | `run_cleaning.py`, `build_excel_report.py`, `build_visual_assets.py`, `build_insights_brief.py` |
| Excel Workbook | [`reports/segment_report.xlsx`](reports/segment_report.xlsx) | 4-tab report with live `AVERAGEIFS`/`COUNTIFS`/`SUMIFS` formulas and 3-color heatmap |
| 1-Page PDF Brief | [`reports/insights_brief.pdf`](reports/insights_brief.pdf) | Recommendation-first executive brief with 4 KPI cards, 2 charts, and 5 plain-English findings |
| Power BI Kit | [`powerbi/`](powerbi/) | [`power_query.m`](powerbi/power_query.m), [`dax_measures.dax`](powerbi/dax_measures.dax), [`BUILD_GUIDE.md`](powerbi/BUILD_GUIDE.md) |
| Interview Q&A Guide | [`INTERVIEW_NOTES.md`](INTERVIEW_NOTES.md) | Plain-English explanation of every KPI, SQL pattern, metric, and product analogy |
| Automated Tests & CI | [`tests/test_pipeline.py`](tests/test_pipeline.py) | `pytest` verification suite executed automatically via [`.github/workflows/ci.yml`](.github/workflows/ci.yml) |

---

## How to Run

1. Make sure Kaggle's *Give Me Some Credit* file `cs-training.csv` is saved at `data/cs-training.csv`.
2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the end-to-end pipeline:
   ```bash
   python scripts/run_cleaning.py
   python scripts/build_visual_assets.py
   python scripts/build_insights_brief.py
   python scripts/build_excel_report.py
   ```
4. Verify all checks pass:
   ```bash
   pytest -v
   ```
