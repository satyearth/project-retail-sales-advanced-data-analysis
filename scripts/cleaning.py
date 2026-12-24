"""Reproducible data cleaning, validation, and outlier-flagging pipeline."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from scripts.config import CLEANED_CSV_PATH, PROCESSED_DATA_DIR, PROJECT_ROOT, QUALITY_REPORT_JSON, RAW_CSV_PATH

# Canonical snake_case mapping for retained analytical columns
COLUMN_RENAME_MAP = {
    "Order Item Id": "order_item_id",
    "Order Id": "order_id",
    "order date (DateOrders)": "order_date",
    "shipping date (DateOrders)": "ship_date",
    "Days for shipping (real)": "shipping_days_actual",
    "Days for shipment (scheduled)": "shipping_days_scheduled",
    "Shipping Mode": "ship_mode",
    "Delivery Status": "delivery_status",
    "Late_delivery_risk": "late_delivery_risk",
    "Order Status": "order_status",
    "Type": "payment_type",
    "Customer Id": "customer_id",
    "Customer Segment": "customer_segment",
    "Customer City": "customer_city",
    "Customer State": "customer_state",
    "Customer Zipcode": "customer_zipcode",
    "Customer Country": "customer_country",
    "Latitude": "store_latitude",
    "Longitude": "store_longitude",
    "Market": "market",
    "Order Region": "order_region",
    "Order Country": "order_country",
    "Order State": "order_state",
    "Order City": "order_city",
    "Order Zipcode": "order_zipcode",
    "Department Id": "department_id",
    "Department Name": "department_name",
    "Category Id": "category_id",
    "Category Name": "category_name",
    "Product Card Id": "product_id",
    "Product Name": "product_name",
    "Product Price": "product_unit_price",
    "Product Image": "product_image_url",
    "Order Item Quantity": "quantity",
    "Sales": "gross_sales",
    "Order Item Discount": "discount_amount",
    "Order Item Discount Rate": "discount_rate_reported",
    "Order Item Total": "net_sales",
    "Order Profit Per Order": "profit",
    "Order Item Profit Ratio": "profit_ratio_reported",
}

# Verified exact duplicates or non-analytical constant/masked columns dropped during cleaning
REDUNDANT_COLUMN_PAIRS = [
    ("Order Customer Id", "Customer Id"),
    ("Order Item Cardprod Id", "Product Card Id"),
    ("Product Category Id", "Category Id"),
    ("Benefit per order", "Order Profit Per Order"),
    ("Sales per customer", "Order Item Total"),
    ("Order Item Product Price", "Product Price"),
]

DROP_CONSTANT_OR_EMPTY_COLUMNS = [
    "Product Description",  # 100% null
    "Customer Email",       # Constant masked 'XXXXXXXXX'
    "Customer Password",    # Constant masked 'XXXXXXXXX'
    "Product Status",       # Constant 0 (in stock)
    "Customer Fname",       # Removed for data minimization (synthetic name)
    "Customer Lname",       # Removed for data minimization (synthetic name; 8 nulls in raw)
    "Customer Street",      # Removed for data minimization (synthetic street address)
]

CUSTOMER_COUNTRY_NORMALIZATION = {
    "EE. UU.": "United States",
    "Ee. Uu.": "United States",
    "Puerto Rico": "Puerto Rico",
}

OUTLIER_COLUMNS = ["gross_sales", "net_sales", "discount_amount", "profit", "shipping_days_actual"]
INVALID_ORDER_STATUSES = {"CANCELED", "SUSPECTED_FRAUD"}
ZIP_RE = re.compile(r"^\d{5}$")
STATE_CODE_RE = re.compile(r"^[A-Z]{2}$")


def load_raw_data(raw_path: Path = RAW_CSV_PATH) -> pd.DataFrame:
    """Load the raw DataCo CSV using ISO-8859-1 encoding so accented characters are preserved."""
    return pd.read_csv(raw_path, encoding="latin-1", low_memory=False)


def _normalize_whitespace(series: pd.Series) -> pd.Series:
    return (
        series.astype("string")
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )


def _profile_snapshot(df: pd.DataFrame) -> dict[str, Any]:
    return {
        "row_count": int(len(df)),
        "column_count": int(df.shape[1]),
        "exact_duplicate_rows": int(df.duplicated().sum()),
        "total_missing_cells": int(df.isna().sum().sum()),
        "columns_with_missing": int((df.isna().sum() > 0).sum()),
    }


def _verify_redundant_columns(raw_df: pd.DataFrame) -> dict[str, bool]:
    results: dict[str, bool] = {}
    for dup_col, keep_col in REDUNDANT_COLUMN_PAIRS:
        if dup_col in raw_df.columns and keep_col in raw_df.columns:
            a, b = raw_df[dup_col], raw_df[keep_col]
            if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b):
                equal = bool(np.allclose(a.fillna(0), b.fillna(0), rtol=1e-5, atol=1e-5))
            else:
                equal = bool((a.astype("string").fillna("") == b.astype("string").fillna("")).all())
            results[f"{dup_col} == {keep_col}"] = equal
    return results


def _format_postal_code(val: Any) -> str | pd.NA:
    if pd.isna(val):
        return pd.NA
    text = str(val).strip()
    if not text or text.lower() == "nan":
        return pd.NA
    try:
        num = int(round(float(text)))
        if num < 0:
            return pd.NA
        return f"{num:05d}" if num < 100000 else str(num)
    except ValueError:
        return text


def flag_outliers_iqr_zscore(
    df: pd.DataFrame,
    columns: list[str] = OUTLIER_COLUMNS,
    iqr_multiplier: float = 1.5,
    z_threshold: float = 3.0,
) -> tuple[pd.DataFrame, dict[str, dict[str, Any]]]:
    """Flag statistical outliers via IQR and Z-score without removing legitimate records."""
    out = df.copy()
    summary: dict[str, dict[str, Any]] = {}
    any_iqr = pd.Series(False, index=out.index)
    any_z = pd.Series(False, index=out.index)

    for col in columns:
        if col not in out.columns:
            continue
        series = pd.to_numeric(out[col], errors="coerce")
        valid = series.dropna()
        if valid.empty:
            continue

        q1 = float(valid.quantile(0.25))
        q3 = float(valid.quantile(0.75))
        iqr = q3 - q1
        lower = q1 - iqr_multiplier * iqr
        upper = q3 + iqr_multiplier * iqr
        iqr_flag = (series < lower) | (series > upper)

        mean = float(valid.mean())
        std = float(valid.std(ddof=0))
        if std > 0:
            z_scores = (series - mean).abs() / std
            z_flag = z_scores > z_threshold
        else:
            z_flag = pd.Series(False, index=out.index)

        out[f"outlier_iqr_{col}"] = iqr_flag.fillna(False).astype(bool)
        out[f"outlier_z_{col}"] = z_flag.fillna(False).astype(bool)
        any_iqr |= out[f"outlier_iqr_{col}"]
        any_z |= out[f"outlier_z_{col}"]

        summary[col] = {
            "q1": round(q1, 4),
            "q3": round(q3, 4),
            "iqr": round(iqr, 4),
            "lower_fence": round(lower, 4),
            "upper_fence": round(upper, 4),
            "iqr_outlier_count": int(iqr_flag.sum()),
            "zscore_outlier_count": int(z_flag.sum()),
            "iqr_outlier_pct": round(float(iqr_flag.mean() * 100), 2),
        }

    out["is_any_iqr_outlier"] = any_iqr
    out["is_any_z_outlier"] = any_z
    return out, summary


def clean_retail_data(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Apply deterministic cleaning rules while preserving row-level traceability.

    Legitimate business outliers (high-ticket orders, heavy discounts, losses) are
    flagged rather than deleted.
    """
    audit: dict[str, Any] = {
        "before": _profile_snapshot(raw_df),
        "redundant_column_checks": _verify_redundant_columns(raw_df),
        "modifications": {},
    }

    df = raw_df.copy()

    # 1. Strip column header whitespace
    df.columns = [re.sub(r"\s+", " ", col).strip() for col in df.columns]

    # 2. Drop exact duplicate rows if any exist (preserving first occurrence)
    exact_dups = int(df.duplicated().sum())
    if exact_dups > 0:
        df = df.drop_duplicates(keep="first").reset_index(drop=True)
    audit["modifications"]["exact_duplicates_removed"] = exact_dups

    # 3. Drop verified redundant and constant/masked/100%-null columns
    drop_cols = [c for c, _ in REDUNDANT_COLUMN_PAIRS if c in df.columns]
    drop_cols += [c for c in DROP_CONSTANT_OR_EMPTY_COLUMNS if c in df.columns]
    audit["modifications"]["dropped_columns"] = sorted(set(drop_cols))
    df = df.drop(columns=sorted(set(drop_cols)), errors="ignore")

    # 4. Rename retained columns to canonical snake_case
    df = df.rename(columns={k: v for k, v in COLUMN_RENAME_MAP.items() if k in df.columns})

    # 5. Trim and collapse internal whitespace on string/object columns
    text_cols = [c for c in df.columns if df[c].dtype == "object" or pd.api.types.is_string_dtype(df[c])]
    text_cols = [c for c in text_cols if c not in {"order_date", "ship_date"}]
    ws_fixed_cells = 0
    for col in text_cols:
        before = df[col].astype("string")
        after = _normalize_whitespace(df[col])
        changed = int((before.fillna("") != after.fillna("")).sum())
        ws_fixed_cells += changed
        df[col] = after
    audit["modifications"]["whitespace_cells_trimmed"] = ws_fixed_cells

    # 6. Parse dates deterministically (invalid dates coerce to NaT and are flagged)
    for date_col in ("order_date", "ship_date"):
        if date_col in df.columns:
            df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
    invalid_order_dates = int(df["order_date"].isna().sum()) if "order_date" in df.columns else 0
    invalid_ship_dates = int(df["ship_date"].isna().sum()) if "ship_date" in df.columns else 0
    audit["modifications"]["invalid_order_dates"] = invalid_order_dates
    audit["modifications"]["invalid_ship_dates"] = invalid_ship_dates

    # 7. Ensure numeric columns are strictly typed
    numeric_int_cols = [
        "order_item_id",
        "order_id",
        "customer_id",
        "department_id",
        "category_id",
        "product_id",
        "quantity",
        "shipping_days_actual",
        "shipping_days_scheduled",
        "late_delivery_risk",
    ]
    numeric_float_cols = [
        "product_unit_price",
        "gross_sales",
        "discount_amount",
        "discount_rate_reported",
        "net_sales",
        "profit",
        "profit_ratio_reported",
        "store_latitude",
        "store_longitude",
    ]
    for col in numeric_int_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")
    for col in numeric_float_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").round(6)

    # 8. Deduplicate primary key order_item_id if duplicates occur
    pk_dups = 0
    if "order_item_id" in df.columns:
        pk_dups = int(df["order_item_id"].duplicated().sum())
        if pk_dups > 0:
            df = df.drop_duplicates(subset=["order_item_id"], keep="first").reset_index(drop=True)
    audit["modifications"]["duplicate_order_item_ids_removed"] = pk_dups

    # 9. Normalize customer country labels and preserve raw label where needed
    if "customer_country" in df.columns:
        df["customer_country"] = df["customer_country"].replace(CUSTOMER_COUNTRY_NORMALIZATION)

    # 10. Detect and repair verified column-shifted US customer records
    # (e.g., customer_city='CA', customer_state='91732', customer_zipcode=NaN)
    df["customer_row_shifted_flag"] = False
    if {"customer_city", "customer_state", "customer_zipcode"}.issubset(df.columns):
        df["customer_zipcode"] = df["customer_zipcode"].apply(_format_postal_code).astype("string")
        shifted_mask = (
            df["customer_city"].fillna("").str.match(STATE_CODE_RE)
            & df["customer_state"].fillna("").str.match(ZIP_RE)
            & df["customer_zipcode"].isna()
        )
        shifted_count = int(shifted_mask.sum())
        if shifted_count > 0:
            df.loc[shifted_mask, "customer_zipcode"] = df.loc[shifted_mask, "customer_state"]
            df.loc[shifted_mask, "customer_state"] = df.loc[shifted_mask, "customer_city"]
            df.loc[shifted_mask, "customer_city"] = "Unknown"
            df.loc[shifted_mask, "customer_row_shifted_flag"] = True
        audit["modifications"]["customer_column_shift_rows_repaired"] = shifted_count
    else:
        audit["modifications"]["customer_column_shift_rows_repaired"] = 0

    # 11. Format order_zipcode as zero-padded string and flag missing postal codes
    if "order_zipcode" in df.columns:
        df["order_zipcode"] = df["order_zipcode"].apply(_format_postal_code).astype("string")
        df["is_order_zipcode_missing"] = df["order_zipcode"].isna()
        audit["modifications"]["order_zipcode_missing_count"] = int(df["is_order_zipcode_missing"].sum())

    # 12. Create anonymized customer pseudonym key (no personal names/streets retained)
    if "customer_id" in df.columns:
        df["customer_code"] = "CUST-" + df["customer_id"].astype("string").str.zfill(5)
    audit["modifications"]["pii_like_columns_minimized"] = [
        "Customer Email", "Customer Password", "Customer Fname", "Customer Lname", "Customer Street"
    ]
    audit["modifications"]["raw_missing_customer_last_name_count"] = (
        int(raw_df["Customer Lname"].isna().sum()) if "Customer Lname" in raw_df.columns else 0
    )

    # 13. Standardize category/status casing carefully (preserving proper nouns)
    if "order_status" in df.columns:
        df["order_status"] = df["order_status"].str.upper()
    if "payment_type" in df.columns:
        df["payment_type"] = df["payment_type"].str.upper()
    if "customer_state" in df.columns:
        df["customer_state"] = df["customer_state"].str.upper()
    if "order_region" in df.columns:
        # Preserve clean title style while keeping acronyms intact
        df["order_region"] = df["order_region"].str.replace("US Center", "US Center", regex=False)

    # 14. Flag business-rule validations (keep rows for reconciliation & transparency)
    if {"order_date", "ship_date"}.issubset(df.columns):
        df["is_invalid_ship_sequence"] = (
            df["order_date"].notna() & df["ship_date"].notna() & (df["ship_date"] < df["order_date"])
        )
    else:
        df["is_invalid_ship_sequence"] = False

    if "quantity" in df.columns:
        df["is_invalid_quantity"] = df["quantity"].isna() | (df["quantity"] <= 0)
    else:
        df["is_invalid_quantity"] = False

    if "net_sales" in df.columns:
        df["is_nonpositive_net_sales"] = df["net_sales"].isna() | (df["net_sales"] <= 0)
    else:
        df["is_nonpositive_net_sales"] = False

    if "order_status" in df.columns:
        df["is_valid_order"] = ~df["order_status"].isin(INVALID_ORDER_STATUSES)
    else:
        df["is_valid_order"] = True

    if {"gross_sales", "discount_amount", "net_sales"}.issubset(df.columns):
        df["net_sales_reconcile_diff"] = (
            df["net_sales"] - (df["gross_sales"] - df["discount_amount"])
        ).round(4)
        sales_diff_gt_2c = int((df["net_sales_reconcile_diff"].abs() > 0.02).sum())
    else:
        sales_diff_gt_2c = 0

    if {"gross_sales", "discount_amount", "discount_rate_reported"}.issubset(df.columns):
        calc_disc = df["gross_sales"] * df["discount_rate_reported"]
        disc_mismatch = int(((df["discount_amount"] - calc_disc).abs() > 0.05).sum())
    else:
        disc_mismatch = 0

    # Unique Category Id vs Name audit
    if {"category_id", "category_name", "department_name"}.issubset(df.columns):
        cat_df = df[["category_id", "category_name", "department_name"]].drop_duplicates()
        dup_names = cat_df[cat_df.duplicated("category_name", keep=False)]["category_name"].unique().tolist()
    else:
        dup_names = []

    # 15. Flag IQR & Z-score outliers (preserving all rows!)
    df, outlier_summary = flag_outliers_iqr_zscore(df)

    # Sort deterministically by primary key
    if "order_item_id" in df.columns:
        df = df.sort_values("order_item_id", kind="mergesort").reset_index(drop=True)

    # Populate business rules and post-cleaning profile
    audit["business_rules"] = {
        "primary_key_unique": bool(df["order_item_id"].is_unique) if "order_item_id" in df.columns else None,
        "invalid_ship_sequence_rows": int(df["is_invalid_ship_sequence"].sum()),
        "invalid_quantity_rows": int(df["is_invalid_quantity"].sum()),
        "nonpositive_net_sales_rows": int(df["is_nonpositive_net_sales"].sum()),
        "canceled_or_fraud_rows": int((~df["is_valid_order"]).sum()),
        "net_sales_vs_gross_minus_discount_gt_0_02": sales_diff_gt_2c,
        "discount_vs_reported_rate_gt_0_05": disc_mismatch,
        "negative_profit_rows": int((df["profit"] < 0).sum()) if "profit" in df.columns else 0,
        "duplicate_category_names_across_ids": dup_names,
    }
    audit["outliers"] = outlier_summary
    audit["after"] = _profile_snapshot(df)
    audit["after"]["rows_retained_pct"] = round(
        (len(df) / max(len(raw_df), 1)) * 100, 4
    )
    audit["after"]["distinct_orders"] = int(df["order_id"].nunique()) if "order_id" in df.columns else 0
    audit["after"]["distinct_customers"] = int(df["customer_id"].nunique()) if "customer_id" in df.columns else 0
    audit["after"]["distinct_products"] = int(df["product_id"].nunique()) if "product_id" in df.columns else 0
    audit["after"]["remaining_missing_by_column"] = {
        k: int(v) for k, v in df.isna().sum().items() if v > 0
    }

    return df, audit


def run_cleaning(
    raw_path: Path = RAW_CSV_PATH,
    output_path: Path = CLEANED_CSV_PATH,
    report_path: Path = QUALITY_REPORT_JSON,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Execute end-to-end cleaning from raw CSV and persist cleaned CSV and audit JSON."""
    PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
    raw_df = load_raw_data(raw_path)
    cleaned_df, audit = clean_retail_data(raw_df)
    cleaned_df.to_csv(output_path, index=False, encoding="utf-8")
    report_path.write_text(json.dumps(audit, indent=2, default=str), encoding="utf-8")
    try:
        display_out = output_path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
    except ValueError:
        display_out = output_path.name
    print(
        f"Cleaned {audit['before']['row_count']:,} -> {audit['after']['row_count']:,} rows "
        f"({audit['before']['column_count']} -> {audit['after']['column_count']} columns). "
        f"Saved to {display_out}"
    )
    return cleaned_df, audit


if __name__ == "__main__":
    run_cleaning()
