"""
Step 9: Build 1-Page Executive Insights Brief (reports/insights_brief.pdf)
------------------------------------------------------------------------
Creates a single-page PDF executive brief combining:
  - Recommendation first (early-warning rule: Util > 70% AND any past-due)
  - 4 headline metric cards (150K records, 8 KPIs, 20% -> 59% losses, 8.4% -> 44% captured)
  - 2 embedded portfolio charts (01_utilization_delinquency_cliff.png, 03_iv_feature_ranking_and_policy.png)
  - 5 short findings in plain English
"""

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.patches as patches
import matplotlib.pyplot as plt

REPO_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = REPO_ROOT / "assets"
OUT_PDF_PATH = REPO_ROOT / "reports" / "insights_brief.pdf"

NAVY = "#0F172A"
SLATE = "#475569"
TEAL = "#0D9488"
TEAL_BG = "#CCFBF1"
CARD_BG = "#F8FAFC"
BORDER = "#CBD5E1"


def draw_kpi_card(ax, x, y, w, h, value: str, label: str, sub: str):
    """Draw a rounded KPI summary card using normalized figure coordinates."""
    box = patches.FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.008,rounding_size=0.012",
        facecolor=CARD_BG, edgecolor=BORDER, linewidth=1.0,
        transform=ax.transAxes,
    )
    ax.add_patch(box)
    ax.text(x + w / 2, y + h * 0.68, value, ha="center", va="center", fontsize=13.5, fontweight="bold", color=NAVY, transform=ax.transAxes)
    ax.text(x + w / 2, y + h * 0.36, label, ha="center", va="center", fontsize=8.3, fontweight="bold", color=TEAL, transform=ax.transAxes)
    ax.text(x + w / 2, y + h * 0.14, sub, ha="center", va="center", fontsize=7.2, color=SLATE, transform=ax.transAxes)


def main() -> None:
    chart1_path = ASSETS_DIR / "01_utilization_delinquency_cliff.png"
    chart3_path = ASSETS_DIR / "03_iv_feature_ranking_and_policy.png"
    for p in (chart1_path, chart3_path):
        if not p.exists():
            raise FileNotFoundError(f"Missing {p}. Run scripts/build_visual_assets.py first.")

    fig = plt.figure(figsize=(8.5, 11.0), dpi=200)
    fig.patch.set_facecolor("white")

    # Full-page canvas axes for clean absolute positioning on 1 page
    ax = fig.add_axes([0, 0, 1, 1])
    ax.axis("off")

    # Header banner
    header = patches.Rectangle((0.0, 0.915), 1.0, 0.085, facecolor=NAVY, transform=ax.transAxes)
    ax.add_patch(header)
    ax.text(0.04, 0.966, "Customer Portfolio Insights & KPI Dashboard", fontsize=16, fontweight="bold", color="white", transform=ax.transAxes)
    ax.text(0.04, 0.934, "One-Page Executive Brief | Consumer Credit Portfolio (150,000 Raw -> 149,730 Clean Borrowers)", fontsize=9.2, color="#CBD5E1", transform=ax.transAxes)

    # Recommendation First Callout
    rec_box = patches.FancyBboxPatch(
        (0.04, 0.812), 0.92, 0.082,
        boxstyle="round,pad=0.008,rounding_size=0.01",
        facecolor=TEAL_BG, edgecolor=TEAL, linewidth=1.4,
        transform=ax.transAxes,
    )
    ax.add_patch(rec_box)
    ax.text(
        0.055, 0.873,
        "PRIMARY RECOMMENDATION: Deploy Early-Warning Rule (Util > 70% AND Any Past-Due History)",
        fontsize=9.5, fontweight="bold", color=NAVY, transform=ax.transAxes,
    )
    ax.text(
        0.055, 0.837,
        "Flagging borrowers with >70% utilisation AND any prior delinquency targets 8.38% of accounts (12,549)\n"
        "while capturing 44.46% of all 2-year defaults (4,392 losses) at 35.00% precision and 5.30x lift.",
        fontsize=8.0, color="#1E293B", va="center", transform=ax.transAxes,
    )

    # 4 Headline KPI Cards
    cards = [
        ("150K -> 149.7K", "Cleaned Portfolio", "270 bad/error rows removed"),
        ("8 Core KPIs", "6.60% Default Rate", "31.8% cap util | 0.37 med debt"),
        ("20% -> 59%", "Loss Concentration", "19.8% >70% util = 58.8% losses"),
        ("8.4% -> 44%", "Best Rule Capture", "5.30x lift on 12,549 flags"),
    ]
    card_w = 0.212
    gap = 0.024
    start_x = 0.04
    for i, (val, lbl, sub) in enumerate(cards):
        draw_kpi_card(ax, start_x + i * (card_w + gap), 0.703, card_w, 0.086, val, lbl, sub)

    # 2 Embedded Charts
    ax.text(0.04, 0.675, "Portfolio Visual Evidence", fontsize=10.5, fontweight="bold", color=NAVY, transform=ax.transAxes)

    img1 = mpimg.imread(chart1_path)
    ax_img1 = fig.add_axes([0.04, 0.460, 0.92, 0.205])
    ax_img1.imshow(img1)
    ax_img1.axis("off")

    img3 = mpimg.imread(chart3_path)
    ax_img3 = fig.add_axes([0.04, 0.245, 0.92, 0.205])
    ax_img3.imshow(img3)
    ax_img3.axis("off")

    # 5 Short Findings in Plain English
    ax.text(0.04, 0.218, "5 Key Findings in Plain English", fontsize=10.5, fontweight="bold", color=NAVY, transform=ax.transAxes)
    findings = [
        "1. Utilisation risk cliff: Customers using >100% of credit limits default at 37.25%, nearly 17x higher than <30% users (2.22%).",
        "2. 20% drive 59% of losses: Borrowers above 70% utilisation (19.82% of accounts) generate 58.78% of defaults (5,807 of 9,879).",
        "3. Past-due ladder escalates sharply: Default rates rise from 2.73% (none) to 11.99% (30-59d), 25.50% (60-89d), and 41.21% (90+d).",
        "4. Age x Utilisation shows a 29x spread: Ages 30-44 over 100% util default at 40.52% vs 1.38% for ages 60+ under 30% util.",
        "5. Audit prevents broken KPIs: Missing/zero-income DebtRatio holds dollars (use median 0.37, not mean 353.63); cap util at 100%.",
    ]
    y_cursor = 0.188
    for line in findings:
        ax.text(0.04, y_cursor, line, fontsize=7.8, color="#1E293B", transform=ax.transAxes)
        y_cursor -= 0.032

    ax.text(
        0.04, 0.015,
        "Built with SQLite, Python, openpyxl, Matplotlib, and Power BI (DAX + Power Query) | Dataset: Kaggle Give Me Some Credit",
        fontsize=7.5, color=SLATE, transform=ax.transAxes,
    )

    OUT_PDF_PATH.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT_PDF_PATH, format="pdf")
    plt.close(fig)
    print(f"Saved 1-page insights brief to {OUT_PDF_PATH}")


if __name__ == "__main__":
    main()
