-- =============================================================================
-- Customer Portfolio Insights & KPI Dashboard
-- Steps 3 to 6: Portfolio KPIs, Segmentation, Driver Ranking (IV), and Rules
-- =============================================================================
-- Note: Section 5 (Information Value) uses LN() for natural logarithm.
-- When running via Python sqlite3, register math.log as LN (done automatically
-- in our scripts and pytest suite).
-- =============================================================================

-- -----------------------------------------------------------------------------
-- STEP 3: 8 Core Portfolio KPIs
-- -----------------------------------------------------------------------------
WITH debt_ranked AS (
    SELECT
        DebtRatio,
        ROW_NUMBER() OVER (ORDER BY DebtRatio) AS rn,
        COUNT(*) OVER () AS n
    FROM clean
),
debt_median AS (
    SELECT AVG(DebtRatio) AS median_debt_ratio
    FROM debt_ranked
    WHERE rn IN ((n + 1) / 2, (n + 2) / 2)
),
inc_ranked AS (
    SELECT
        MonthlyIncome,
        ROW_NUMBER() OVER (ORDER BY MonthlyIncome) AS rn,
        COUNT(*) OVER () AS n
    FROM clean
    WHERE MonthlyIncome IS NOT NULL
),
inc_median AS (
    SELECT AVG(MonthlyIncome) AS median_monthly_income
    FROM inc_ranked
    WHERE rn IN ((n + 1) / 2, (n + 2) / 2)
)
SELECT
    COUNT(*) AS total_customers,
    SUM(SeriousDlqin2yrs) AS total_defaults,
    ROUND(100.0 * AVG(SeriousDlqin2yrs), 2) AS default_rate_pct,
    ROUND(100.0 * AVG(CASE WHEN NumberOfTime30_59DaysPastDueNotWorse > 0 THEN 1.0 ELSE 0.0 END), 2) AS late_30_59_rate_pct,
    ROUND(100.0 * AVG(CASE WHEN NumberOfTime60_89DaysPastDueNotWorse > 0 THEN 1.0 ELSE 0.0 END), 2) AS late_60_89_rate_pct,
    ROUND(100.0 * AVG(CASE WHEN NumberOfTimes90DaysLate > 0 THEN 1.0 ELSE 0.0 END), 2) AS late_90_plus_rate_pct,
    ROUND(100.0 * AVG(MIN(RevolvingUtilizationOfUnsecuredLines, 1.0)), 2) AS avg_util_capped_pct,
    ROUND(AVG(RevolvingUtilizationOfUnsecuredLines), 2) AS avg_util_raw_ratio,
    ROUND((SELECT median_debt_ratio FROM debt_median), 2) AS median_debt_ratio,
    ROUND(AVG(MonthlyIncome), 2) AS avg_monthly_income,
    ROUND((SELECT median_monthly_income FROM inc_median), 2) AS median_monthly_income
FROM clean;

-- -----------------------------------------------------------------------------
-- STEP 4A: Segmentation by AgeBand
-- -----------------------------------------------------------------------------
WITH banded AS (
    SELECT
        CASE
            WHEN age BETWEEN 18 AND 29 THEN '18-29'
            WHEN age BETWEEN 30 AND 44 THEN '30-44'
            WHEN age BETWEEN 45 AND 59 THEN '45-59'
            ELSE '60+'
        END AS age_band,
        CASE
            WHEN age BETWEEN 18 AND 29 THEN 1
            WHEN age BETWEEN 30 AND 44 THEN 2
            WHEN age BETWEEN 45 AND 59 THEN 3
            ELSE 4
        END AS sort_order,
        SeriousDlqin2yrs
    FROM clean
)
SELECT
    age_band,
    COUNT(*) AS customer_count,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM clean), 2) AS pct_customers,
    SUM(SeriousDlqin2yrs) AS defaults,
    ROUND(100.0 * SUM(SeriousDlqin2yrs) / (SELECT SUM(SeriousDlqin2yrs) FROM clean), 2) AS pct_defaults,
    ROUND(100.0 * AVG(SeriousDlqin2yrs), 2) AS default_rate_pct
FROM banded
GROUP BY age_band, sort_order
ORDER BY sort_order;

-- -----------------------------------------------------------------------------
-- STEP 4B: Segmentation by UtilBand
-- Headline check: 70-100% and >100% combined = ~19.82% of customers, ~58.78% of defaults
-- -----------------------------------------------------------------------------
WITH banded AS (
    SELECT
        CASE
            WHEN RevolvingUtilizationOfUnsecuredLines < 0.30 THEN '<30%'
            WHEN RevolvingUtilizationOfUnsecuredLines < 0.70 THEN '30-70%'
            WHEN RevolvingUtilizationOfUnsecuredLines <= 1.00 THEN '70-100%'
            ELSE '>100%'
        END AS util_band,
        CASE
            WHEN RevolvingUtilizationOfUnsecuredLines < 0.30 THEN 1
            WHEN RevolvingUtilizationOfUnsecuredLines < 0.70 THEN 2
            WHEN RevolvingUtilizationOfUnsecuredLines <= 1.00 THEN 3
            ELSE 4
        END AS sort_order,
        SeriousDlqin2yrs
    FROM clean
)
SELECT
    util_band,
    COUNT(*) AS customer_count,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM clean), 2) AS pct_customers,
    SUM(SeriousDlqin2yrs) AS defaults,
    ROUND(100.0 * SUM(SeriousDlqin2yrs) / (SELECT SUM(SeriousDlqin2yrs) FROM clean), 2) AS pct_defaults,
    ROUND(100.0 * AVG(SeriousDlqin2yrs), 2) AS default_rate_pct
FROM banded
GROUP BY util_band, sort_order
ORDER BY sort_order;

-- -----------------------------------------------------------------------------
-- STEP 4C: Segmentation by IncomeBand
-- -----------------------------------------------------------------------------
WITH banded AS (
    SELECT
        CASE
            WHEN MonthlyIncome IS NULL THEN 'Unknown'
            WHEN MonthlyIncome < 4000 THEN 'Low (<4k)'
            WHEN MonthlyIncome < 8000 THEN 'Mid (4k-7,999)'
            ELSE 'High (>=8k)'
        END AS income_band,
        CASE
            WHEN MonthlyIncome IS NULL THEN 4
            WHEN MonthlyIncome < 4000 THEN 1
            WHEN MonthlyIncome < 8000 THEN 2
            ELSE 3
        END AS sort_order,
        SeriousDlqin2yrs
    FROM clean
)
SELECT
    income_band,
    COUNT(*) AS customer_count,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM clean), 2) AS pct_customers,
    SUM(SeriousDlqin2yrs) AS defaults,
    ROUND(100.0 * SUM(SeriousDlqin2yrs) / (SELECT SUM(SeriousDlqin2yrs) FROM clean), 2) AS pct_defaults,
    ROUND(100.0 * AVG(SeriousDlqin2yrs), 2) AS default_rate_pct
FROM banded
GROUP BY income_band, sort_order
ORDER BY sort_order;

-- -----------------------------------------------------------------------------
-- STEP 4D: AgeBand x UtilBand Risk Matrix with RANK() Window Function
-- -----------------------------------------------------------------------------
WITH cells AS (
    SELECT
        CASE
            WHEN age BETWEEN 18 AND 29 THEN '18-29'
            WHEN age BETWEEN 30 AND 44 THEN '30-44'
            WHEN age BETWEEN 45 AND 59 THEN '45-59'
            ELSE '60+'
        END AS age_band,
        CASE
            WHEN RevolvingUtilizationOfUnsecuredLines < 0.30 THEN '<30%'
            WHEN RevolvingUtilizationOfUnsecuredLines < 0.70 THEN '30-70%'
            WHEN RevolvingUtilizationOfUnsecuredLines <= 1.00 THEN '70-100%'
            ELSE '>100%'
        END AS util_band,
        SeriousDlqin2yrs
    FROM clean
),
agg AS (
    SELECT
        age_band,
        util_band,
        COUNT(*) AS customer_count,
        SUM(SeriousDlqin2yrs) AS defaults,
        ROUND(100.0 * AVG(SeriousDlqin2yrs), 2) AS default_rate_pct
    FROM cells
    GROUP BY age_band, util_band
)
SELECT
    age_band,
    util_band,
    customer_count,
    defaults,
    default_rate_pct,
    RANK() OVER (ORDER BY default_rate_pct DESC) AS risk_rank
FROM agg
ORDER BY risk_rank;

-- -----------------------------------------------------------------------------
-- STEP 4E: Mutually Exclusive Delinquency Ladder (Worst Historical Tier)
-- -----------------------------------------------------------------------------
WITH ladder AS (
    SELECT
        CASE
            WHEN NumberOfTimes90DaysLate > 0 THEN '4. 90+ days late'
            WHEN NumberOfTime60_89DaysPastDueNotWorse > 0 THEN '3. 60-89 days (no 90+)'
            WHEN NumberOfTime30_59DaysPastDueNotWorse > 0 THEN '2. 30-59 days only'
            ELSE '1. None'
        END AS delinquency_tier,
        SeriousDlqin2yrs
    FROM clean
)
SELECT
    delinquency_tier,
    COUNT(*) AS customer_count,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM clean), 2) AS pct_customers,
    SUM(SeriousDlqin2yrs) AS defaults,
    ROUND(100.0 * AVG(SeriousDlqin2yrs), 2) AS default_rate_pct
FROM ladder
GROUP BY delinquency_tier
ORDER BY delinquency_tier;

-- -----------------------------------------------------------------------------
-- STEP 5: Driver Ranking via Information Value (IV) Across All 10 Features
-- Information Value (IV) measures how strongly a feature separates defaulting
-- customers from non-defaulting customers across its bins in one score.
-- Continuous columns use deciles (plus 'Missing' for NULLs); count columns use 0, 1, 2, 3+.
-- -----------------------------------------------------------------------------
WITH totals AS (
    SELECT
        SUM(SeriousDlqin2yrs) * 1.0 AS total_bad,
        SUM(1 - SeriousDlqin2yrs) * 1.0 AS total_good
    FROM clean
),
util_bins AS (
    SELECT 'RevolvingUtilizationOfUnsecuredLines' AS feature,
           'D' || NTILE(10) OVER (ORDER BY RevolvingUtilizationOfUnsecuredLines) AS bin,
           SeriousDlqin2yrs AS y
    FROM clean
),
age_bins AS (
    SELECT 'age' AS feature,
           'D' || NTILE(10) OVER (ORDER BY age) AS bin,
           SeriousDlqin2yrs AS y
    FROM clean
),
debt_bins AS (
    SELECT 'DebtRatio' AS feature,
           'D' || NTILE(10) OVER (ORDER BY DebtRatio) AS bin,
           SeriousDlqin2yrs AS y
    FROM clean
),
inc_non_null AS (
    SELECT MonthlyIncome, SeriousDlqin2yrs,
           'D' || NTILE(10) OVER (ORDER BY MonthlyIncome) AS bin
    FROM clean
    WHERE MonthlyIncome IS NOT NULL
),
inc_bins AS (
    SELECT 'MonthlyIncome' AS feature, bin, SeriousDlqin2yrs AS y FROM inc_non_null
    UNION ALL
    SELECT 'MonthlyIncome' AS feature, 'Missing' AS bin, SeriousDlqin2yrs AS y
    FROM clean WHERE MonthlyIncome IS NULL
),
late_90_bins AS (
    SELECT 'NumberOfTimes90DaysLate' AS feature,
           CASE WHEN NumberOfTimes90DaysLate >= 3 THEN '3+' ELSE CAST(NumberOfTimes90DaysLate AS TEXT) END AS bin,
           SeriousDlqin2yrs AS y
    FROM clean
),
late_30_bins AS (
    SELECT 'NumberOfTime30_59DaysPastDueNotWorse' AS feature,
           CASE WHEN NumberOfTime30_59DaysPastDueNotWorse >= 3 THEN '3+' ELSE CAST(NumberOfTime30_59DaysPastDueNotWorse AS TEXT) END AS bin,
           SeriousDlqin2yrs AS y
    FROM clean
),
late_60_bins AS (
    SELECT 'NumberOfTime60_89DaysPastDueNotWorse' AS feature,
           CASE WHEN NumberOfTime60_89DaysPastDueNotWorse >= 3 THEN '3+' ELSE CAST(NumberOfTime60_89DaysPastDueNotWorse AS TEXT) END AS bin,
           SeriousDlqin2yrs AS y
    FROM clean
),
open_credit_bins AS (
    SELECT 'NumberOfOpenCreditLinesAndLoans' AS feature,
           CASE WHEN NumberOfOpenCreditLinesAndLoans >= 3 THEN '3+' ELSE CAST(NumberOfOpenCreditLinesAndLoans AS TEXT) END AS bin,
           SeriousDlqin2yrs AS y
    FROM clean
),
real_estate_bins AS (
    SELECT 'NumberRealEstateLoansOrLines' AS feature,
           CASE WHEN NumberRealEstateLoansOrLines >= 3 THEN '3+' ELSE CAST(NumberRealEstateLoansOrLines AS TEXT) END AS bin,
           SeriousDlqin2yrs AS y
    FROM clean
),
dep_bins AS (
    SELECT 'dependents' AS feature,
           CASE WHEN dependents >= 3 THEN '3+' ELSE CAST(dependents AS TEXT) END AS bin,
           SeriousDlqin2yrs AS y
    FROM clean
),
all_bins AS (
    SELECT * FROM util_bins
    UNION ALL SELECT * FROM age_bins
    UNION ALL SELECT * FROM debt_bins
    UNION ALL SELECT * FROM inc_bins
    UNION ALL SELECT * FROM late_90_bins
    UNION ALL SELECT * FROM late_30_bins
    UNION ALL SELECT * FROM late_60_bins
    UNION ALL SELECT * FROM open_credit_bins
    UNION ALL SELECT * FROM real_estate_bins
    UNION ALL SELECT * FROM dep_bins
),
bin_stats AS (
    SELECT
        feature,
        bin,
        MAX(SUM(y) * 1.0, 0.5) / (SELECT total_bad FROM totals) AS dist_bad,
        MAX(SUM(1 - y) * 1.0, 0.5) / (SELECT total_good FROM totals) AS dist_good
    FROM all_bins
    GROUP BY feature, bin
),
iv_summary AS (
    SELECT
        feature,
        ROUND(SUM((dist_good - dist_bad) * LN(dist_good / dist_bad)), 4) AS iv_score
    FROM bin_stats
    GROUP BY feature
)
SELECT
    RANK() OVER (ORDER BY iv_score DESC) AS iv_rank,
    feature,
    iv_score,
    CASE
        WHEN iv_score >= 0.30 THEN 'Strong'
        WHEN iv_score >= 0.10 THEN 'Medium'
        ELSE 'Weak'
    END AS predictive_strength
FROM iv_summary
ORDER BY iv_rank;

-- -----------------------------------------------------------------------------
-- STEP 6: Early-Warning Policy Comparison (5 Rules)
-- Recommended rule: Util > 70% AND any past-due (~8.38% flagged, ~44.46%
-- defaults captured, ~35.00% precision, ~5.30x lift vs 6.60% baseline).
-- -----------------------------------------------------------------------------
WITH base AS (
    SELECT
        COUNT(*) * 1.0 AS total_customers,
        SUM(SeriousDlqin2yrs) * 1.0 AS total_defaults,
        AVG(SeriousDlqin2yrs) AS baseline_rate
    FROM clean
),
flags AS (
    SELECT
        SeriousDlqin2yrs,
        CASE WHEN RevolvingUtilizationOfUnsecuredLines > 1.0 THEN 1 ELSE 0 END AS r1_util_gt_100,
        CASE WHEN NumberOfTimes90DaysLate > 0 THEN 1 ELSE 0 END AS r2_late_90_plus,
        CASE
            WHEN RevolvingUtilizationOfUnsecuredLines > 0.70
             AND (NumberOfTime30_59DaysPastDueNotWorse > 0
                  OR NumberOfTime60_89DaysPastDueNotWorse > 0
                  OR NumberOfTimes90DaysLate > 0)
            THEN 1 ELSE 0
        END AS r3_util_gt_70_and_any_pd,
        CASE
            WHEN RevolvingUtilizationOfUnsecuredLines > 0.70
              OR NumberOfTimes90DaysLate > 0
            THEN 1 ELSE 0
        END AS r4_util_gt_70_or_90_plus,
        CASE
            WHEN RevolvingUtilizationOfUnsecuredLines > 0.70
              OR NumberOfTime30_59DaysPastDueNotWorse > 0
              OR NumberOfTime60_89DaysPastDueNotWorse > 0
              OR NumberOfTimes90DaysLate > 0
            THEN 1 ELSE 0
        END AS r5_util_gt_70_or_any_pd
    FROM clean
),
rule_rows AS (
    SELECT 1 AS rule_order, 'Util > 100%' AS rule_name, r1_util_gt_100 AS flagged, SeriousDlqin2yrs FROM flags
    UNION ALL
    SELECT 2, '90+ late history', r2_late_90_plus, SeriousDlqin2yrs FROM flags
    UNION ALL
    SELECT 3, 'Util > 70% AND any past-due', r3_util_gt_70_and_any_pd, SeriousDlqin2yrs FROM flags
    UNION ALL
    SELECT 4, 'Util > 70% OR 90+ late', r4_util_gt_70_or_90_plus, SeriousDlqin2yrs FROM flags
    UNION ALL
    SELECT 5, 'Util > 70% OR any past-due', r5_util_gt_70_or_any_pd, SeriousDlqin2yrs FROM flags
)
SELECT
    r.rule_order,
    r.rule_name,
    SUM(r.flagged) AS flagged_customers,
    ROUND(100.0 * SUM(r.flagged) / (SELECT total_customers FROM base), 2) AS pct_customers_flagged,
    SUM(CASE WHEN r.flagged = 1 THEN r.SeriousDlqin2yrs ELSE 0 END) AS defaults_captured,
    ROUND(100.0 * SUM(CASE WHEN r.flagged = 1 THEN r.SeriousDlqin2yrs ELSE 0 END) / (SELECT total_defaults FROM base), 2) AS pct_defaults_captured,
    ROUND(100.0 * SUM(CASE WHEN r.flagged = 1 THEN r.SeriousDlqin2yrs ELSE 0 END) / SUM(r.flagged), 2) AS precision_pct,
    ROUND((1.0 * SUM(CASE WHEN r.flagged = 1 THEN r.SeriousDlqin2yrs ELSE 0 END) / SUM(r.flagged)) / (SELECT baseline_rate FROM base), 2) AS lift_vs_baseline,
    CASE WHEN r.rule_order = 3 THEN 'Recommended' ELSE '' END AS recommendation
FROM rule_rows r
GROUP BY r.rule_order, r.rule_name
ORDER BY r.rule_order;
