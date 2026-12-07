-- =============================================================================
-- Customer Portfolio Insights & KPI Dashboard
-- Step 1: Data Cleaning Script (SQLite)
-- =============================================================================
-- Input table: "raw" loaded from data/cs-training.csv (150,000 rows, 12 columns)
--   - Unnamed index column renamed to CustomerID
--   - Hyphenated columns renamed with underscores:
--       NumberOfTime30-59DaysPastDueNotWorse -> NumberOfTime30_59DaysPastDueNotWorse
--       NumberOfTime60-89DaysPastDueNotWorse -> NumberOfTime60_89DaysPastDueNotWorse
-- Output view: "clean" (149,730 rows)
-- =============================================================================

-- 1. Convert literal 'NA' and empty strings into real SQL NULL values
UPDATE raw
SET MonthlyIncome = NULL
WHERE TRIM(CAST(MonthlyIncome AS TEXT)) IN ('', 'NA');

UPDATE raw
SET NumberOfDependents = NULL
WHERE TRIM(CAST(NumberOfDependents AS TEXT)) IN ('', 'NA');

-- 2. Rebuild the clean analytical view
DROP VIEW IF EXISTS clean;

CREATE VIEW clean AS
SELECT
    CustomerID,
    SeriousDlqin2yrs,
    RevolvingUtilizationOfUnsecuredLines,
    age,
    NumberOfTime30_59DaysPastDueNotWorse,
    DebtRatio,
    CAST(MonthlyIncome AS REAL) AS MonthlyIncome,
    NumberOfOpenCreditLinesAndLoans,
    NumberOfTimes90DaysLate,
    NumberRealEstateLoansOrLines,
    NumberOfTime60_89DaysPastDueNotWorse,
    CAST(NumberOfDependents AS INTEGER) AS NumberOfDependents,
    -- Flag accounts where income was missing instead of guessing or imputing
    CASE WHEN MonthlyIncome IS NULL THEN 1 ELSE 0 END AS income_missing,
    -- Replace missing dependent counts with 0 for clean reporting
    COALESCE(CAST(NumberOfDependents AS INTEGER), 0) AS dependents
FROM raw
WHERE age >= 18                                    -- removes 1 invalid row where age = 0
  AND NumberOfTime30_59DaysPastDueNotWorse < 96;   -- removes 269 bureau error-code rows (96/98)
