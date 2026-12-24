"""Feature engineering and business-level transformation pipeline."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from scripts.config import CLEANED_CSV_PATH, ORDERS_CSV_PATH, PROCESSED_DATA_DIR, TRANSFORMED_CSV_PATH


def safe_divide(numerator: pd.Series | np.ndarray, denominator: pd.Series | np.ndarray) -> np.ndarray:
    """Element-wise division returning NaN where denominator is zero or non-finite."""
    num = np.asarray(numerator, dtype=float)
    den = np.asarray(denominator, dtype=float)
    out = np.full(num.shape, np.nan, dtype=float)
    valid = np.isfinite(num) & np.isfinite(den) & (den != 0)
    np.divide(num, den, out=out, where=valid)
    return out


def compute_aov(
    df: pd.DataFrame,
    valid_only: bool = True,
    sales_col: str = "net_sales",
    order_id_col: str = "order_id",
) -> float:
    """Compute true Average Order Value (order-level revenue / distinct orders).

    Never averages transaction-line values.
    """
    subset = df[df["is_valid_order"].astype(bool)] if (valid_only and "is_valid_order" in df.columns) else df
    if subset.empty or order_id_col not in subset.columns:
        return float("nan")
    distinct_orders = subset[order_id_col].nunique()
    if distinct_orders == 0:
        return float("nan")
    return float(subset[sales_col].sum() / distinct_orders)


def transform_retail_data(cleaned_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Create analytical line-item features and a reconciled order-level summary table."""
    df = cleaned_df.copy()

    # Ensure datetime parsing even when loaded from CSV
    for col in ("order_date", "ship_date"):
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")

    # 1. Temporal features derived from order_date
    df["order_year"] = df["order_date"].dt.year.astype("Int64")
    df["order_quarter"] = df["order_date"].dt.quarter.astype("Int64")
    df["order_month"] = df["order_date"].dt.month.astype("Int64")
    df["order_year_quarter"] = (
        df["order_year"].astype("string") + "-Q" + df["order_quarter"].astype("string")
    )
    df["order_year_month"] = df["order_date"].dt.strftime("%Y-%m")
    df["order_day_of_week"] = df["order_date"].dt.day_name()
    df["order_day_of_week_num"] = df["order_date"].dt.day_of_week.astype("Int64")  # 0=Mon..6=Sun
    df["order_hour"] = df["order_date"].dt.hour.astype("Int64")
    df["is_weekend"] = df["order_date"].dt.day_of_week.isin([5, 6])
    df["is_full_calendar_year"] = df["order_year"].isin([2015, 2016, 2017])

    # 2. Shipping duration & SLA performance (invalid sequences set to NaN)
    raw_ship_days = (df["ship_date"] - df["order_date"]).dt.total_seconds() / 86400.0
    valid_ship = df["order_date"].notna() & df["ship_date"].notna() & (raw_ship_days >= 0)
    df["shipping_days_computed"] = np.where(valid_ship, raw_ship_days, np.nan).round(4)

    if {"shipping_days_actual", "shipping_days_scheduled"}.issubset(df.columns):
        df["shipping_delay_days"] = (
            df["shipping_days_actual"].astype(float) - df["shipping_days_scheduled"].astype(float)
        )
        df["is_late_delivery_actual"] = df["shipping_delay_days"] > 0
    else:
        df["shipping_delay_days"] = np.nan
        df["is_late_delivery_actual"] = False

    # 3. Financial ratios with safe zero-denominator handling
    df["discount_pct"] = np.round(safe_divide(df["discount_amount"], df["gross_sales"]) * 100.0, 2)
    df["profit_margin_pct"] = np.round(safe_divide(df["profit"], df["net_sales"]) * 100.0, 2)
    df["gross_profit_margin_pct"] = np.round(safe_divide(df["profit"], df["gross_sales"]) * 100.0, 2)
    df["unit_net_price"] = np.round(safe_divide(df["net_sales"], df["quantity"]), 4)
    df["is_loss_making"] = df["profit"] < 0
    df["is_discounted"] = df["discount_amount"] > 0

    # Discount tiers for pricing analysis
    df["discount_band"] = pd.cut(
        df["discount_pct"].fillna(-1),
        bins=[-np.inf, 0.0001, 5.0, 10.0, 15.0, 20.0, 100.0],
        labels=["0% (No Discount)", "0.01–5%", "5.01–10%", "10.01–15%", "15.01–20%", "20.01%+"],
        include_lowest=True,
    ).astype("string")
    df.loc[df["discount_pct"].isna(), "discount_band"] = "Unknown"

    # Unique category display key resolving duplicate 'Electronics' names (ID 13 vs ID 37)
    if {"department_name", "category_name", "category_id"}.issubset(df.columns):
        df["category_full_label"] = (
            df["department_name"].astype(str) + " / " + df["category_name"].astype(str)
        )

    # 4. Order-level aggregations (grain = 1 row per order_id)
    order_summary = (
        df.groupby("order_id", as_index=False)
        .agg(
            order_date=("order_date", "first"),
            ship_date=("ship_date", "first"),
            customer_id=("customer_id", "first"),
            customer_segment=("customer_segment", "first"),
            market=("market", "first"),
            order_region=("order_region", "first"),
            order_country=("order_country", "first"),
            order_state=("order_state", "first"),
            order_city=("order_city", "first"),
            ship_mode=("ship_mode", "first"),
            delivery_status=("delivery_status", "first"),
            order_status=("order_status", "first"),
            payment_type=("payment_type", "first"),
            is_valid_order=("is_valid_order", "first"),
            line_item_count=("order_item_id", "count"),
            order_total_quantity=("quantity", "sum"),
            order_gross_sales=("gross_sales", "sum"),
            order_discount_amount=("discount_amount", "sum"),
            order_net_sales=("net_sales", "sum"),
            order_profit=("profit", "sum"),
            order_shipping_days_actual=("shipping_days_actual", "first"),
            order_shipping_days_scheduled=("shipping_days_scheduled", "first"),
            order_late_delivery_risk=("late_delivery_risk", "max"),
        )
    )
    order_summary["order_profit_margin_pct"] = np.round(
        safe_divide(order_summary["order_profit"], order_summary["order_net_sales"]) * 100.0, 2
    )
    order_summary["order_discount_pct"] = np.round(
        safe_divide(order_summary["order_discount_amount"], order_summary["order_gross_sales"]) * 100.0, 2
    )
    order_summary["order_year"] = order_summary["order_date"].dt.year.astype("Int64")
    order_summary["order_year_month"] = order_summary["order_date"].dt.strftime("%Y-%m")

    # Attach order-level totals back to line items cleanly
    df = df.merge(
        order_summary[["order_id", "line_item_count", "order_net_sales", "order_profit"]],
        on="order_id",
        how="left",
    )

    # 5. Customer lifetime metrics (computed on VALID orders only for revenue fidelity)
    valid_orders = order_summary[order_summary["is_valid_order"].astype(bool)]
    cust_metrics = (
        valid_orders.groupby("customer_id", as_index=False)
        .agg(
            customer_order_frequency=("order_id", "nunique"),
            customer_lifetime_net_sales=("order_net_sales", "sum"),
            customer_lifetime_profit=("order_profit", "sum"),
            customer_first_order_date=("order_date", "min"),
            customer_last_order_date=("order_date", "max"),
        )
    )
    cust_metrics["customer_aov"] = np.round(
        safe_divide(
            cust_metrics["customer_lifetime_net_sales"],
            cust_metrics["customer_order_frequency"],
        ),
        2,
    )
    cust_metrics["customer_is_repeat"] = cust_metrics["customer_order_frequency"] > 1
    df = df.merge(cust_metrics, on="customer_id", how="left")
    df["customer_order_frequency"] = df["customer_order_frequency"].fillna(0).astype("Int64")
    df["customer_lifetime_net_sales"] = df["customer_lifetime_net_sales"].fillna(0.0).round(2)
    df["customer_lifetime_profit"] = df["customer_lifetime_profit"].fillna(0.0).round(2)
    df["customer_is_repeat"] = df["customer_is_repeat"].fillna(False).astype(bool)

    return df, order_summary


def build_product_metrics(df: pd.DataFrame, valid_only: bool = True) -> pd.DataFrame:
    """Aggregate product-level sales, margin, quantity, and return/loss shares."""
    subset = df[df["is_valid_order"].astype(bool)] if valid_only else df
    if subset.empty:
        return pd.DataFrame(
            columns=[
                "product_id", "product_name", "department_name", "category_id",
                "category_name", "order_count", "line_items", "units_sold",
                "net_sales", "profit", "profit_margin_pct", "avg_discount_pct", "late_rate_pct",
            ]
        )
    prod = (
        subset.groupby(
            ["product_id", "product_name", "department_name", "category_id", "category_name"],
            as_index=False,
        )
        .agg(
            order_count=("order_id", "nunique"),
            line_items=("order_item_id", "count"),
            units_sold=("quantity", "sum"),
            net_sales=("net_sales", "sum"),
            profit=("profit", "sum"),
            avg_discount_pct=("discount_pct", "mean"),
            late_rate_pct=("late_delivery_risk", lambda s: float(s.mean() * 100.0)),
        )
    )
    prod["profit_margin_pct"] = np.round(safe_divide(prod["profit"], prod["net_sales"]) * 100.0, 2)
    return prod.sort_values("net_sales", ascending=False).reset_index(drop=True)


def build_region_metrics(df: pd.DataFrame, valid_only: bool = True) -> pd.DataFrame:
    """Aggregate market and region performance with true order-level AOV."""
    subset = df[df["is_valid_order"].astype(bool)] if valid_only else df
    if subset.empty:
        return pd.DataFrame(
            columns=[
                "market", "order_region", "order_count", "customer_count",
                "net_sales", "profit", "profit_margin_pct", "aov", "late_rate_pct",
            ]
        )
    reg = (
        subset.groupby(["market", "order_region"], as_index=False)
        .agg(
            order_count=("order_id", "nunique"),
            customer_count=("customer_id", "nunique"),
            net_sales=("net_sales", "sum"),
            profit=("profit", "sum"),
            avg_discount_pct=("discount_pct", "mean"),
            late_rate_pct=("late_delivery_risk", lambda s: float(s.mean() * 100.0)),
        )
    )
    reg["profit_margin_pct"] = np.round(safe_divide(reg["profit"], reg["net_sales"]) * 100.0, 2)
    reg["aov"] = np.round(safe_divide(reg["net_sales"], reg["order_count"]), 2)
    return reg.sort_values("net_sales", ascending=False).reset_index(drop=True)


def run_transformation(
    cleaned_path: Path = CLEANED_CSV_PATH,
    output_path: Path = TRANSFORMED_CSV_PATH,
    orders_output_path: Path = ORDERS_CSV_PATH,
) -> dict[str, Any]:
    """Run feature engineering from cleaned CSV and persist analytical CSVs."""
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    cleaned_df = pd.read_csv(cleaned_path, low_memory=False)
    transformed_df, orders_df = transform_retail_data(cleaned_df)
    transformed_df.to_csv(output_path, index=False, encoding="utf-8")
    orders_df.to_csv(orders_output_path, index=False, encoding="utf-8")

    aov_all = compute_aov(transformed_df, valid_only=False)
    aov_valid = compute_aov(transformed_df, valid_only=True)
    line_avg_valid = float(transformed_df.loc[transformed_df["is_valid_order"], "net_sales"].mean())

    summary = {
        "transformed_rows": int(len(transformed_df)),
        "transformed_cols": int(transformed_df.shape[1]),
        "orders_rows": int(len(orders_df)),
        "valid_orders": int(orders_df["is_valid_order"].sum()),
        "aov_all_orders": round(aov_all, 2),
        "aov_valid_orders": round(aov_valid, 2),
        "line_item_avg_valid": round(line_avg_valid, 2),
    }
    print(f"Transformed {summary}")
    return summary


if __name__ == "__main__":
    run_transformation()
