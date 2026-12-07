-- =============================================================================
-- Customer Portfolio Insights & KPI Dashboard
-- Step 2: Data Quality Audit (SQLite)
-- =============================================================================
-- Purpose:
--   1. Verify cleaning filters removed invalid age and 96/98 error codes across
--      all three delinquency columns (30-59, 60-89, 90+).
--   2. Audit DebtRatio by income availability to prove why the mean (~353.63)
--      is distorted and the median (~0.37) must be used instead.
--   3. Audit RevolvingUtilizationOfUnsecuredLines outliers (>10.0) to justify
--      capping utilisation at 1.0 (100%) when reporting portfolio averages.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Query 1: Cleaning Verification (Raw vs Clean)
-- -----------------------------------------------------------------------------
SELECT
    'Raw Table' AS dataset_stage,
    COUNT(*) AS total_rows,
    SUM(SeriousDlqin2yrs) AS total_defaults,
    ROUND(100.0 * AVG(SeriousDlqin2yrs), 2) AS default_rate_pct,
    SUM(CASE WHEN age < 18 THEN 1 ELSE 0 END) AS age_under_18_rows,
    SUM(CASE WHEN NumberOfTime30_59DaysPastDueNotWorse >= 96 THEN 1 ELSE 0 END) AS err_30_59_rows,
    SUM(CASE WHEN NumberOfTime60_89DaysPastDueNotWorse >= 96 THEN 1 ELSE 0 END) AS err_60_89_rows,
    SUM(CASE WHEN NumberOfTimes90DaysLate >= 96 THEN 1 ELSE 0 END) AS err_90_plus_rows
FROM raw
UNION ALL
SELECT
    'Clean View' AS dataset_stage,
    COUNT(*) AS total_rows,
    SUM(SeriousDlqin2yrs) AS total_defaults,
    ROUND(100.0 * AVG(SeriousDlqin2yrs), 2) AS default_rate_pct,
    SUM(CASE WHEN age < 18 THEN 1 ELSE 0 END) AS age_under_18_rows,
    SUM(CASE WHEN NumberOfTime30_59DaysPastDueNotWorse >= 96 THEN 1 ELSE 0 END) AS err_30_59_rows,
    SUM(CASE WHEN NumberOfTime60_89DaysPastDueNotWorse >= 96 THEN 1 ELSE 0 END) AS err_60_89_rows,
    SUM(CASE WHEN NumberOfTimes90DaysLate >= 96 THEN 1 ELSE 0 END) AS err_90_plus_rows
FROM clean;

-- -----------------------------------------------------------------------------
-- Query 2: DebtRatio Audit by Income Group
-- Finding: When income is missing or zero, DebtRatio holds raw dollar debt
--          instead of a ratio (median ~1,170 vs ~0.29 for positive income).
--          That inflates the overall mean to ~353.63, so median (~0.37) is used.
-- -----------------------------------------------------------------------------
WITH grouped AS (
    SELECT
        CASE
            WHEN MonthlyIncome IS NULL THEN 'Missing Income'
            WHEN MonthlyIncome = 0 THEN 'Zero Income'
            ELSE 'Positive Income'
        END AS income_group,
        DebtRatio,
        SeriousDlqin2yrs
    FROM clean
),
ranked AS (
    SELECT
        income_group,
        DebtRatio,
        SeriousDlqin2yrs,
        ROW_NUMBER() OVER (PARTITION BY income_group ORDER BY DebtRatio) AS rn,
        COUNT(*) OVER (PARTITION BY income_group) AS grp_cnt
    FROM grouped
),
medians AS (
    SELECT
        income_group,
        AVG(DebtRatio) AS median_debt_ratio
    FROM ranked
    WHERE rn IN ((grp_cnt + 1) / 2, (grp_cnt + 2) / 2)
    GROUP BY income_group
)
SELECT
    g.income_group,
    COUNT(*) AS customer_count,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM clean), 2) AS pct_of_customers,
    ROUND(AVG(g.DebtRatio), 2) AS mean_debt_ratio,
    ROUND(m.median_debt_ratio, 4) AS median_debt_ratio,
    ROUND(100.0 * AVG(CASE WHEN g.DebtRatio > 1.0 THEN 1.0 ELSE 0.0 END), 2) AS pct_above_1_0,
    ROUND(100.0 * AVG(g.SeriousDlqin2yrs), 2) AS default_rate_pct
FROM grouped g
JOIN medians m ON g.income_group = m.income_group
GROUP BY g.income_group, m.median_debt_ratio
ORDER BY customer_count DESC;

-- -----------------------------------------------------------------------------
-- Query 3: Utilisation Outlier Audit
-- Finding: Accounts in 1.0-10.0 default at ~39.61% (real over-limit stress),
--          whereas accounts >10.0 (~241 rows) default at ~7.05%, behaving like
--          normal accounts. Therefore >10x values are data artifacts and
--          utilisation is capped at 1.0 (100%) for portfolio averages.
-- -----------------------------------------------------------------------------
WITH util_buckets AS (
    SELECT
        CASE
            WHEN RevolvingUtilizationOfUnsecuredLines <= 1.0 THEN '<= 1.0 (0-100%)'
            WHEN RevolvingUtilizationOfUnsecuredLines <= 10.0 THEN '1.0 - 10.0'
            ELSE '> 10.0'
        END AS util_bucket,
        CASE
            WHEN RevolvingUtilizationOfUnsecuredLines <= 1.0 THEN 1
            WHEN RevolvingUtilizationOfUnsecuredLines <= 10.0 THEN 2
            ELSE 3
        END AS sort_order,
        SeriousDlqin2yrs
    FROM clean
)
SELECT
    util_bucket,
    COUNT(*) AS customer_count,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM clean), 2) AS pct_of_customers,
    SUM(SeriousDlqin2yrs) AS defaults,
    ROUND(100.0 * AVG(SeriousDlqin2yrs), 2) AS default_rate_pct
FROM util_buckets
GROUP BY util_bucket, sort_order
ORDER BY sort_order;
