"""Generate publication-quality Matplotlib/Seaborn PNGs and interactive Plotly HTML charts."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import seaborn as sns

from scripts.config import TRANSFORMED_CSV_PATH, VISUALS_DIR
from scripts.viz_theme import (
    CATEGORICAL_COLORS,
    PALETTE,
    apply_chart_theme,
    format_currency_axis,
    get_plotly_layout,
    save_figure,
)


def _compute_rfm(valid_df: pd.DataFrame) -> pd.DataFrame:
    snapshot = valid_df["order_date"].max() + pd.Timedelta(days=1)
    rfm = (
        valid_df.groupby("customer_id", as_index=False)
        .agg(
            recency_days=("order_date", lambda s: (snapshot - s.max()).days),
            frequency=("order_id", "nunique"),
            monetary=("net_sales", "sum"),
        )
    )
    rfm["r_score"] = pd.qcut(rfm["recency_days"].rank(method="first", ascending=False), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    rfm["f_score"] = pd.qcut(rfm["frequency"].rank(method="first", ascending=True), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    rfm["m_score"] = pd.qcut(rfm["monetary"].rank(method="first", ascending=True), 5, labels=[1, 2, 3, 4, 5]).astype(int)

    def _label(row: pd.Series) -> str:
        r, f, m = row["r_score"], row["f_score"], row["m_score"]
        if r >= 4 and f >= 4 and m >= 4:
            return "Champions"
        if r >= 3 and f >= 4:
            return "Loyal Customers"
        if r >= 4 and f <= 2:
            return "Recent / New"
        if r <= 2 and f >= 3:
            return "At Risk"
        if r == 1 and f <= 2:
            return "Hibernating / Lost"
        return "Potential / Needs Attention"

    rfm["segment"] = rfm.apply(_label, axis=1)
    return rfm


def generate_all_visuals(
    input_path: Path = TRANSFORMED_CSV_PATH,
    output_dir: Path = VISUALS_DIR,
) -> list[Path]:
    """Build all static PNG and interactive HTML visuals from transformed dataset."""
    apply_chart_theme()
    output_dir.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(input_path, low_memory=False)
    df["order_date"] = pd.to_datetime(df["order_date"])
    valid = df[df["is_valid_order"].astype(bool)].copy()
    orders_valid = (
        valid.groupby("order_id", as_index=False)
        .agg(
            order_date=("order_date", "first"),
            year=("order_year", "first"),
            ym=("order_year_month", "first"),
            line_items=("order_item_id", "count"),
            net_sales=("net_sales", "sum"),
            profit=("profit", "sum"),
            market=("market", "first"),
            ship_mode=("ship_mode", "first"),
            late_risk=("late_delivery_risk", "max"),
        )
    )

    saved: list[Path] = []

    # 1. Monthly net sales, profit & 3-month rolling average
    monthly = (
        valid.groupby("order_year_month", as_index=False)
        .agg(net_sales=("net_sales", "sum"), profit=("profit", "sum"), orders=("order_id", "nunique"))
        .sort_values("order_year_month")
    )
    monthly["ma_3m"] = monthly["net_sales"].rolling(3).mean()
    monthly["dt"] = pd.to_datetime(monthly["order_year_month"] + "-01")
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12.5, 7.5), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
    ax1.plot(monthly["dt"], monthly["net_sales"], color=PALETTE["primary"], linewidth=2, alpha=0.85, label="Monthly Net Sales")
    ax1.plot(monthly["dt"], monthly["ma_3m"], color=PALETTE["accent"], linewidth=2.2, linestyle="--", label="3-Month Rolling Avg")
    ax1.axvline(pd.Timestamp("2017-10-01"), color=PALETTE["neutral"], linestyle=":", linewidth=1.6)
    ax1.annotate(
        "Oct 2017: Catalog / 1-item\norder regime shift",
        xy=(pd.Timestamp("2017-10-01"), monthly["net_sales"].max() * 0.72),
        xytext=(pd.Timestamp("2016-05-01"), monthly["net_sales"].max() * 0.56),
        arrowprops={"arrowstyle": "->", "color": PALETTE["neutral"], "lw": 1.2},
        fontsize=9,
        color=PALETTE["dark"],
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "#F8F9FA", "edgecolor": "#CBD5E1"},
    )
    format_currency_axis(ax1, "y")
    ax1.set_title("Monthly Valid Net Sales & Profit Trend (Jan 2015 – Jan 2018)", loc="left")
    ax1.set_ylabel("Net Sales (USD)")
    ax1.legend(loc="lower left")

    ax2.bar(monthly["dt"], monthly["profit"], width=22, color=PALETTE["secondary"], alpha=0.85, label="Monthly Profit")
    ax2.axvline(pd.Timestamp("2017-10-01"), color=PALETTE["neutral"], linestyle=":", linewidth=1.6)
    format_currency_axis(ax2, "y")
    ax2.set_ylabel("Profit (USD)")
    ax2.set_xlabel("Order Month")
    fig.tight_layout()
    saved.append(save_figure(fig, output_dir / "01_monthly_sales_profit_trend.png"))

    # 2. Full calendar year performance (2015–2017 only)
    fy = (
        valid[valid["is_full_calendar_year"].astype(bool)]
        .groupby("order_year", as_index=False)
        .agg(net_sales=("net_sales", "sum"), profit=("profit", "sum"), orders=("order_id", "nunique"))
        .sort_values("order_year")
    )
    fy["aov"] = fy["net_sales"] / fy["orders"]
    fy["margin_pct"] = fy["profit"] / fy["net_sales"] * 100
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    x = np.arange(len(fy))
    w = 0.36
    b1 = ax1.bar(x - w / 2, fy["net_sales"], w, color=PALETTE["primary"], label="Net Sales")
    ax1_r = ax1.twinx()
    b2 = ax1_r.bar(x + w / 2, fy["profit"], w, color=PALETTE["secondary"], label="Profit")
    ax1.set_xticks(x)
    ax1.set_xticklabels(fy["order_year"].astype(str))
    format_currency_axis(ax1, "y")
    format_currency_axis(ax1_r, "y")
    ax1.set_ylim(0, fy["net_sales"].max() * 1.25)
    ax1_r.set_ylim(0, fy["profit"].max() * 1.25)
    ax1.set_title("Full-Year Net Sales & Profit (2015–2017)", loc="left")
    ax1.set_ylabel("Net Sales (USD)", color=PALETTE["primary"])
    ax1_r.set_ylabel("Profit (USD)", color=PALETTE["secondary"])
    ax1_r.spines["top"].set_visible(False)
    for bar, v in zip(b1, fy["net_sales"]):
        ax1.text(bar.get_x() + bar.get_width() / 2, v + 120000, f"${v/1e6:.2f}M", ha="center", va="bottom", fontsize=7.6, fontweight="bold")
    for bar, v in zip(b2, fy["profit"]):
        ax1_r.text(bar.get_x() + bar.get_width() / 2, v + 15000, f"${v/1e6:.2f}M", ha="center", va="bottom", fontsize=7.6, fontweight="bold")
    ax1.legend([b1, b2], ["Net Sales", "Profit"], loc="upper left", bbox_to_anchor=(0, 1.0))

    bars_aov = ax2.bar(fy["order_year"].astype(str), fy["aov"], color=PALETTE["primary"], width=0.5, alpha=0.9)
    ax2.set_ylim(0, fy["aov"].max() * 1.25)
    format_currency_axis(ax2, "y")
    ax2.set_title("True Order-Level AOV & Profit Margin %", loc="left")
    ax2.set_ylabel("Average Order Value (USD)")
    for bar, (_, r) in zip(bars_aov, fy.iterrows()):
        ax2.text(
            bar.get_x() + bar.get_width() / 2, r["aov"],
            f"${r['aov']:.2f}\n({r['margin_pct']:.1f}% margin)",
            ha="center", va="bottom", fontsize=8.5,
        )
    fig.suptitle("Annual KPI Summary — Partial Jan 2018 Excluded for Fair YoY Comparison", fontsize=11, y=1.02, color=PALETTE["neutral"])
    fig.tight_layout()
    saved.append(save_figure(fig, output_dir / "02_annual_yoy_performance.png"))

    # 3. Department sales & profit margin
    dept = (
        valid.groupby("department_name", as_index=False)
        .agg(net_sales=("net_sales", "sum"), profit=("profit", "sum"))
    )
    dept["margin_pct"] = dept["profit"] / dept["net_sales"] * 100
    dept = dept.sort_values("net_sales", ascending=True)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 6), sharey=True)
    ax1.barh(dept["department_name"], dept["net_sales"], color=PALETTE["primary"])
    format_currency_axis(ax1, "x")
    ax1.set_title("Valid Net Sales by Department", loc="left")
    ax1.set_xlabel("Net Sales (USD)")
    colors_m = [PALETTE["secondary"] if m >= 12 else PALETTE["accent"] if m < 10 else PALETTE["warning"] for m in dept["margin_pct"]]
    ax2.barh(dept["department_name"], dept["margin_pct"], color=colors_m)
    ax2.axvline(valid["profit"].sum() / valid["net_sales"].sum() * 100, color=PALETTE["dark"], linestyle="--", linewidth=1.2, label="Company Avg")
    ax2.set_title("Profit Margin % by Department", loc="left")
    ax2.set_xlabel("Profit Margin (%)")
    ax2.legend(loc="lower right")
    for i, (_, r) in enumerate(dept.iterrows()):
        ax2.text(r["margin_pct"] + 0.25, i, f"{r['margin_pct']:.1f}%", va="center", fontsize=8.5)
    fig.tight_layout()
    saved.append(save_figure(fig, output_dir / "03_department_sales_profit_margin.png"))

    # 4. Top 15 categories by net sales colored by margin
    cat = (
        valid.groupby(["category_id", "category_full_label"], as_index=False)
        .agg(net_sales=("net_sales", "sum"), profit=("profit", "sum"))
    )
    cat["margin_pct"] = cat["profit"] / cat["net_sales"] * 100
    cat_top = cat.sort_values("net_sales", ascending=False).head(15).sort_values("net_sales", ascending=True)
    fig, ax = plt.subplots(figsize=(11.5, 6.8))
    norm = plt.Normalize(cat_top["margin_pct"].min() - 1, cat_top["margin_pct"].max() + 1)
    bar_colors = plt.cm.RdYlGn(norm(cat_top["margin_pct"]))
    bars = ax.barh(cat_top["category_full_label"], cat_top["net_sales"], color=bar_colors, edgecolor="#CBD5E1", linewidth=0.5)
    format_currency_axis(ax, "x")
    ax.set_title("Top 15 Categories by Valid Net Sales (Color = Profit Margin %)", loc="left")
    ax.set_xlabel("Net Sales (USD)")
    for bar, (_, r) in zip(bars, cat_top.iterrows()):
        ax.text(r["net_sales"] + 60000, bar.get_y() + bar.get_height() / 2, f"${r['net_sales']/1e6:.2f}M ({r['margin_pct']:.1f}%)", va="center", fontsize=8.3)
    ax.set_xlim(0, cat_top["net_sales"].max() * 1.24)
    fig.tight_layout()
    saved.append(save_figure(fig, output_dir / "04_category_top15_profitability.png"))

    # 5. Global Market & Region performance
    reg = (
        valid.groupby(["market", "order_region"], as_index=False)
        .agg(net_sales=("net_sales", "sum"), profit=("profit", "sum"), orders=("order_id", "nunique"))
    )
    reg["margin_pct"] = reg["profit"] / reg["net_sales"] * 100
    reg = reg.sort_values("net_sales", ascending=True)
    market_color = {m: CATEGORICAL_COLORS[i] for i, m in enumerate(sorted(reg["market"].unique()))}
    fig, ax = plt.subplots(figsize=(12, 8))
    bars = ax.barh(reg["order_region"], reg["net_sales"], color=[market_color[m] for m in reg["market"]])
    format_currency_axis(ax, "x")
    ax.set_title("Valid Net Sales Across All 23 Global Regions (Colored by Market)", loc="left")
    ax.set_xlabel("Net Sales (USD)")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in market_color.values()]
    ax.legend(handles, market_color.keys(), title="Market", loc="lower right")
    for bar, (_, r) in zip(bars, reg.iterrows()):
        ax.text(r["net_sales"] + 45000, bar.get_y() + bar.get_height() / 2, f"{r['margin_pct']:.1f}% margin", va="center", fontsize=7.6, color=PALETTE["dark"])
    ax.set_xlim(0, reg["net_sales"].max() * 1.18)
    fig.tight_layout()
    saved.append(save_figure(fig, output_dir / "05_market_region_performance.png"))

    # 6. Discount band vs profit margin and loss-making item rate
    band_order = ["0% (No Discount)", "0.01–5%", "5.01–10%", "10.01–15%", "15.01–20%", "20.01%+"]
    disc = (
        valid.groupby("discount_band", as_index=False)
        .agg(
            line_items=("order_item_id", "count"),
            net_sales=("net_sales", "sum"),
            profit=("profit", "sum"),
            loss_rate=("is_loss_making", lambda s: s.mean() * 100),
        )
    )
    disc["margin_pct"] = disc["profit"] / disc["net_sales"] * 100
    disc["order_idx"] = disc["discount_band"].map({b: i for i, b in enumerate(band_order)})
    disc = disc.dropna(subset=["order_idx"]).sort_values("order_idx")
    fig, ax1 = plt.subplots(figsize=(11, 5.5))
    x = np.arange(len(disc))
    bars = ax1.bar(x, disc["margin_pct"], color=PALETTE["primary"], width=0.52, alpha=0.9, label="Profit Margin (%)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(disc["discount_band"], rotation=15)
    ax1.set_ylabel("Weighted Profit Margin (%)", color=PALETTE["primary"])
    ax1.set_ylim(0, 22)
    for bar, v in zip(bars, disc["margin_pct"]):
        ax1.text(bar.get_x() + bar.get_width() / 2, v - 1.4, f"{v:.1f}%", ha="center", va="top", fontsize=9.2, fontweight="bold", color="white")
    ax2 = ax1.twinx()
    ax2.plot(x, disc["loss_rate"], color=PALETTE["accent"], marker="o", linewidth=2.4, markersize=7, label="Loss-Making Items (%)")
    ax2.set_ylabel("Loss-Making Line Items (%)", color=PALETTE["accent"])
    ax2.set_ylim(0, 26)
    ax2.spines["top"].set_visible(False)
    for xi, v in zip(x, disc["loss_rate"]):
        ax2.text(xi, v + 0.9, f"{v:.1f}%", ha="center", fontsize=9.0, color=PALETTE["accent"], fontweight="bold")
    ax1.set_title("Discount Band Impact on Profit Margin & Loss-Making Line Rate", loc="left")
    l1, lb1 = ax1.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax1.legend(l1 + l2, lb1 + lb2, loc="upper left")
    fig.tight_layout()
    saved.append(save_figure(fig, output_dir / "06_discount_margin_erosion.png"))

    # 7. Shipping mode SLA gap & late delivery rate
    ship = (
        valid.groupby("ship_mode", as_index=False)
        .agg(
            orders=("order_id", "nunique"),
            sched=("shipping_days_scheduled", "mean"),
            actual=("shipping_days_actual", "mean"),
            late_pct=("late_delivery_risk", lambda s: s.mean() * 100),
        )
        .sort_values("sched")
    )
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    x = np.arange(len(ship))
    w = 0.35
    ax1.bar(x - w / 2, ship["sched"], w, color=PALETTE["secondary"], label="Scheduled Days")
    ax1.bar(x + w / 2, ship["actual"], w, color=PALETTE["primary"], label="Actual Days")
    ax1.set_xticks(x)
    ax1.set_xticklabels(ship["ship_mode"], rotation=12)
    ax1.set_ylabel("Average Days")
    ax1.set_title("Scheduled vs. Actual Shipping Days", loc="left")
    ax1.legend()
    bars = ax2.bar(ship["ship_mode"], ship["late_pct"], color=[PALETTE["negative"] if p > 70 else PALETTE["accent"] if p > 50 else PALETTE["secondary"] for p in ship["late_pct"]], width=0.55)
    ax2.set_ylim(0, 105)
    ax2.set_ylabel("Late Delivery Risk Rate (%)")
    ax2.set_title("Late Delivery Rate by Shipping Mode", loc="left")
    ax2.tick_params(axis="x", rotation=12)
    for bar, v in zip(bars, ship["late_pct"]):
        ax2.text(bar.get_x() + bar.get_width() / 2, v + 1.5, f"{v:.1f}%", ha="center", fontsize=9, fontweight="bold")
    fig.tight_layout()
    saved.append(save_figure(fig, output_dir / "07_shipping_sla_late_delivery.png"))

    # 8. Market x Shipping mode late delivery heatmap
    hm_ship = valid.pivot_table(index="market", columns="ship_mode", values="late_delivery_risk", aggfunc="mean") * 100
    hm_ship = hm_ship[["Same Day", "First Class", "Second Class", "Standard Class"]]
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    sns.heatmap(hm_ship, annot=True, fmt=".1f", cmap="YlOrRd", vmin=35, vmax=100, linewidths=0.8, cbar_kws={"label": "Late Delivery Rate (%)"}, ax=ax)
    ax.set_title("Late Delivery Rate (%) — Global Market × Shipping Mode", loc="left")
    ax.set_xlabel("Shipping Mode")
    ax.set_ylabel("Global Market")
    fig.tight_layout()
    saved.append(save_figure(fig, output_dir / "08_market_shipping_late_heatmap.png"))

    # 9. RFM customer segmentation
    rfm = _compute_rfm(valid)
    rfm_agg = (
        rfm.groupby("segment", as_index=False)
        .agg(customers=("customer_id", "count"), revenue=("monetary", "sum"))
        .sort_values("revenue", ascending=True)
    )
    rfm_agg["cust_pct"] = rfm_agg["customers"] / rfm_agg["customers"].sum() * 100
    rfm_agg["rev_pct"] = rfm_agg["revenue"] / rfm_agg["revenue"].sum() * 100
    fig, ax = plt.subplots(figsize=(11, 5.5))
    y = np.arange(len(rfm_agg))
    h = 0.36
    ax.barh(y + h / 2, rfm_agg["cust_pct"], h, color=PALETTE["neutral"], alpha=0.8, label="% of Customers")
    ax.barh(y - h / 2, rfm_agg["rev_pct"], h, color=PALETTE["primary"], label="% of Valid Revenue")
    ax.set_yticks(y)
    ax.set_yticklabels(rfm_agg["segment"])
    ax.set_xlabel("Share of Total (%)")
    ax.set_title("RFM Customer Segmentation — Customer Share vs. Revenue Contribution", loc="left")
    ax.legend(loc="lower right")
    for i, (_, r) in enumerate(rfm_agg.iterrows()):
        ax.text(r["rev_pct"] + 0.5, i - h / 2, f"{r['rev_pct']:.1f}% (${r['revenue']/1e6:.1f}M)", va="center", fontsize=8.3, color=PALETTE["primary"])
        ax.text(r["cust_pct"] + 0.5, i + h / 2, f"{r['cust_pct']:.1f}% ({r['customers']:,})", va="center", fontsize=8.3, color=PALETTE["dark"])
    ax.set_xlim(0, max(rfm_agg["rev_pct"].max(), rfm_agg["cust_pct"].max()) * 1.32)
    fig.tight_layout()
    saved.append(save_figure(fig, output_dir / "09_customer_rfm_segments.png"))

    # 10. Monthly cohort retention heatmap (2015–2016 cohorts, M0–M12)
    valid["order_period"] = valid["order_date"].dt.to_period("M")
    cohort_start = valid.groupby("customer_id")["order_period"].min().rename("cohort")
    cd = valid[["customer_id", "order_period"]].drop_duplicates().merge(cohort_start, on="customer_id")
    cd["month_idx"] = (cd["order_period"] - cd["cohort"]).apply(lambda p: p.n)
    cd = cd[(cd["cohort"] >= "2015-01") & (cd["cohort"] <= "2016-06") & (cd["month_idx"] <= 12)]
    pivot = cd.pivot_table(index="cohort", columns="month_idx", values="customer_id", aggfunc="nunique")
    retention = pivot.div(pivot[0], axis=0) * 100
    retention.index = retention.index.astype(str)
    fig, ax = plt.subplots(figsize=(13, 7.2))
    sns.heatmap(retention.iloc[:, 1:], annot=True, fmt=".1f", cmap="YlGnBu", linewidths=0.4, cbar_kws={"label": "Retention Rate (%)"}, ax=ax)
    ax.set_title("Monthly Customer Cohort Retention (%) — Months 1 to 12 (2015–Mid 2016 Cohorts)", loc="left")
    ax.set_xlabel("Months Since First Purchase")
    ax.set_ylabel("Acquisition Cohort Month")
    fig.tight_layout()
    saved.append(save_figure(fig, output_dir / "10_cohort_retention_heatmap.png"))

    # 11. Pareto 80/20 product revenue concentration
    prod_p = valid.groupby(["product_id", "product_name"], as_index=False)["net_sales"].sum().sort_values("net_sales", ascending=False).reset_index(drop=True)
    prod_p["cum_pct"] = prod_p["net_sales"].cumsum() / prod_p["net_sales"].sum() * 100
    prod_p["prod_pct"] = (prod_p.index + 1) / len(prod_p) * 100
    n80 = int((prod_p["cum_pct"] <= 80).sum()) + 1
    pct80 = n80 / len(prod_p) * 100
    fig, ax1 = plt.subplots(figsize=(11.5, 5.6))
    ranks = prod_p.index[:30] + 1
    ax1.bar(ranks, prod_p["net_sales"][:30], color=PALETTE["primary"], alpha=0.85, label="Product Net Sales (Top 30)")
    format_currency_axis(ax1, "y")
    ax1.set_ylabel("Net Sales (USD)", color=PALETTE["primary"])
    ax1.set_xlabel("Product Rank (1 = Highest Valid Net Sales)")
    ax2 = ax1.twinx()
    ax2.plot(ranks, prod_p["cum_pct"][:30], color=PALETTE["accent"], marker="o", markersize=4, linewidth=2.2, label="Cumulative Revenue Share (%)")
    ax2.axhline(80, color=PALETTE["negative"], linestyle="--", linewidth=1.2)
    ax2.set_ylim(0, 105)
    ax2.set_ylabel("Cumulative Revenue Share (%)", color=PALETTE["accent"])
    ax2.spines["top"].set_visible(False)
    ax2.annotate(
        f"80% of total revenue comes from\n{n80} of {len(prod_p)} products ({pct80:.1f}%)",
        xy=(min(n80, 29), 80),
        xytext=(13, 55),
        arrowprops={"arrowstyle": "->", "color": PALETTE["negative"]},
        fontsize=9.5,
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "#FFF5F5", "edgecolor": PALETTE["negative"]},
    )
    ax1.set_title("Pareto (80/20) Product Revenue Concentration — Top 30 SKUs Shown", loc="left")
    fig.tight_layout()
    saved.append(save_figure(fig, output_dir / "11_pareto_revenue_concentration.png"))

    # 12. Seasonality profile by calendar month (2015–2017 full years)
    seas = (
        valid[valid["is_full_calendar_year"].astype(bool)]
        .groupby(["order_year", "order_month"], as_index=False)["net_sales"].sum()
        .groupby("order_month", as_index=False)
        .agg(mean=("net_sales", "mean"), std=("net_sales", "std"))
    )
    months_lbl = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    fig, ax = plt.subplots(figsize=(11, 5.2))
    ax.plot(seas["order_month"], seas["mean"], marker="o", color=PALETTE["primary"], linewidth=2.4, label="Mean Monthly Revenue (2015–2017)")
    ax.fill_between(seas["order_month"], seas["mean"] - seas["std"].fillna(0), seas["mean"] + seas["std"].fillna(0), color=PALETTE["primary"], alpha=0.15, label="±1 SD across 3 years")
    ax.set_xticks(range(1, 13))
    ax.set_xticklabels(months_lbl)
    format_currency_axis(ax, "y")
    ax.set_ylabel("Valid Net Sales (USD)")
    ax.set_title("Average Monthly Revenue Seasonality Profile (Full Years 2015–2017)", loc="left")
    ax.annotate(
        "Wide Nov–Dec SD reflects\nOct 2017 regime shift in 2017,\nnot weaker holiday demand",
        xy=(11.3, 680_000),
        xytext=(7.4, 535_000),
        arrowprops={"arrowstyle": "->", "color": PALETTE["neutral"], "lw": 1.1},
        fontsize=8.8,
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "#F8F9FA", "edgecolor": "#CBD5E1"},
    )
    ax.legend()
    fig.tight_layout()
    saved.append(save_figure(fig, output_dir / "12_seasonality_monthly_profile.png"))

    # 13. Pearson correlation heatmap (lower triangle)
    corr_cols = [
        "quantity", "product_unit_price", "gross_sales", "discount_amount",
        "discount_pct", "net_sales", "profit", "profit_margin_pct",
        "shipping_days_actual", "shipping_days_scheduled", "late_delivery_risk",
    ]
    corr = valid[corr_cols].corr()
    mask = np.triu(np.ones_like(corr, dtype=bool))
    fig, ax = plt.subplots(figsize=(10.5, 8))
    sns.heatmap(corr, mask=mask, annot=True, fmt=".2f", cmap="coolwarm", vmin=-1, vmax=1, linewidths=0.5, square=True, ax=ax)
    ax.set_title("Pearson Correlation Matrix — Numeric Transaction & Shipping Variables", loc="left")
    fig.tight_layout()
    saved.append(save_figure(fig, output_dir / "13_correlation_heatmap.png"))

    # 14. True AOV (order-level) vs Line-Item Average distribution
    fig, ax = plt.subplots(figsize=(11, 5.4))
    p99 = float(orders_valid["net_sales"].quantile(0.99))
    sns.kdeplot(valid.loc[valid["net_sales"] <= p99, "net_sales"], fill=True, alpha=0.35, color=PALETTE["secondary"], label="Line-Item Net Sales", ax=ax)
    sns.kdeplot(orders_valid.loc[orders_valid["net_sales"] <= p99, "net_sales"], fill=True, alpha=0.30, color=PALETTE["primary"], label="Order-Level Net Sales", ax=ax)
    line_avg = float(valid["net_sales"].mean())
    aov = float(orders_valid["net_sales"].sum() / orders_valid["order_id"].nunique())
    ax.axvline(line_avg, color=PALETTE["secondary"], linestyle="--", linewidth=2, label=f"Line-Item Mean = ${line_avg:,.2f}")
    ax.axvline(aov, color=PALETTE["primary"], linestyle="--", linewidth=2, label=f"True Order AOV = ${aov:,.2f}")
    format_currency_axis(ax, "x")
    ax.set_xlabel("Net Sales (USD, clipped at 99th order percentile for readability)")
    ax.set_ylabel("Density")
    ax.set_title("Why Grain Matters: Order-Level Revenue (True AOV) vs. Line-Item Revenue", loc="left")
    ax.legend()
    fig.tight_layout()
    saved.append(save_figure(fig, output_dir / "14_order_value_vs_line_avg.png"))

    # 15. Canceled & Suspected Fraud Revenue Leakage by Market
    excl = df[~df["is_valid_order"].astype(bool)]
    leak = excl.pivot_table(index="market", columns="order_status", values="net_sales", aggfunc="sum", fill_value=0)
    leak["total"] = leak.sum(axis=1)
    leak = leak.sort_values("total", ascending=True).drop(columns=["total"])
    fig, ax = plt.subplots(figsize=(10.5, 5.2))
    leak.plot(kind="barh", stacked=True, color=[PALETTE["warning"], PALETTE["negative"]], ax=ax)
    format_currency_axis(ax, "x")
    ax.set_title("Excluded Revenue at Risk by Market (Canceled vs. Suspected Fraud)", loc="left")
    ax.set_xlabel("Excluded Net Sales (USD)")
    ax.set_ylabel("Global Market")
    ax.legend(title="Order Status")
    fig.tight_layout()
    saved.append(save_figure(fig, output_dir / "15_fraud_cancel_leakage.png"))

    # 16. Oct 2017 basket regime shift (items/order & AOV)
    m_shift = (
        orders_valid.groupby("ym", as_index=False)
        .agg(avg_items=("line_items", "mean"), aov=("net_sales", "mean"), orders=("order_id", "nunique"))
        .sort_values("ym")
    )
    m_shift["dt"] = pd.to_datetime(m_shift["ym"] + "-01")
    fig, ax1 = plt.subplots(figsize=(12, 5))
    ax1.plot(m_shift["dt"], m_shift["avg_items"], color=PALETTE["primary"], marker="o", markersize=4, linewidth=2.2, label="Avg Line Items / Order")
    ax1.axvline(pd.Timestamp("2017-10-01"), color=PALETTE["negative"], linestyle="--", linewidth=1.6)
    ax1.set_ylabel("Avg Line Items per Order", color=PALETTE["primary"])
    ax1.set_ylim(0, 3.6)
    ax2 = ax1.twinx()
    ax2.plot(m_shift["dt"], m_shift["aov"], color=PALETTE["accent"], marker="s", markersize=4, linewidth=2.0, linestyle="--", label="Monthly AOV ($)")
    format_currency_axis(ax2, "y")
    ax2.set_ylabel("Average Order Value (USD)", color=PALETTE["accent"])
    ax2.spines["top"].set_visible(False)
    ax1.set_title("Structural Regime Shift: Basket Size & AOV Dropped Sharply in Oct 2017", loc="left")
    ax1.annotate("Oct 2017\nSingle-item orders", xy=(pd.Timestamp("2017-10-01"), 1.0), xytext=(pd.Timestamp("2017-01-15"), 1.4), arrowprops={"arrowstyle": "->", "color": PALETTE["negative"]}, fontsize=9, color=PALETTE["negative"])
    l1, lb1 = ax1.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax1.legend(l1 + l2, lb1 + lb2, loc="lower left")
    fig.tight_layout()
    saved.append(save_figure(fig, output_dir / "16_basket_regime_shift.png"))

    # --- Interactive Plotly HTML Charts ---
    fig_p1 = px.line(
        monthly, x="order_year_month", y=["net_sales", "ma_3m", "profit"],
        labels={"value": "USD", "order_year_month": "Order Month", "variable": "Metric"},
    )
    fig_p1.update_layout(**get_plotly_layout("Interactive Monthly Revenue, 3M Moving Avg & Profit", "Valid orders only (excludes CANCELED and SUSPECTED_FRAUD)"))
    p1_path = output_dir / "interactive_monthly_trends.html"
    fig_p1.write_html(p1_path, include_plotlyjs="cdn")
    saved.append(p1_path)

    reg_p = (
        valid.groupby(["market", "order_region"], as_index=False)
        .agg(net_sales=("net_sales", "sum"), profit=("profit", "sum"), orders=("order_id", "nunique"), late_pct=("late_delivery_risk", lambda s: s.mean() * 100))
    )
    reg_p["margin_pct"] = reg_p["profit"] / reg_p["net_sales"] * 100
    fig_p2 = px.scatter(
        reg_p, x="net_sales", y="margin_pct", size="orders", color="market",
        hover_name="order_region",
        hover_data={"late_pct": ":.1f", "profit": ":,.2f", "net_sales": ":,.2f"},
        labels={"net_sales": "Valid Net Sales (USD)", "margin_pct": "Profit Margin (%)", "market": "Global Market"},
    )
    fig_p2.update_layout(**get_plotly_layout("Regional Revenue vs. Profit Margin Matrix", "Bubble size = distinct valid orders; hover for late-delivery rate"))
    p2_path = output_dir / "interactive_regional_matrix.html"
    fig_p2.write_html(p2_path, include_plotlyjs="cdn")
    saved.append(p2_path)

    sample_sc = valid.sample(n=min(4000, len(valid)), random_state=42)
    fig_p3 = px.scatter(
        sample_sc, x="discount_pct", y="profit", color="department_name",
        opacity=0.55,
        hover_data=["product_name", "net_sales", "quantity", "ship_mode"],
        labels={"discount_pct": "Discount (%)", "profit": "Line Profit (USD)", "department_name": "Department"},
    )
    fig_p3.add_hline(y=0, line_dash="dash", line_color=PALETTE["negative"])
    fig_p3.update_layout(**get_plotly_layout("Discount % vs. Line-Item Profit (4,000-row Stratified Sample)", "Dashed line marks break-even profit ($0); points below are loss-making"))
    p3_path = output_dir / "interactive_discount_profit_scatter.html"
    fig_p3.write_html(p3_path, include_plotlyjs="cdn")
    saved.append(p3_path)

    print(f"Generated {len(saved)} visualization files in {output_dir}")
    return saved


if __name__ == "__main__":
    generate_all_visuals()
