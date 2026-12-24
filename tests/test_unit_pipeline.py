"""Unit and boundary tests for cleaning, transformation, ETL helpers, and static SQL checks.

These tests run cleanly without downloading the full dataset or connecting to MySQL.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from scripts.cleaning import clean_retail_data, flag_outliers_iqr_zscore
from scripts.config import SQL_DIR
from scripts.etl import STAGING_COLUMNS, prepare_staging_frame, validate_sql_files
from scripts.transformation import (
    build_product_metrics,
    build_region_metrics,
    compute_aov,
    safe_divide,
    transform_retail_data,
)


def _make_sample_raw() -> pd.DataFrame:
    """Synthetic minimal raw DataCo-shaped DataFrame exercising boundary cases."""
    return pd.DataFrame([
        {
            "Order Item Id": 1, "Order Id": 100,
            "order date (DateOrders)": "1/10/2016 10:00",
            "shipping date (DateOrders)": "1/13/2016 10:00",
            "Days for shipping (real)": 3, "Days for shipment (scheduled)": 4,
            "Shipping Mode": "Standard Class", "Delivery Status": "Advance shipping",
            "Late_delivery_risk": 0, "Order Status": "COMPLETE", "Type": "DEBIT",
            "Customer Id": 10, "Customer Fname": "  Alice ", "Customer Lname": "Smith",
            "Customer Segment": "Consumer", "Customer City": "Los Angeles",
            "Customer State": "CA", "Customer Street": "123 Main St",
            "Customer Zipcode": 90001.0, "Customer Country": "EE. UU.",
            "Customer Email": "XXXXXXXXX", "Customer Password": "XXXXXXXXX",
            "Latitude": 34.05, "Longitude": -118.24,
            "Market": "USCA", "Order Region": "West of USA",
            "Order Country": "Estados Unidos", "Order State": "California",
            "Order City": "  Los   Angeles ", "Order Zipcode": 90001.0,
            "Department Id": 2, "Department Name": "Fitness",
            "Category Id": 13, "Category Name": "Electronics",
            "Product Card Id": 501, "Product Name": "Widget A",
            "Product Price": 100.0, "Product Description": np.nan,
            "Product Image": "http://example.com/a.jpg", "Product Status": 0,
            "Order Item Quantity": 2, "Sales": 200.0,
            "Order Item Discount": 20.0, "Order Item Discount Rate": 0.10,
            "Order Item Total": 180.0, "Order Profit Per Order": 36.0,
            "Order Item Profit Ratio": 0.20,
            "Order Customer Id": 10, "Order Item Cardprod Id": 501,
            "Product Category Id": 13, "Benefit per order": 36.0,
            "Sales per customer": 180.0, "Order Item Product Price": 100.0,
        },
        {
            # Second line item in SAME order (100) — tests multi-item AOV & negative profit!
            "Order Item Id": 2, "Order Id": 100,
            "order date (DateOrders)": "1/10/2016 10:00",
            "shipping date (DateOrders)": "1/13/2016 10:00",
            "Days for shipping (real)": 3, "Days for shipment (scheduled)": 4,
            "Shipping Mode": "Standard Class", "Delivery Status": "Advance shipping",
            "Late_delivery_risk": 0, "Order Status": "COMPLETE", "Type": "DEBIT",
            "Customer Id": 10, "Customer Fname": "Alice", "Customer Lname": "Smith",
            "Customer Segment": "Consumer", "Customer City": "Los Angeles",
            "Customer State": "CA", "Customer Street": "123 Main St",
            "Customer Zipcode": 90001.0, "Customer Country": "EE. UU.",
            "Customer Email": "XXXXXXXXX", "Customer Password": "XXXXXXXXX",
            "Latitude": 34.05, "Longitude": -118.24,
            "Market": "USCA", "Order Region": "West of USA",
            "Order Country": "Estados Unidos", "Order State": "California",
            "Order City": "Los Angeles", "Order Zipcode": 90001.0,
            "Department Id": 6, "Department Name": "Outdoors",
            "Category Id": 37, "Category Name": "Electronics",
            "Product Card Id": 502, "Product Name": "Widget B",
            "Product Price": 50.0, "Product Description": np.nan,
            "Product Image": "http://example.com/b.jpg", "Product Status": 0,
            "Order Item Quantity": 1, "Sales": 50.0,
            "Order Item Discount": 0.0, "Order Item Discount Rate": 0.0,
            "Order Item Total": 50.0, "Order Profit Per Order": -15.0,
            "Order Item Profit Ratio": -0.30,
            "Order Customer Id": 10, "Order Item Cardprod Id": 502,
            "Product Category Id": 37, "Benefit per order": -15.0,
            "Sales per customer": 50.0, "Order Item Product Price": 50.0,
        },
        {
            # Repeat customer (10), column-shift defect, missing Lname, missing Order Zipcode, invalid ship sequence!
            "Order Item Id": 3, "Order Id": 101,
            "order date (DateOrders)": "2/15/2016 09:00",
            "shipping date (DateOrders)": "2/14/2016 09:00",  # Ship BEFORE order!
            "Days for shipping (real)": 0, "Days for shipment (scheduled)": 2,
            "Shipping Mode": "First Class", "Delivery Status": "Shipping on time",
            "Late_delivery_risk": 0, "Order Status": "COMPLETE", "Type": "CASH",
            "Customer Id": 20, "Customer Fname": "Bob", "Customer Lname": np.nan,
            "Customer Segment": "Corporate", "Customer City": "CA",
            "Customer State": "91732", "Customer Street": "456 Oak Ave",
            "Customer Zipcode": np.nan, "Customer Country": "EE. UU.",
            "Customer Email": "XXXXXXXXX", "Customer Password": "XXXXXXXXX",
            "Latitude": 34.07, "Longitude": -118.03,
            "Market": "Europe", "Order Region": "Western Europe",
            "Order Country": "Francia", "Order State": "Ile-de-France",
            "Order City": "Paris", "Order Zipcode": np.nan,
            "Department Id": 2, "Department Name": "Fitness",
            "Category Id": 13, "Category Name": "Electronics",
            "Product Card Id": 501, "Product Name": "Widget A",
            "Product Price": 100.0, "Product Description": np.nan,
            "Product Image": "http://example.com/a.jpg", "Product Status": 0,
            "Order Item Quantity": 1, "Sales": 0.0,  # Zero revenue boundary!
            "Order Item Discount": 0.0, "Order Item Discount Rate": 0.0,
            "Order Item Total": 0.0, "Order Profit Per Order": 0.0,
            "Order Item Profit Ratio": 0.0,
            "Order Customer Id": 20, "Order Item Cardprod Id": 501,
            "Product Category Id": 13, "Benefit per order": 0.0,
            "Sales per customer": 0.0, "Order Item Product Price": 100.0,
        },
        {
            # Canceled order (must be excluded from valid KPIs)
            "Order Item Id": 4, "Order Id": 102,
            "order date (DateOrders)": "not-a-date",  # Invalid date boundary!
            "shipping date (DateOrders)": "3/05/2016 12:00",
            "Days for shipping (real)": 2, "Days for shipment (scheduled)": 2,
            "Shipping Mode": "Second Class", "Delivery Status": "Shipping canceled",
            "Late_delivery_risk": 0, "Order Status": "CANCELED", "Type": "TRANSFER",
            "Customer Id": 10, "Customer Fname": "Alice", "Customer Lname": "Smith",
            "Customer Segment": "Consumer", "Customer City": "Los Angeles",
            "Customer State": "CA", "Customer Street": "123 Main St",
            "Customer Zipcode": 90001.0, "Customer Country": "EE. UU.",
            "Customer Email": "XXXXXXXXX", "Customer Password": "XXXXXXXXX",
            "Latitude": 34.05, "Longitude": -118.24,
            "Market": "LATAM", "Order Region": "South America",
            "Order Country": "Brasil", "Order State": "Sao Paulo",
            "Order City": "Sao Paulo", "Order Zipcode": np.nan,
            "Department Id": 6, "Department Name": "Outdoors",
            "Category Id": 37, "Category Name": "Electronics",
            "Product Card Id": 502, "Product Name": "Widget B",
            "Product Price": 50.0, "Product Description": np.nan,
            "Product Image": "http://example.com/b.jpg", "Product Status": 0,
            "Order Item Quantity": 3, "Sales": 150.0,
            "Order Item Discount": 0.0, "Order Item Discount Rate": 0.0,
            "Order Item Total": 150.0, "Order Profit Per Order": 25.0,
            "Order Item Profit Ratio": 0.1667,
            "Order Customer Id": 10, "Order Item Cardprod Id": 502,
            "Product Category Id": 37, "Benefit per order": 25.0,
            "Sales per customer": 150.0, "Order Item Product Price": 50.0,
        },
    ])


def test_safe_divide_handles_zero_and_nonfinite() -> None:
    res = safe_divide(np.array([10.0, 5.0, 1.0]), np.array([2.0, 0.0, np.nan]))
    assert res[0] == pytest.approx(5.0)
    assert np.isnan(res[1])
    assert np.isnan(res[2])


def test_cleaning_repairs_shift_trims_ws_and_handles_boundaries() -> None:
    raw = pd.concat([_make_sample_raw(), _make_sample_raw().iloc[[0]]], ignore_index=True)
    cleaned, audit = clean_retail_data(raw)

    # Exact duplicate dropped, legitimate 4 rows preserved (incl. negative profit & zero revenue)
    assert audit["modifications"]["exact_duplicates_removed"] == 1
    assert len(cleaned) == 4
    assert cleaned["order_item_id"].is_unique

    # Whitespace trimmed and country normalized
    row1 = cleaned[cleaned["order_item_id"] == 1].iloc[0]
    assert row1["customer_code"] == "CUST-00010"
    assert row1["order_city"] == "Los Angeles"
    assert row1["customer_country"] == "United States"
    # Synthetic PII-like fields minimized away
    for dropped_col in ("customer_first_name", "customer_last_name", "customer_street"):
        assert dropped_col not in cleaned.columns

    # Column-shift defect repaired cleanly
    row3 = cleaned[cleaned["order_item_id"] == 3].iloc[0]
    assert row3["customer_row_shifted_flag"] is True or bool(row3["customer_row_shifted_flag"])
    assert row3["customer_state"] == "CA"
    assert row3["customer_zipcode"] == "91732"
    assert row3["customer_city"] == "Unknown"
    assert audit["modifications"]["raw_missing_customer_last_name_count"] == 1
    assert pd.isna(row3["order_zipcode"])
    assert bool(row3["is_invalid_ship_sequence"]) is True
    assert bool(row3["is_nonpositive_net_sales"]) is True

    # Invalid date coerced to NaT and canceled order flagged invalid
    row4 = cleaned[cleaned["order_item_id"] == 4].iloc[0]
    assert pd.isna(row4["order_date"])
    assert bool(row4["is_valid_order"]) is False
    assert audit["modifications"]["invalid_order_dates"] == 1

    # Negative profit preserved
    assert (cleaned["profit"] < 0).sum() == 1


def test_cleaning_handles_duplicate_primary_keys() -> None:
    raw = _make_sample_raw()
    dup = raw.iloc[[0]].copy()
    dup["Order Item Quantity"] = 99  # Different row values, same PK
    combined = pd.concat([raw, dup], ignore_index=True)
    cleaned, audit = clean_retail_data(combined)
    assert audit["modifications"]["duplicate_order_item_ids_removed"] == 1
    assert cleaned["order_item_id"].is_unique


def test_outlier_flagging_preserves_rows() -> None:
    df = pd.DataFrame({
        "gross_sales": [10, 11, 10, 12, 11, 10, 11, 1000],
        "net_sales": [9, 10, 9, 11, 10, 9, 10, 950],
        "discount_amount": [1, 1, 1, 1, 1, 1, 1, 50],
        "profit": [2, 2, 2, 2, 2, 2, 2, -500],
        "shipping_days_actual": [3, 3, 3, 3, 3, 3, 3, 3],
    })
    flagged, summary = flag_outliers_iqr_zscore(df)
    assert len(flagged) == len(df)
    assert bool(flagged.loc[7, "outlier_iqr_gross_sales"]) is True
    assert summary["gross_sales"]["iqr_outlier_count"] == 1


def test_transformation_aov_margin_and_repeat_customers() -> None:
    cleaned, _ = clean_retail_data(_make_sample_raw())
    transformed, orders = transform_retail_data(cleaned)

    # Order 100 has 2 items ($180 + $50 = $230), Order 101 has $0, Order 102 is CANCELED ($150)
    assert compute_aov(transformed, valid_only=True) == pytest.approx((180.0 + 50.0 + 0.0) / 2)
    assert compute_aov(transformed, valid_only=False) == pytest.approx((180.0 + 50.0 + 0.0 + 150.0) / 3)
    # Line-item mean must NOT equal true AOV for multi-line orders
    valid_line_mean = transformed.loc[transformed["is_valid_order"], "net_sales"].mean()
    assert valid_line_mean == pytest.approx(230.0 / 3)
    assert valid_line_mean != compute_aov(transformed, valid_only=True)

    # Zero-revenue profit margin must be NaN, not Inf
    row3 = transformed[transformed["order_item_id"] == 3].iloc[0]
    assert pd.isna(row3["profit_margin_pct"])
    assert pd.isna(row3["shipping_days_computed"])  # invalid ship sequence

    # Duplicate category name disambiguated
    labels = set(transformed["category_full_label"].unique())
    assert "Fitness / Electronics" in labels
    assert "Outdoors / Electronics" in labels
    assert len(orders) == 3


def test_empty_groups_return_empty_frames_and_nan_aov() -> None:
    cleaned, _ = clean_retail_data(_make_sample_raw())
    transformed, _ = transform_retail_data(cleaned)
    empty = transformed.iloc[0:0].copy()

    assert np.isnan(compute_aov(empty, valid_only=True))
    assert build_product_metrics(empty).empty
    assert build_region_metrics(empty).empty


def test_prepare_staging_frame_matches_schema_columns() -> None:
    cleaned, _ = clean_retail_data(_make_sample_raw())
    stg = prepare_staging_frame(cleaned)
    assert list(stg.columns) == STAGING_COLUMNS
    assert set(stg["is_valid_order"].unique()).issubset({0, 1})


def test_static_sql_validation_passes_with_72_queries() -> None:
    report = validate_sql_files(SQL_DIR)
    assert report["valid"] is True, f"SQL errors: {report['errors']}"
    assert report["files"]["analytics.sql"]["query_count"] == 72
    assert report["unknown_table_references"] == []
