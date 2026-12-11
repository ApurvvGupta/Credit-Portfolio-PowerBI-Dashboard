# Interview Preparation Notes (Plain English Q&A)

This guide helps you explain every number, formula, and business decision in **Customer Portfolio Insights & KPI Dashboard** clearly during a Data Analyst or Product Intern interview.

---

## 1. Walk me through the project in 30 seconds.

"I analyzed 150,000 consumer credit accounts from Kaggle's *Give Me Some Credit* dataset using SQLite, Python, Excel, and Power BI. First, I audited and cleaned out 270 broken records (an invalid `age = 0` row and 269 rows with bureau error codes `96/98`), leaving 149,730 clean accounts with a 6.60% default rate. Next, I built 8 core portfolio KPIs, segmented risk across age, credit utilisation, income, and delinquency history, and ranked all 10 features using Information Value. The key insight was that borrowers above 70% credit utilisation make up only 19.82% of accounts but drive 58.78% of all defaults. Finally, I tested 5 early-warning rules and recommended flagging `Util > 70% AND any past-due`, which targets just 8.38% of accounts while capturing 44.46% of all defaults at 5.30x lift."

---

## 2. What does each of the 8 KPIs mean in plain business terms?

1. **Total Customers (`149,730`):** Active accounts remaining after data cleaning (`150,000` raw minus `270` invalid/error rows).
2. **Default Rate (`6.60%`):** Share of borrowers (`9,879` accounts) who hit 90+ days past due within 2 years (`SeriousDlqin2yrs = 1`). This is our baseline loss rate.
3. **30-59 Day Late Rate (`15.84%`):** Share of customers who have slipped 1 to 2 months behind at least once (`23,712` accounts). It is our broadest early sign of payment stress.
4. **60-89 Day Late Rate (`4.90%`):** Share of customers who fell 2 to 3 months behind (`7,335` accounts), showing deeper financial strain.
5. **90+ Day Late Rate (`5.39%`):** Share of customers who already had a severe 90+ day delinquency in prior history (`8,069` accounts).
6. **Avg Utilisation Capped at 100% (`31.80%`):** Average share of credit limits used across customers. We cap each customer at 100% (`1.0`) because 241 data-entry outliers (`>10x`) pull the raw average up to `6.06` (`606%`), which is meaningless.
7. **Median Debt Ratio (`0.37`):** Monthly debt payments divided by monthly income for the typical middle borrower (`37%` of income goes to debt).
8. **Avg Monthly Income (`$6,675`):** Mean gross monthly income across the `120,120` customers who reported income (excluding `29,610` NULLs). The median is `$5,400`, showing a few high earners pull the average up.

---

## 3. Why did you use the Median (`0.37`) instead of the Mean (`353.63`) for `DebtRatio`?

During the SQL audit (`sql/01_data_quality_audit.sql`), I split customers into three income groups:
- **Positive Income (`118,493` rows):** Median `DebtRatio` is **`0.29`** and mean is **`5.30`** (only `4.82%` are above `1.0`).
- **Missing Income (`29,610` rows):** Median `DebtRatio` jumps to **`1,170.0`** and mean is **`1,680.18`** (`94.14%` above `1.0`).
- **Zero Income (`1,627` rows):** Median `DebtRatio` jumps to **`939.0`** and mean is **`1,580.34`** (`93.48%` above `1.0`).

**Why?** When monthly income is missing or zero, the system cannot divide by zero or NULL, so it stores the **raw monthly dollar debt** (like `$1,170` per month) inside the `DebtRatio` column instead of an actual ratio. Mixing dollar amounts with ratios blows up the overall mean to `353.63`. Because 79% of accounts have positive income with ratios under 1.0, the **median (`0.37`)** stays anchored in the true ratio group and represents a typical borrower accurately.

*(Same logic for Utilisation `>10x`: `1.0-10.0` defaults at `39.61%`, which is genuine over-limit stress, whereas the `241` rows above `10.0` default at `7.05%`, almost the same as normal `<=1.0` accounts at `5.90%`. That proves `>10x` rows are denominator/limit recording errors, so we cap at `1.0` for averages.)*

---

## 4. How did you build the customer segments and why use `RANK()`?

- **Clean Banding Rules:**
  - `AgeBand`: `18-29`, `30-44`, `45-59`, `60+`
  - `UtilBand`: `<30%`, `30-70%`, `70-100%`, `>100%`
  - `IncomeBand`: `Low (<4k)`, `Mid (4k-7,999)`, `High (>=8k)`, `Unknown` (never guessed or zero-filled NULL income!)
  - `DelinquencyTier`: Mutually exclusive worst history (`None`, `30-59 only`, `60-89 (no 90+)`, `90+ days late`) so every borrower sits in exactly one bucket.
- **Why `RANK()` Window Function:** Instead of sorting 16 cells of the `AgeBand x UtilBand` matrix manually, `RANK() OVER (ORDER BY default_rate_pct DESC)` automatically assigns risk rank `1` to `30-44` x `>100%` (`40.52%` default rate) down to rank `16` for `60+` x `<30%` (`1.38%` default rate). It makes the highest-risk intersections instantly queryable in SQL.
- **Sorting in Power BI:** Because text labels sort alphabetically (`"<30%"` vs `">100%"` or `"High"` before `"Low"`), I added integer sort columns (`AgeBandSort`, `UtilBandSort`, `IncomeBandSort`) in `power_query.m` and used Power BI's **Sort by Column** feature.

---

## 5. What do Information Value (IV) and Lift mean in plain English?

- **Information Value (IV):** A single number that measures how well a variable separates defaulters from non-defaulters across all its bins (`Weak < 0.10`, `Medium 0.10-0.30`, `Strong >= 0.30`).
  - Our top 4 features are all **Strong**: Credit Utilisation (`1.09`), 90+ days late (`0.85`), 30-59 days late (`0.73`), and 60-89 days late (`0.57`). Age is **Medium** (`0.25`), while DebtRatio, Income, Open Lines, Real Estate Loans, and Dependents are **Weak** (`<0.09`).
- **Lift:** How many times riskier a flagged group is compared to the whole portfolio average (`6.60%`).
  - If a rule has `35.00%` precision (default rate among flagged accounts), `Lift = 35.00% / 6.60% = 5.30x`. That means flagged customers are **5.3 times more likely to default** than an average customer.

---

## 6. Why is `Util > 70% AND any past-due` the best rule (Impact vs Effort)?

In real business operations, calling or reviewing customers costs staff time and risks annoying good users (false positives). Look at the trade-off across all 5 rules:
- **Too narrow (`Util > 100%`):** Flags only `2.22%` of users (low effort), but misses `87.48%` of all defaults (low impact).
- **Reactive (`90+ late history`):** High precision (`41.21%`), captures `33.66%` of losses, but waits until the customer is already severely delinquent.
- **Too noisy (`Util > 70% OR any past-due`):** Catches `81.28%` of defaults, but flags **`31.54%` of the entire customer base** (`47,222` people!), where 83% of flagged customers will NOT default (`17.00%` precision).
- **Sweet spot (`Util > 70% AND any past-due`):** Flags just **`8.38%`** of accounts (`12,549` customers) and captures **`44.46%`** of all defaults (`4,392` losses) with **`35.00%`** precision (**`5.30x` lift**). It captures nearly half the portfolio's losses with less than one-tenth of the operational workload.

---

## 7. How does this apply to a Consumer App or Product Analytics role?

Even though this dataset is banking/credit, the exact same analytics workflow solves consumer product problems like **churn prevention**, **power-user discovery**, and **subscription retention**:

1. **Finding At-Risk / Churning Users (instead of Defaults):**
   - Replace *credit utilisation* with **usage intensity drop** (e.g., weekly active sessions dropping >70% from peak) and *past-due count* with **friction signals** (failed payments, support tickets, or notification opt-outs).
   - Just like `Util > 70% AND any past-due`, combining **2 signals (`AND` rule)** lets a Product Manager trigger retention offers or lifecycle emails to the top ~8% most at-risk users, catching ~45% of churn without spamming happy users.
2. **Finding High-Value Users:**
   - Replace risk segmentation (`AgeBand x UtilBand`) with **cohort x engagement depth** (e.g., acquisition cohort x feature adoption tier) using `RANK()` and Power BI heatmaps to spot which user segments convert to paid tiers at 5x baseline lift.
3. **Catching Broken Product Metrics:**
   - Just like `DebtRatio` broke when income was missing, product metrics like *average session length* or *average time-to-checkout* get distorted by bots, background tabs, or null user IDs. Always inspect distributions by subgroup and use **medians** or **capped metrics** before putting KPIs on an executive dashboard.
