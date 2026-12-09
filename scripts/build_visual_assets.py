"""
Step 8: Build Portfolio Visual Assets (assets/*.png)
--------------------------------------------------
Generates 4 clean, interview-ready PNG charts from data/clean_credit.csv:
  1. 01_utilization_delinquency_cliff.png  (Utilisation "risk cliff" + delinquency ladder)
  2. 02_age_util_risk_heatmap.png          (AgeBand x UtilBand default-rate heatmap)
  3. 03_iv_feature_ranking_and_policy.png  (Information Value ranking + 5-rule comparison)
  4. 04_data_quality_anomalies.png         (DebtRatio distortion + >10x util artifacts)
"""

import math
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
CLEAN_CSV_PATH = REPO_ROOT / "data" / "clean_credit.csv"
ASSETS_DIR = REPO_ROOT / "assets"

NAVY = "#1E293B"
SLATE = "#64748B"
TEAL = "#0D9488"
AMBER = "#D97706"
CORAL = "#DC2626"
LIGHT_BG = "#F8FAFC"


def style_axes(ax):
    """Apply clean minimal chart styling without clutter."""
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#CBD5E1")
    ax.spines["bottom"].set_color("#CBD5E1")
    ax.tick_params(colors="#334155", labelsize=9.5)


def prepare_data() -> pd.DataFrame:
    df = pd.read_csv(CLEAN_CSV_PATH)
    df["AgeBand"] = pd.cut(
        df["age"],
        bins=[17, 29, 44, 59, 200],
        labels=["18-29", "30-44", "45-59", "60+"],
    )
    df["UtilBand"] = np.where(
        df["RevolvingUtilizationOfUnsecuredLines"] < 0.30, "<30%",
        np.where(
            df["RevolvingUtilizationOfUnsecuredLines"] < 0.70, "30-70%",
            np.where(df["RevolvingUtilizationOfUnsecuredLines"] <= 1.00, "70-100%", ">100%"),
        ),
    )
    df["DelinquencyTier"] = np.where(
        df["NumberOfTimes90DaysLate"] > 0, "90+ days late",
        np.where(
            df["NumberOfTime60_89DaysPastDueNotWorse"] > 0, "60-89 (no 90+)",
            np.where(df["NumberOfTime30_59DaysPastDueNotWorse"] > 0, "30-59 only", "None"),
        ),
    )
    return df


def chart_01_utilization_cliff(df: pd.DataFrame) -> Path:
    """Chart 01: Revolving utilisation risk cliff + mutually exclusive delinquency ladder."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.4), dpi=220)
    fig.patch.set_facecolor("white")

    # Left panel: Utilisation bands
    ub_order = ["<30%", "30-70%", "70-100%", ">100%"]
    ub_stats = (
        df.groupby("UtilBand")["SeriousDlqin2yrs"]
        .agg(["count", "sum", "mean"])
        .reindex(ub_order)
    )
    colors_1 = [TEAL, "#3B82F6", AMBER, CORAL]
    bars1 = ax1.bar(ub_order, ub_stats["mean"] * 100, color=colors_1, width=0.58)
    ax1.axhline(
        df["SeriousDlqin2yrs"].mean() * 100,
        color=SLATE, linestyle="--", linewidth=1.3,
        label="Portfolio Avg (6.60%)",
    )
    ax1.legend(loc="upper left", frameon=True, fontsize=8.8)

    for bar, (_, row) in zip(bars1, ub_stats.iterrows()):
        h = bar.get_height()
        pct_cust = row["count"] / len(df) * 100
        pct_loss = row["sum"] / df["SeriousDlqin2yrs"].sum() * 100
        ax1.text(
            bar.get_x() + bar.get_width() / 2,
            h + 0.9,
            f"{h:.2f}%\n({pct_cust:.1f}% accts | {pct_loss:.1f}% losses)",
            ha="center", va="bottom", fontsize=8.0, color=NAVY, fontweight="bold",
        )

    ax1.set_ylim(0, 46)
    ax1.set_title("Revolving Utilisation Risk Cliff", fontsize=12.5, fontweight="bold", color=NAVY, pad=12)
    ax1.set_ylabel("2-Year Default Rate (%)", fontsize=10, color=NAVY)
    ax1.set_xlabel("Credit Utilisation Band", fontsize=10, color=NAVY)
    style_axes(ax1)

    # Right panel: Delinquency ladder
    dl_order = ["None", "30-59 only", "60-89 (no 90+)", "90+ days late"]
    dl_stats = (
        df.groupby("DelinquencyTier")["SeriousDlqin2yrs"]
        .agg(["count", "mean"])
        .reindex(dl_order)
    )
    colors_2 = [TEAL, "#3B82F6", AMBER, CORAL]
    bars2 = ax2.bar(dl_order, dl_stats["mean"] * 100, color=colors_2, width=0.58)
    for bar, (_, row) in zip(bars2, dl_stats.iterrows()):
        h = bar.get_height()
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            h + 0.9,
            f"{h:.2f}%\n(n={int(row['count']):,})",
            ha="center", va="bottom", fontsize=8.4, color=NAVY, fontweight="bold",
        )

    ax2.set_ylim(0, 49)
    ax2.set_title("Mutually Exclusive Delinquency Escalation Ladder", fontsize=12.5, fontweight="bold", color=NAVY, pad=12)
    ax2.set_ylabel("2-Year Default Rate (%)", fontsize=10, color=NAVY)
    ax2.set_xlabel("Worst Historical Past-Due Tier", fontsize=10, color=NAVY)
    style_axes(ax2)

    fig.suptitle(
        "Credit Risk Concentrates Sharply Above 70% Utilisation (19.8% of Customers = 58.8% of Defaults)",
        fontsize=13.5, fontweight="bold", color=NAVY, y=0.98,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    out_path = ASSETS_DIR / "01_utilization_delinquency_cliff.png"
    fig.savefig(out_path, dpi=220)
    plt.close(fig)
    return out_path


def chart_02_age_util_heatmap(df: pd.DataFrame) -> Path:
    """Chart 02: AgeBand x UtilBand default-rate heatmap with counts."""
    age_order = ["18-29", "30-44", "45-59", "60+"]
    util_order = ["<30%", "30-70%", "70-100%", ">100%"]

    rate_mat = (
        df.pivot_table(index="AgeBand", columns="UtilBand", values="SeriousDlqin2yrs", aggfunc="mean", observed=False)
        .reindex(index=age_order, columns=util_order)
        * 100
    )
    cnt_mat = (
        df.pivot_table(index="AgeBand", columns="UtilBand", values="SeriousDlqin2yrs", aggfunc="count", observed=False)
        .reindex(index=age_order, columns=util_order)
    )

    fig, ax = plt.subplots(figsize=(9.5, 5.4), dpi=220)
    fig.patch.set_facecolor("white")

    im = ax.imshow(rate_mat.values, cmap="YlOrRd", aspect="auto", vmin=0, vmax=42)
    ax.set_xticks(range(len(util_order)))
    ax.set_xticklabels(util_order, fontsize=10.5, fontweight="bold", color=NAVY)
    ax.set_yticks(range(len(age_order)))
    ax.set_yticklabels(age_order, fontsize=10.5, fontweight="bold", color=NAVY)
    ax.set_xlabel("Credit Utilisation Band", fontsize=10.5, fontweight="bold", color=NAVY, labelpad=8)
    ax.set_ylabel("Borrower Age Band", fontsize=10.5, fontweight="bold", color=NAVY, labelpad=8)

    for i in range(len(age_order)):
        for j in range(len(util_order)):
            val = rate_mat.iloc[i, j]
            cnt = int(cnt_mat.iloc[i, j])
            txt_color = "white" if val >= 22 else NAVY
            ax.text(
                j, i, f"{val:.2f}%\n(n={cnt:,})",
                ha="center", va="center", color=txt_color, fontsize=9.5, fontweight="bold",
            )

    cbar = fig.colorbar(im, ax=ax, fraction=0.045, pad=0.04)
    cbar.set_label("Default Rate (%)", fontsize=10, color=NAVY)

    ax.set_title(
        "Segment Risk Matrix: AgeBand x UtilBand Default Rates (29.4x Spread Across Cohorts)",
        fontsize=12.5, fontweight="bold", color=NAVY, pad=14,
    )
    fig.tight_layout()
    out_path = ASSETS_DIR / "02_age_util_risk_heatmap.png"
    fig.savefig(out_path, dpi=220)
    plt.close(fig)
    return out_path


def compute_iv_table(df: pd.DataFrame) -> pd.DataFrame:
    """Compute Information Value (IV) matching sql/02_portfolio_analytics.sql."""
    total_bad = (df["SeriousDlqin2yrs"] == 1).sum()
    total_good = (df["SeriousDlqin2yrs"] == 0).sum()

    features = [
        ("Utilisation", "RevolvingUtilizationOfUnsecuredLines", False),
        ("90+ Days Late", "NumberOfTimes90DaysLate", True),
        ("30-59 Days Late", "NumberOfTime30_59DaysPastDueNotWorse", True),
        ("60-89 Days Late", "NumberOfTime60_89DaysPastDueNotWorse", True),
        ("Age", "age", False),
        ("Debt Ratio", "DebtRatio", False),
        ("Monthly Income", "MonthlyIncome", False),
        ("Open Credit Lines", "NumberOfOpenCreditLinesAndLoans", True),
        ("Real Estate Loans", "NumberRealEstateLoansOrLines", True),
        ("Dependents", "dependents", True),
    ]

    records = []
    for label, col, is_count in features:
        s = df[col]
        if is_count:
            bins = np.where(s >= 3, "3+", s.astype(int).astype(str))
        else:
            non_null = s.dropna().sort_values(kind="mergesort")
            dec = pd.Series(np.floor(np.arange(len(non_null)) * 10 / len(non_null)).astype(int) + 1, index=non_null.index)
            bins = pd.Series("Missing", index=s.index)
            bins.loc[dec.index] = "D" + dec.astype(str)

        tmp = pd.DataFrame({"bin": bins, "y": df["SeriousDlqin2yrs"]})
        grp = tmp.groupby("bin")["y"].agg(["count", "sum"])
        grp["good"] = grp["count"] - grp["sum"]
        dist_bad = np.maximum(grp["sum"], 0.5) / total_bad
        dist_good = np.maximum(grp["good"], 0.5) / total_good
        iv = float(((dist_good - dist_bad) * np.log(dist_good / dist_bad)).sum())
        strength = "Strong" if iv >= 0.30 else "Medium" if iv >= 0.10 else "Weak"
        records.append({"feature": label, "iv": iv, "strength": strength})

    return pd.DataFrame(records).sort_values("iv", ascending=True)


def chart_03_iv_and_rules(df: pd.DataFrame) -> Path:
    """Chart 03: Information Value feature ranking and 5 early-warning rule trade-off."""
    iv_df = compute_iv_table(df)

    any_pd = (
        (df["NumberOfTime30_59DaysPastDueNotWorse"] > 0)
        | (df["NumberOfTime60_89DaysPastDueNotWorse"] > 0)
        | (df["NumberOfTimes90DaysLate"] > 0)
    )
    total_def = df["SeriousDlqin2yrs"].sum()
    base_rate = df["SeriousDlqin2yrs"].mean()

    rule_masks = [
        ("Util > 100%", df["RevolvingUtilizationOfUnsecuredLines"] > 1.0),
        ("90+ late history", df["NumberOfTimes90DaysLate"] > 0),
        ("Util > 70% AND any past-due", (df["RevolvingUtilizationOfUnsecuredLines"] > 0.70) & any_pd),
        ("Util > 70% OR 90+ late", (df["RevolvingUtilizationOfUnsecuredLines"] > 0.70) | (df["NumberOfTimes90DaysLate"] > 0)),
        ("Util > 70% OR any past-due", (df["RevolvingUtilizationOfUnsecuredLines"] > 0.70) | any_pd),
    ]
    rule_rows = []
    for name, mask in rule_masks:
        flagged = mask.sum()
        captured = df.loc[mask, "SeriousDlqin2yrs"].sum()
        rule_rows.append({
            "rule": name,
            "pct_flagged": flagged / len(df) * 100,
            "pct_captured": captured / total_def * 100,
            "precision": captured / flagged * 100,
            "lift": (captured / flagged) / base_rate,
        })
    rules_df = pd.DataFrame(rule_rows)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.6), dpi=220)
    fig.patch.set_facecolor("white")

    # Left: IV Horizontal Bar Chart
    bar_colors = [
        CORAL if s == "Strong" else AMBER if s == "Medium" else SLATE
        for s in iv_df["strength"]
    ]
    bars1 = ax1.barh(iv_df["feature"], iv_df["iv"], color=bar_colors, height=0.65)
    ax1.axvline(0.10, color=AMBER, linestyle="--", linewidth=1.1, alpha=0.85, label="Medium (>=0.10)")
    ax1.axvline(0.30, color=CORAL, linestyle="--", linewidth=1.1, alpha=0.85, label="Strong (>=0.30)")
    ax1.legend(loc="lower right", frameon=True, fontsize=8.3)

    for bar, (_, row) in zip(bars1, iv_df.iterrows()):
        ax1.text(
            bar.get_width() + 0.02,
            bar.get_y() + bar.get_height() / 2,
            f"{row['iv']:.3f} ({row['strength']})",
            va="center", fontsize=8.5, color=NAVY, fontweight="bold",
        )
    ax1.set_xlim(0, 1.42)
    ax1.set_title("Feature Predictive Power (Information Value)", fontsize=12, fontweight="bold", color=NAVY, pad=10)
    ax1.set_xlabel("Information Value (IV)", fontsize=10, color=NAVY)
    style_axes(ax1)

    # Right: Rule Comparison (Flagged % vs Captured %)
    y_pos = np.arange(len(rules_df))
    h = 0.36
    ax2.barh(y_pos + h / 2, rules_df["pct_captured"], height=h, color=TEAL, label="% Defaults Captured (Impact)")
    ax2.barh(y_pos - h / 2, rules_df["pct_flagged"], height=h, color="#94A3B8", label="% Customers Flagged (Effort)")

    # Highlight recommended row
    ax2.axhspan(2 - 0.45, 2 + 0.45, color="#CCFBF1", alpha=0.65, zorder=0)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(rules_df["rule"], fontsize=9, fontweight="bold", color=NAVY)
    ax2.invert_yaxis()

    for idx, row in rules_df.iterrows():
        ax2.text(
            row["pct_captured"] + 1.2, idx + h / 2,
            f"{row['pct_captured']:.1f}% ({row['lift']:.2f}x lift)",
            va="center", fontsize=8.2, color=NAVY, fontweight="bold",
        )
        ax2.text(
            row["pct_flagged"] + 1.2, idx - h / 2,
            f"{row['pct_flagged']:.1f}%",
            va="center", fontsize=8.2, color="#475569",
        )

    ax2.set_xlim(0, 114)
    ax2.set_xlabel("Share of Portfolio / Defaults (%)", fontsize=10, color=NAVY)
    ax2.set_title("Early-Warning Rule Comparison", fontsize=12, fontweight="bold", color=NAVY, pad=10)
    ax2.legend(loc="upper right", frameon=True, fontsize=8.5)
    style_axes(ax2)

    fig.suptitle(
        "Utilisation & Past-Due History Dominate IV; Combined Rule Captures 44.5% of Losses on 8.4% Volume",
        fontsize=13, fontweight="bold", color=NAVY, y=0.98,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    out_path = ASSETS_DIR / "03_iv_feature_ranking_and_policy.png"
    fig.savefig(out_path, dpi=220)
    plt.close(fig)
    return out_path


def chart_04_data_quality(df: pd.DataFrame) -> Path:
    """Chart 04: Data quality traps (DebtRatio mean vs median; >10x utilisation artifacts)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2), dpi=220)
    fig.patch.set_facecolor("white")

    # Left: DebtRatio mean vs median across income groups
    grp = np.where(
        df["MonthlyIncome"].isna(), "Missing Income\n(29,610)",
        np.where(df["MonthlyIncome"] == 0, "Zero Income\n(1,627)", "Positive Income\n(118,493)"),
    )
    tmp = pd.DataFrame({"grp": grp, "dr": df["DebtRatio"]})
    order = ["Positive Income\n(118,493)", "Zero Income\n(1,627)", "Missing Income\n(29,610)"]
    stats = tmp.groupby("grp")["dr"].agg(["mean", "median"]).reindex(order)

    x = np.arange(len(order))
    w = 0.36
    b1 = ax1.bar(x - w / 2, stats["mean"], width=w, color=CORAL, label="Mean DebtRatio")
    b2 = ax1.bar(x + w / 2, stats["median"], width=w, color=TEAL, label="Median DebtRatio")

    for bar in b1:
        val = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width() / 2, val + 30, f"{val:,.1f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=CORAL)
    for bar in b2:
        val = bar.get_height()
        label = f"{val:.2f}" if val < 10 else f"{val:,.0f}"
        ax1.text(bar.get_x() + bar.get_width() / 2, val + 30, label, ha="center", va="bottom", fontsize=8.5, fontweight="bold", color=TEAL)

    ax1.set_xticks(x)
    ax1.set_xticklabels(order, fontsize=9.2, color=NAVY, fontweight="bold")
    ax1.set_ylim(0, 1950)
    ax1.set_ylabel("Reported DebtRatio Value", fontsize=10, color=NAVY)
    ax1.set_title("DebtRatio Stores Dollar Debt When Income Is Missing/Zero", fontsize=11.5, fontweight="bold", color=NAVY, pad=10)
    ax1.legend(loc="upper left", frameon=True, fontsize=8.8)
    style_axes(ax1)

    # Right: Utilisation outlier buckets
    ub = np.where(
        df["RevolvingUtilizationOfUnsecuredLines"] <= 1.0, "<= 1.0\n(Normal)",
        np.where(df["RevolvingUtilizationOfUnsecuredLines"] <= 10.0, "1.0 to 10.0\n(Over-limit)", "> 10.0\n(Artifacts)"),
    )
    u_order = ["<= 1.0\n(Normal)", "1.0 to 10.0\n(Over-limit)", "> 10.0\n(Artifacts)"]
    u_stats = pd.DataFrame({"ub": ub, "y": df["SeriousDlqin2yrs"]}).groupby("ub")["y"].agg(["count", "mean"]).reindex(u_order)
    u_colors = [TEAL, CORAL, SLATE]
    b3 = ax2.bar(u_order, u_stats["mean"] * 100, width=0.52, color=u_colors)
    for bar, (_, row) in zip(b3, u_stats.iterrows()):
        h = bar.get_height()
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            h + 0.9,
            f"{h:.2f}%\n(n={int(row['count']):,})",
            ha="center", va="bottom", fontsize=9, fontweight="bold", color=NAVY,
        )

    ax2.set_ylim(0, 47)
    ax2.set_ylabel("2-Year Default Rate (%)", fontsize=10, color=NAVY)
    ax2.set_title("Utilisation >10x Accounts Behave Like Normal Accounts", fontsize=11.5, fontweight="bold", color=NAVY, pad=10)
    style_axes(ax2)

    fig.suptitle(
        "Data Quality Audit: Why We Use Median DebtRatio (0.37) and Cap Utilisation at 100% (31.80%)",
        fontsize=13, fontweight="bold", color=NAVY, y=0.98,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    out_path = ASSETS_DIR / "04_data_quality_anomalies.png"
    fig.savefig(out_path, dpi=220)
    plt.close(fig)
    return out_path


def main() -> None:
    if not CLEAN_CSV_PATH.exists():
        raise FileNotFoundError(f"Missing {CLEAN_CSV_PATH}. Run scripts/run_cleaning.py first.")

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    df = prepare_data()

    outputs = [
        chart_01_utilization_cliff(df),
        chart_02_age_util_heatmap(df),
        chart_03_iv_and_rules(df),
        chart_04_data_quality(df),
    ]
    for path in outputs:
        print(f"Generated chart: {path}")


if __name__ == "__main__":
    main()
