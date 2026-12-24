"""Integration tests reconciling processed data, SQLite star schema, Excel, and visuals."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import openpyxl
import pandas as pd
import pytest

from scripts.config import (
    CLEANED_CSV_PATH,
    EXCEL_OUTPUT_PATH,
    ORDERS_CSV_PATH,
    QUALITY_REPORT_JSON,
    SQLITE_DB_PATH,
    TRANSFORMED_CSV_PATH,
    VISUALS_DIR,
)
from scripts.etl import load_sqlite_warehouse
from scripts.transformation import compute_aov

pytestmark = pytest.mark.integration


def _require_exists(path: Path) -> None:
    if not path.exists():
        pytest.skip(f"Required pipeline artifact missing: {path}")


def test_processed_artifacts_and_quality_audit() -> None:
    for p in (CLEANED_CSV_PATH, TRANSFORMED_CSV_PATH, ORDERS_CSV_PATH, QUALITY_REPORT_JSON):
        _require_exists(p)

    audit = json.loads(QUALITY_REPORT_JSON.read_text(encoding="utf-8"))
    assert audit["before"]["row_count"] == 180519
    assert audit["after"]["row_count"] == 180519
    assert audit["business_rules"]["primary_key_unique"] is True
    assert audit["business_rules"]["invalid_ship_sequence_rows"] == 0
    assert audit["business_rules"]["invalid_quantity_rows"] == 0
    assert audit["modifications"]["customer_column_shift_rows_repaired"] == 3
    assert "Electronics" in audit["business_rules"]["duplicate_category_names_across_ids"]


def test_python_to_sqlite_star_schema_reconciliation() -> None:
    _require_exists(TRANSFORMED_CSV_PATH)
    _require_exists(SQLITE_DB_PATH)

    df = pd.read_csv(TRANSFORMED_CSV_PATH, low_memory=False)
    valid = df[df["is_valid_order"].astype(bool)]

    conn = sqlite3.connect(SQLITE_DB_PATH)
    try:
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        row = conn.execute(
            """SELECT COUNT(*), COUNT(DISTINCT order_id), COUNT(DISTINCT customer_key),
                      ROUND(SUM(gross_sales), 2), ROUND(SUM(discount_amount), 2),
                      ROUND(SUM(net_sales), 2), ROUND(SUM(profit), 2),
                      ROUND(SUM(net_sales) / COUNT(DISTINCT order_id), 2)
               FROM vw_valid_sales"""
        ).fetchone()
        dup_cat = conn.execute(
            "SELECT COUNT(DISTINCT category_id) FROM dim_product WHERE category_name = 'Electronics'"
        ).fetchone()[0]
    finally:
        conn.close()

    assert row[0] == len(valid)
    assert row[1] == valid["order_id"].nunique()
    assert row[2] == valid["customer_id"].nunique()
    assert row[3] == pytest.approx(valid["gross_sales"].sum(), abs=0.05)
    assert row[4] == pytest.approx(valid["discount_amount"].sum(), abs=0.05)
    assert row[5] == pytest.approx(valid["net_sales"].sum(), abs=0.05)
    assert row[6] == pytest.approx(valid["profit"].sum(), abs=0.05)
    assert row[7] == pytest.approx(compute_aov(df, valid_only=True), abs=0.01)
    assert dup_cat == 2


def test_etl_sqlite_repeatability_and_idempotency(tmp_path: Path) -> None:
    _require_exists(CLEANED_CSV_PATH)
    sample = pd.read_csv(CLEANED_CSV_PATH, nrows=500, low_memory=False)
    db_file = tmp_path / "repeat_test.db"
    res1 = load_sqlite_warehouse(sample, db_path=db_file)
    res2 = load_sqlite_warehouse(sample, db_path=db_file)
    assert res1["reconciled"] is True
    assert res2["reconciled"] is True
    assert res1["fk_violations"] == 0
    assert res1["table_counts"] == res2["table_counts"]
    assert res1["valid_kpis"] == res2["valid_kpis"]


def test_excel_workbook_structure_and_cached_kpis() -> None:
    _require_exists(EXCEL_OUTPUT_PATH)
    wb_val = openpyxl.load_workbook(EXCEL_OUTPUT_PATH, data_only=True)
    expected_sheets = {
        "Dashboard", "KPI_Summary", "Monthly_Performance",
        "Sales_Profit_Analysis", "Product_Analysis", "Customer_Analysis",
        "Regional_Analysis", "Data_Dictionary", "Data_Sample",
    }
    assert expected_sheets.issubset(set(wb_val.sheetnames))

    # Verify zero Excel formula error tokens in cached values
    err_tokens = ("#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!")
    errors = []
    for name in wb_val.sheetnames:
        ws = wb_val[name]
        for row in ws.iter_rows(values_only=True):
            for val in row:
                if isinstance(val, str) and any(val.startswith(tok) for tok in err_tokens):
                    errors.append((name, val))
    assert errors == [], f"Excel cached formula errors found: {errors[:10]}"

    dash = wb_val["Dashboard"]
    assert dash["A7"].value == pytest.approx(31644665.08, abs=0.1)
    assert dash["C7"].value == pytest.approx(3806420.63, abs=0.1)
    assert dash["G7"].value == 62897
    assert dash["I7"].value == pytest.approx(503.12, abs=0.02)
    wb_val.close()


def test_visualizations_exist_and_nonempty() -> None:
    _require_exists(VISUALS_DIR)
    pngs = sorted(VISUALS_DIR.glob("*.png"))
    htmls = sorted(VISUALS_DIR.glob("*.html"))
    assert len(pngs) >= 16
    assert len(htmls) >= 3
    for p in pngs + htmls:
        assert p.stat().st_size > 10_000, f"Chart appears unexpectedly tiny: {p.name}"
