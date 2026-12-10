// =============================================================================
// Customer Portfolio Insights & KPI Dashboard
// Power Query (M) Script for Power BI Desktop
// =============================================================================
// Instructions:
//   1. In Power BI Desktop, go to Home -> Get Data -> Blank Query -> Advanced Editor.
//   2. Paste this entire script and update CsvFilePath to your local path to
//      data\clean_credit.csv (for example: "D:\Credit-Portfolio-PowerBI-Dashboard\data\clean_credit.csv").
//   3. Click Done, rename the query to "clean_credit", and Close & Apply.
// =============================================================================

let
    // Update this path if your repository is stored in a different folder
    CsvFilePath = "D:\Credit-Portfolio-PowerBI-Dashboard\data\clean_credit.csv",

    // 1. Load clean_credit.csv exported by scripts/run_cleaning.py
    Source = Csv.Document(
        File.Contents(CsvFilePath),
        [Delimiter = ",", Columns = 14, Encoding = 65001, QuoteStyle = QuoteStyle.None]
    ),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),

    // 2. Set explicit column data types (blank strings in nullable columns become null)
    TypedColumns = Table.TransformColumnTypes(
        PromotedHeaders,
        {
            {"CustomerID", Int64.Type},
            {"SeriousDlqin2yrs", Int64.Type},
            {"RevolvingUtilizationOfUnsecuredLines", type number},
            {"age", Int64.Type},
            {"NumberOfTime30_59DaysPastDueNotWorse", Int64.Type},
            {"DebtRatio", type number},
            {"MonthlyIncome", type number},
            {"NumberOfOpenCreditLinesAndLoans", Int64.Type},
            {"NumberOfTimes90DaysLate", Int64.Type},
            {"NumberRealEstateLoansOrLines", Int64.Type},
            {"NumberOfTime60_89DaysPastDueNotWorse", Int64.Type},
            {"NumberOfDependents", Int64.Type},
            {"income_missing", Int64.Type},
            {"dependents", Int64.Type}
        }
    ),

    // 3. Add AgeBand and AgeBandSort
    AddedAgeBand = Table.AddColumn(
        TypedColumns,
        "AgeBand",
        each
            if [age] <= 29 then "18-29"
            else if [age] <= 44 then "30-44"
            else if [age] <= 59 then "45-59"
            else "60+",
        type text
    ),
    AddedAgeBandSort = Table.AddColumn(
        AddedAgeBand,
        "AgeBandSort",
        each
            if [age] <= 29 then 1
            else if [age] <= 44 then 2
            else if [age] <= 59 then 3
            else 4,
        Int64.Type
    ),

    // 4. Add UtilBand and UtilBandSort
    AddedUtilBand = Table.AddColumn(
        AddedAgeBandSort,
        "UtilBand",
        each
            if [RevolvingUtilizationOfUnsecuredLines] < 0.30 then "<30%"
            else if [RevolvingUtilizationOfUnsecuredLines] < 0.70 then "30-70%"
            else if [RevolvingUtilizationOfUnsecuredLines] <= 1.00 then "70-100%"
            else ">100%",
        type text
    ),
    AddedUtilBandSort = Table.AddColumn(
        AddedUtilBand,
        "UtilBandSort",
        each
            if [RevolvingUtilizationOfUnsecuredLines] < 0.30 then 1
            else if [RevolvingUtilizationOfUnsecuredLines] < 0.70 then 2
            else if [RevolvingUtilizationOfUnsecuredLines] <= 1.00 then 3
            else 4,
        Int64.Type
    ),

    // 5. Add IncomeBand and IncomeBandSort
    AddedIncomeBand = Table.AddColumn(
        AddedUtilBandSort,
        "IncomeBand",
        each
            if [MonthlyIncome] = null then "Unknown"
            else if [MonthlyIncome] < 4000 then "Low (<4k)"
            else if [MonthlyIncome] < 8000 then "Mid (4k-7,999)"
            else "High (>=8k)",
        type text
    ),
    AddedIncomeBandSort = Table.AddColumn(
        AddedIncomeBand,
        "IncomeBandSort",
        each
            if [MonthlyIncome] = null then 4
            else if [MonthlyIncome] < 4000 then 1
            else if [MonthlyIncome] < 8000 then 2
            else 3,
        Int64.Type
    ),

    // 6. Add mutually exclusive DelinquencyTier and sort order for slicer filtering
    AddedDelinquencyTier = Table.AddColumn(
        AddedIncomeBandSort,
        "DelinquencyTier",
        each
            if [NumberOfTimes90DaysLate] > 0 then "90+ days late"
            else if [NumberOfTime60_89DaysPastDueNotWorse] > 0 then "60-89 (no 90+)"
            else if [NumberOfTime30_59DaysPastDueNotWorse] > 0 then "30-59 only"
            else "None",
        type text
    ),
    AddedDelinquencySort = Table.AddColumn(
        AddedDelinquencyTier,
        "DelinquencyTierSort",
        each
            if [NumberOfTimes90DaysLate] > 0 then 4
            else if [NumberOfTime60_89DaysPastDueNotWorse] > 0 then 3
            else if [NumberOfTime30_59DaysPastDueNotWorse] > 0 then 2
            else 1,
        Int64.Type
    )
in
    AddedDelinquencySort
