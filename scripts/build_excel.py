"""Build the formula-driven Excel analytical workbook and interactive dashboard."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule, DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo

from scripts.config import EXCEL_OUTPUT_PATH, TRANSFORMED_CSV_PATH

# Visual design system matching Matplotlib charts
NAVY = "1B4965"
TEAL = "2A9D8F"
CORAL = "E76F51"
SLATE_LIGHT = "F1F5F9"
SLATE_ALT = "F8FAFC"
BORDER_COLOR = "CBD5E1"
WHITE = "FFFFFF"
INK = "1D2D3A"
MUTED = "64748B"

THIN_BORDER = Border(
    left=Side(style="thin", color=BORDER_COLOR),
    right=Side(style="thin", color=BORDER_COLOR),
    top=Side(style="thin", color=BORDER_COLOR),
    bottom=Side(style="thin", color=BORDER_COLOR),
)
HEADER_FILL = PatternFill("solid", fgColor=NAVY)
SUBHEADER_FILL = PatternFill("solid", fgColor=SLATE_LIGHT)
ALT_FILL = PatternFill("solid", fgColor=SLATE_ALT)
CARD_FILL = PatternFill("solid", fgColor=SLATE_ALT)
ACCENT_FILL = PatternFill("solid", fgColor="E6F4F1")

TITLE_FONT = Font(name="Calibri", size=16, bold=True, color=WHITE)
SUBTITLE_FONT = Font(name="Calibri", size=10, italic=True, color="E2E8F0")
SECTION_FONT = Font(name="Calibri", size=11, bold=True, color=NAVY)
HEADER_FONT = Font(name="Calibri", size=10, bold=True, color=WHITE)
BODY_FONT = Font(name="Calibri", size=10, color=INK)
BOLD_FONT = Font(name="Calibri", size=10, bold=True, color=INK)
KPI_LABEL_FONT = Font(name="Calibri", size=9, bold=True, color=MUTED)
KPI_VAL_FONT = Font(name="Calibri", size=16, bold=True, color=NAVY)


def _style_banner(ws: openpyxl.worksheet.worksheet.Worksheet, max_col: int, title: str, subtitle: str) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    for r in (1, 2):
        for c in range(1, max_col + 1):
            ws.cell(r, c).fill = HEADER_FILL
    c1 = ws.cell(1, 1, title)
    c1.font = TITLE_FONT
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    c2 = ws.cell(2, 1, subtitle)
    c2.font = SUBTITLE_FONT
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30
    ws.row_dimensions[2].height = 19
    ws.views.sheetView[0].showGridLines = False


def _style_header_row(ws: openpyxl.worksheet.worksheet.Worksheet, row: int, headers: list[str], start_col: int = 1) -> None:
    for idx, text in enumerate(headers):
        cell = ws.cell(row, start_col + idx, text)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[row].height = 24


def _autofit(ws: openpyxl.worksheet.worksheet.Worksheet, min_w: int = 11, max_w: int = 42, extra: int = 3) -> None:
    widths: dict[int, int] = {}
    for row in ws.iter_rows():
        for cell in row:
            if cell.value is None or str(cell.value).startswith("="):
                continue
            if cell.row <= 2:
                continue
            val_len = len(str(cell.value))
            col = cell.column
            if val_len > widths.get(col, 0):
                widths[col] = val_len
    for col, w in widths.items():
        ws.column_dimensions[get_column_letter(col)].width = max(min_w, min(max_w, w + extra))


def _style_data_row(ws: openpyxl.worksheet.worksheet.Worksheet, row: int, start_col: int, end_col: int, alt: bool) -> None:
    fill = ALT_FILL if alt else None
    for c in range(start_col, end_col + 1):
        cell = ws.cell(row, c)
        cell.font = BODY_FONT
        cell.border = THIN_BORDER
        if fill:
            cell.fill = fill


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

    def _lbl(r: pd.Series) -> str:
        rv, fv, mv = r["r_score"], r["f_score"], r["m_score"]
        if rv >= 4 and fv >= 4 and mv >= 4:
            return "Champions"
        if rv >= 3 and fv >= 4:
            return "Loyal Customers"
        if rv >= 4 and fv <= 2:
            return "Recent / New"
        if rv <= 2 and fv >= 3:
            return "At Risk"
        if rv == 1 and fv <= 2:
            return "Hibernating / Lost"
        return "Potential / Needs Attention"

    rfm["rfm_segment"] = rfm.apply(_lbl, axis=1)
    return rfm


def build_workbook(
    input_path: Path = TRANSFORMED_CSV_PATH,
    output_path: Path = EXCEL_OUTPUT_PATH,
) -> Path:
    """Create the multi-sheet formula-driven Excel analytical workbook."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(input_path, low_memory=False)
    df["order_date"] = pd.to_datetime(df["order_date"])
    valid = df[df["is_valid_order"].astype(bool)].copy()
    excl = df[~df["is_valid_order"].astype(bool)].copy()

    wb = openpyxl.Workbook()
    # Sheet ordering
    ws_dash = wb.active
    ws_dash.title = "Dashboard"
    ws_kpi = wb.create_sheet("KPI_Summary")
    ws_monthly = wb.create_sheet("Monthly_Performance")
    ws_cat = wb.create_sheet("Sales_Profit_Analysis")
    ws_prod = wb.create_sheet("Product_Analysis")
    ws_cust = wb.create_sheet("Customer_Analysis")
    ws_reg = wb.create_sheet("Regional_Analysis")
    ws_dict = wb.create_sheet("Data_Dictionary")
    ws_sample = wb.create_sheet("Data_Sample")

    # ------------------------------------------------------------------
    # 1. Monthly_Performance (full 37 months, 100% dataset reconciled)
    # ------------------------------------------------------------------
    monthly = (
        valid.groupby(["order_year", "order_year_month"], as_index=False)
        .agg(
            line_items=("order_item_id", "count"),
            valid_orders=("order_id", "nunique"),
            units_sold=("quantity", "sum"),
            gross_sales=("gross_sales", "sum"),
            discount_amount=("discount_amount", "sum"),
            net_sales=("net_sales", "sum"),
            profit=("profit", "sum"),
            late_risk_items=("late_delivery_risk", "sum"),
        )
        .sort_values("order_year_month")
        .reset_index(drop=True)
    )
    _style_banner(
        ws_monthly, 15,
        "Monthly Performance (Full Valid Dataset — 180,519 Line Items Scope)",
        "Excludes CANCELED & SUSPECTED_FRAUD orders. Note: Jan 2018 is the only month of 2018; Oct 2017 marks single-item basket regime shift.",
    )
    m_headers = [
        "Year", "Year-Month", "Line Items", "Valid Orders", "Units Sold",
        "Gross Sales", "Discounts", "Net Sales", "Profit", "Profit Margin %",
        "True AOV", "Items / Order", "MoM Sales Growth %", "Running Net Sales", "Late Risk %",
    ]
    _style_header_row(ws_monthly, 4, m_headers)
    start_m = 5
    for i, r in monthly.iterrows():
        rr = start_m + i
        ws_monthly.cell(rr, 1, int(r["order_year"]))
        ws_monthly.cell(rr, 2, str(r["order_year_month"]))
        ws_monthly.cell(rr, 3, int(r["line_items"]))
        ws_monthly.cell(rr, 4, int(r["valid_orders"]))
        ws_monthly.cell(rr, 5, int(r["units_sold"]))
        ws_monthly.cell(rr, 6, round(float(r["gross_sales"]), 2))
        ws_monthly.cell(rr, 7, round(float(r["discount_amount"]), 2))
        ws_monthly.cell(rr, 8, round(float(r["net_sales"]), 2))
        ws_monthly.cell(rr, 9, round(float(r["profit"]), 2))
        ws_monthly.cell(rr, 10, f"=IF(H{rr}=0,0,I{rr}/H{rr})")
        ws_monthly.cell(rr, 11, f"=IF(D{rr}=0,0,H{rr}/D{rr})")
        ws_monthly.cell(rr, 12, f"=IF(D{rr}=0,0,C{rr}/D{rr})")
        if i == 0:
            ws_monthly.cell(rr, 13, "")
        else:
            ws_monthly.cell(rr, 13, f"=IF(H{rr-1}=0,0,(H{rr}-H{rr-1})/H{rr-1})")
        ws_monthly.cell(rr, 14, f"=SUM($H${start_m}:H{rr})")
        ws_monthly.cell(rr, 15, round(float(r["late_risk_items"] / r["line_items"]), 6))
        _style_data_row(ws_monthly, rr, 1, 15, i % 2 == 1)
        for c in (3, 4, 5):
            ws_monthly.cell(rr, c).number_format = "#,##0"
        for c in (6, 7, 8, 9, 11, 14):
            ws_monthly.cell(rr, c).number_format = "$#,##0.00"
        ws_monthly.cell(rr, 12).number_format = "0.00"
        for c in (10, 13, 15):
            ws_monthly.cell(rr, c).number_format = "0.0%"
    end_m = start_m + len(monthly) - 1
    tot_m = end_m + 1
    ws_monthly.cell(tot_m, 2, "TOTAL").font = BOLD_FONT
    for col_idx in (3, 4, 5, 6, 7, 8, 9):
        col_l = get_column_letter(col_idx)
        c = ws_monthly.cell(tot_m, col_idx, f"=SUM({col_l}{start_m}:{col_l}{end_m})")
        c.font = BOLD_FONT
        c.number_format = "#,##0" if col_idx <= 5 else "$#,##0.00"
    ws_monthly.cell(tot_m, 10, f"=IF(H{tot_m}=0,0,I{tot_m}/H{tot_m})").number_format = "0.0%"
    ws_monthly.cell(tot_m, 11, f"=IF(D{tot_m}=0,0,H{tot_m}/D{tot_m})").number_format = "$#,##0.00"
    ws_monthly.cell(tot_m, 12, f"=IF(D{tot_m}=0,0,C{tot_m}/D{tot_m})").number_format = "0.00"
    ws_monthly.cell(tot_m, 15, f"=AVERAGE(O{start_m}:O{end_m})").number_format = "0.0%"
    for col_idx in range(1, 16):
        cell = ws_monthly.cell(tot_m, col_idx)
        cell.fill = SUBHEADER_FILL
        cell.border = THIN_BORDER
        cell.font = BOLD_FONT
    ws_monthly.freeze_panes = "C5"
    _autofit(ws_monthly)

    # ------------------------------------------------------------------
    # 2. KPI_Summary (Valid vs Excluded + Full-Year 2015–2017 YoY)
    # ------------------------------------------------------------------
    _style_banner(
        ws_kpi, 9,
        "Executive KPI Summary & Full-Dataset Reconciliation",
        "All totals computed directly from the 180,519-row cleaned dataset with formula reconciliation against Monthly_Performance.",
    )
    ws_kpi.cell(4, 1, "1. Revenue Scope Reconciliation (All Recorded vs. Valid vs. Excluded)").font = SECTION_FONT
    _style_header_row(ws_kpi, 5, [
        "Scope", "Line Items", "Distinct Orders", "Distinct Customers",
        "Gross Sales", "Discounts", "Net Sales", "Profit", "Margin %",
    ])
    scope_rows = [
        ("Valid Orders (excl. Canceled/Fraud)", len(valid), valid["order_id"].nunique(), valid["customer_id"].nunique(),
         valid["gross_sales"].sum(), valid["discount_amount"].sum(), valid["net_sales"].sum(), valid["profit"].sum()),
        ("Excluded (Canceled & Suspected Fraud)", len(excl), excl["order_id"].nunique(), excl["customer_id"].nunique(),
         excl["gross_sales"].sum(), excl["discount_amount"].sum(), excl["net_sales"].sum(), excl["profit"].sum()),
    ]
    for i, vals in enumerate(scope_rows):
        rr = 6 + i
        for c_idx, v in enumerate(vals, start=1):
            ws_kpi.cell(rr, c_idx, round(float(v), 2) if c_idx >= 5 else v)
        ws_kpi.cell(rr, 9, f"=IF(G{rr}=0,0,H{rr}/G{rr})")
        _style_data_row(ws_kpi, rr, 1, 9, i % 2 == 1)
        for c_idx in (2, 3, 4):
            ws_kpi.cell(rr, c_idx).number_format = "#,##0"
        for c_idx in (5, 6, 7, 8):
            ws_kpi.cell(rr, c_idx).number_format = "$#,##0.00"
        ws_kpi.cell(rr, 9).number_format = "0.00%"
    # Row 8 total recorded
    ws_kpi.cell(8, 1, "Total Recorded (Reconciles 100%)")
    for c_idx in range(2, 9):
        cl = get_column_letter(c_idx)
        ws_kpi.cell(8, c_idx, f"=SUM({cl}6:{cl}7)")
        ws_kpi.cell(8, c_idx).number_format = "#,##0" if c_idx <= 4 else "$#,##0.00"
    ws_kpi.cell(8, 9, "=IF(G8=0,0,H8/G8)").number_format = "0.00%"
    for c_idx in range(1, 10):
        cell = ws_kpi.cell(8, c_idx)
        cell.fill = SUBHEADER_FILL
        cell.font = BOLD_FONT
        cell.border = THIN_BORDER
    # Override distinct customer count on row 8 with true unique count (since customers can overlap valid/excluded!)
    ws_kpi.cell(8, 4, int(df["customer_id"].nunique()))

    ws_kpi.cell(10, 1, "2. Annual Valid Performance (Full Years 2015–2017 vs. Partial Jan 2018)").font = SECTION_FONT
    _style_header_row(ws_kpi, 11, [
        "Year", "Coverage", "Valid Orders", "Line Items", "Net Sales", "Profit", "Margin %", "True AOV", "YoY Sales Growth %",
    ])
    for i, yr in enumerate([2015, 2016, 2017, 2018]):
        rr = 12 + i
        ws_kpi.cell(rr, 1, yr)
        ws_kpi.cell(rr, 2, "Full Year (12 mo)" if yr <= 2017 else "Partial (Jan only)")
        ws_kpi.cell(rr, 3, f"=SUMIFS(Monthly_Performance!$D${start_m}:$D${end_m},Monthly_Performance!$A${start_m}:$A${end_m},A{rr})")
        ws_kpi.cell(rr, 4, f"=SUMIFS(Monthly_Performance!$C${start_m}:$C${end_m},Monthly_Performance!$A${start_m}:$A${end_m},A{rr})")
        ws_kpi.cell(rr, 5, f"=SUMIFS(Monthly_Performance!$H${start_m}:$H${end_m},Monthly_Performance!$A${start_m}:$A${end_m},A{rr})")
        ws_kpi.cell(rr, 6, f"=SUMIFS(Monthly_Performance!$I${start_m}:$I${end_m},Monthly_Performance!$A${start_m}:$A${end_m},A{rr})")
        ws_kpi.cell(rr, 7, f"=IF(E{rr}=0,0,F{rr}/E{rr})")
        ws_kpi.cell(rr, 8, f"=IF(C{rr}=0,0,E{rr}/C{rr})")
        ws_kpi.cell(rr, 9, "N/A" if yr in (2015, 2018) else f"=IF(E{rr-1}=0,0,(E{rr}-E{rr-1})/E{rr-1})")
        _style_data_row(ws_kpi, rr, 1, 9, i % 2 == 1)
        ws_kpi.cell(rr, 3).number_format = "#,##0"
        ws_kpi.cell(rr, 4).number_format = "#,##0"
        ws_kpi.cell(rr, 5).number_format = "$#,##0.00"
        ws_kpi.cell(rr, 6).number_format = "$#,##0.00"
        ws_kpi.cell(rr, 7).number_format = "0.00%"
        ws_kpi.cell(rr, 8).number_format = "$#,##0.00"
        if yr in (2016, 2017):
            ws_kpi.cell(rr, 9).number_format = "0.00%"

    ws_kpi.cell(17, 1, "3. Key Grain & Quality Check — AOV vs. Line-Item Average").font = SECTION_FONT
    _style_header_row(ws_kpi, 18, ["Metric", "Formula / Value", "Interpretation"])
    checks = [
        ("True Valid AOV (Order-Level)", "=G6/C6", "Total valid net sales divided by distinct valid orders."),
        ("Line-Item Avg Net Sales", "=G6/B6", "Average per line item — do NOT confuse with AOV."),
        ("AOV / Line-Item Ratio", "=B19/B20", "Reflects average line items per order across dataset."),
        ("Reconcile vs Monthly_Performance", f"=ROUND(G6-Monthly_Performance!H{tot_m},2)", "Must equal $0.00 (cross-sheet check)."),
    ]
    for i, (m_name, formula, note) in enumerate(checks):
        rr = 19 + i
        ws_kpi.cell(rr, 1, m_name)
        ws_kpi.cell(rr, 2, formula)
        ws_kpi.cell(rr, 3, note)
        _style_data_row(ws_kpi, rr, 1, 3, i % 2 == 1)
        ws_kpi.cell(rr, 2).number_format = "$#,##0.00" if i != 2 else "0.00\"x\""
    _autofit(ws_kpi, min_w=13, max_w=54)

    # ------------------------------------------------------------------
    # 3. Sales_Profit_Analysis (All 11 Departments + All 51 Categories)
    # ------------------------------------------------------------------
    dept_agg = (
        valid.groupby("department_name", as_index=False)
        .agg(
            orders=("order_id", "nunique"),
            units=("quantity", "sum"),
            gross_sales=("gross_sales", "sum"),
            discount_amount=("discount_amount", "sum"),
            net_sales=("net_sales", "sum"),
            profit=("profit", "sum"),
            loss_items=("is_loss_making", "sum"),
            line_items=("order_item_id", "count"),
        )
        .sort_values("net_sales", ascending=False)
        .reset_index(drop=True)
    )
    cat_agg = (
        valid.groupby(["category_id", "department_name", "category_name", "category_full_label"], as_index=False)
        .agg(
            line_items=("order_item_id", "count"),
            units=("quantity", "sum"),
            net_sales=("net_sales", "sum"),
            profit=("profit", "sum"),
            discount_amount=("discount_amount", "sum"),
            gross_sales=("gross_sales", "sum"),
        )
        .sort_values("net_sales", ascending=False)
        .reset_index(drop=True)
    )
    _style_banner(
        ws_cat, 10,
        "Department & Category Sales and Profitability Analysis",
        "Category ID preserved to distinguish Electronics in Footwear (ID 13) vs. Outdoors (ID 37). Valid orders only.",
    )
    ws_cat.cell(4, 1, "Department Performance Summary (11 Departments)").font = SECTION_FONT
    _style_header_row(ws_cat, 5, [
        "Department", "Orders", "Units", "Gross Sales", "Net Sales", "Profit",
        "Margin %", "Sales Share %", "Avg Discount %", "Loss Item %",
    ])
    d_start, d_end = 6, 5 + len(dept_agg)
    for i, r in dept_agg.iterrows():
        rr = d_start + i
        ws_cat.cell(rr, 1, str(r["department_name"]))
        ws_cat.cell(rr, 2, int(r["orders"]))
        ws_cat.cell(rr, 3, int(r["units"]))
        ws_cat.cell(rr, 4, round(float(r["gross_sales"]), 2))
        ws_cat.cell(rr, 5, round(float(r["net_sales"]), 2))
        ws_cat.cell(rr, 6, round(float(r["profit"]), 2))
        ws_cat.cell(rr, 7, f"=IF(E{rr}=0,0,F{rr}/E{rr})")
        ws_cat.cell(rr, 8, f"=IF(SUM($E${d_start}:$E${d_end})=0,0,E{rr}/SUM($E${d_start}:$E${d_end}))")
        ws_cat.cell(rr, 9, f"=IF(D{rr}=0,0,{round(float(r['discount_amount']), 2)}/D{rr})")
        ws_cat.cell(rr, 10, round(float(r["loss_items"] / r["line_items"]), 6))
        _style_data_row(ws_cat, rr, 1, 10, i % 2 == 1)
        for c in (2, 3):
            ws_cat.cell(rr, c).number_format = "#,##0"
        for c in (4, 5, 6):
            ws_cat.cell(rr, c).number_format = "$#,##0.00"
        for c in (7, 8, 9, 10):
            ws_cat.cell(rr, c).number_format = "0.0%"

    c_title_r = d_end + 2
    ws_cat.cell(c_title_r, 1, "Category Performance Detail (All 51 Category IDs)").font = SECTION_FONT
    _style_header_row(ws_cat, c_title_r + 1, [
        "Category ID", "Department", "Category Name", "Full Label", "Line Items",
        "Units", "Net Sales", "Profit", "Margin %", "Revenue Rank",
    ])
    c_start = c_title_r + 2
    c_end = c_start + len(cat_agg) - 1
    for i, r in cat_agg.iterrows():
        rr = c_start + i
        ws_cat.cell(rr, 1, int(r["category_id"]))
        ws_cat.cell(rr, 2, str(r["department_name"]))
        ws_cat.cell(rr, 3, str(r["category_name"]))
        ws_cat.cell(rr, 4, str(r["category_full_label"]))
        ws_cat.cell(rr, 5, int(r["line_items"]))
        ws_cat.cell(rr, 6, int(r["units"]))
        ws_cat.cell(rr, 7, round(float(r["net_sales"]), 2))
        ws_cat.cell(rr, 8, round(float(r["profit"]), 2))
        ws_cat.cell(rr, 9, f"=IF(G{rr}=0,0,H{rr}/G{rr})")
        ws_cat.cell(rr, 10, f"=RANK(G{rr},$G${c_start}:$G${c_end},0)")
        _style_data_row(ws_cat, rr, 1, 10, i % 2 == 1)
        for c in (5, 6, 10):
            ws_cat.cell(rr, c).number_format = "#,##0"
        for c in (7, 8):
            ws_cat.cell(rr, c).number_format = "$#,##0.00"
        ws_cat.cell(rr, 9).number_format = "0.0%"
    ws_cat.conditional_formatting.add(
        f"I{c_start}:I{c_end}",
        ColorScaleRule(start_type="num", start_value=0, start_color="F8696B", mid_type="num", mid_value=0.12, mid_color="FFEB84", end_type="num", end_value=0.22, end_color="63BE7B"),
    )
    _autofit(ws_cat)

    # ------------------------------------------------------------------
    # 4. Product_Analysis (All 118 products + Pareto 80/20 formulas)
    # ------------------------------------------------------------------
    prod_agg = (
        valid.groupby(["product_id", "product_name", "category_full_label"], as_index=False)
        .agg(
            line_items=("order_item_id", "count"),
            units=("quantity", "sum"),
            net_sales=("net_sales", "sum"),
            profit=("profit", "sum"),
            loss_items=("is_loss_making", "sum"),
        )
        .sort_values("net_sales", ascending=False)
        .reset_index(drop=True)
    )
    _style_banner(
        ws_prod, 11,
        "Product Performance & Pareto (80/20) Revenue Concentration",
        "All 118 active products sorted by valid net sales. Cumulative share and Pareto classification are live Excel formulas.",
    )
    _style_header_row(ws_prod, 4, [
        "Product ID", "Product Name", "Department / Category", "Line Items", "Units",
        "Net Sales", "Profit", "Margin %", "Loss Rate %", "Cum. Revenue %", "Pareto Class",
    ])
    p_start = 5
    p_end = p_start + len(prod_agg) - 1
    for i, r in prod_agg.iterrows():
        rr = p_start + i
        ws_prod.cell(rr, 1, int(r["product_id"]))
        ws_prod.cell(rr, 2, str(r["product_name"]))
        ws_prod.cell(rr, 3, str(r["category_full_label"]))
        ws_prod.cell(rr, 4, int(r["line_items"]))
        ws_prod.cell(rr, 5, int(r["units"]))
        ws_prod.cell(rr, 6, round(float(r["net_sales"]), 2))
        ws_prod.cell(rr, 7, round(float(r["profit"]), 2))
        ws_prod.cell(rr, 8, f"=IF(F{rr}=0,0,G{rr}/F{rr})")
        ws_prod.cell(rr, 9, round(float(r["loss_items"] / r["line_items"]), 6))
        ws_prod.cell(rr, 10, f"=IF(SUM($F${p_start}:$F${p_end})=0,0,SUM($F${p_start}:F{rr})/SUM($F${p_start}:$F${p_end}))")
        ws_prod.cell(rr, 11, f"=IF(J{rr}<=0.8,\"Top 80% Core\",\"Long Tail 20%\")")
        _style_data_row(ws_prod, rr, 1, 11, i % 2 == 1)
        for c in (4, 5):
            ws_prod.cell(rr, c).number_format = "#,##0"
        for c in (6, 7):
            ws_prod.cell(rr, c).number_format = "$#,##0.00"
        for c in (8, 9, 10):
            ws_prod.cell(rr, c).number_format = "0.0%"
    ws_prod.conditional_formatting.add(f"F{p_start}:F{p_end}", DataBarRule(start_type="min", end_type="max", color="5FA8D3"))
    ws_prod.freeze_panes = "C5"
    _autofit(ws_prod, min_w=11, max_w=46)

    # ------------------------------------------------------------------
    # 5. Customer_Analysis (Segments + RFM Segments + Discount Bands)
    # ------------------------------------------------------------------
    seg_agg = (
        valid.groupby("customer_segment", as_index=False)
        .agg(
            customers=("customer_id", "nunique"),
            orders=("order_id", "nunique"),
            net_sales=("net_sales", "sum"),
            profit=("profit", "sum"),
        )
        .sort_values("net_sales", ascending=False)
        .reset_index(drop=True)
    )
    rfm = _compute_rfm(valid)
    rfm_agg = (
        rfm.groupby("rfm_segment", as_index=False)
        .agg(
            customers=("customer_id", "count"),
            avg_recency=("recency_days", "mean"),
            avg_freq=("frequency", "mean"),
            revenue=("monetary", "sum"),
        )
        .sort_values("revenue", ascending=False)
        .reset_index(drop=True)
    )
    band_order = ["0% (No Discount)", "0.01–5%", "5.01–10%", "10.01–15%", "15.01–20%", "20.01%+"]
    disc_agg = (
        valid.groupby("discount_band", as_index=False)
        .agg(
            line_items=("order_item_id", "count"),
            gross_sales=("gross_sales", "sum"),
            net_sales=("net_sales", "sum"),
            profit=("profit", "sum"),
            loss_items=("is_loss_making", "sum"),
        )
    )
    disc_agg["ord"] = disc_agg["discount_band"].map({b: i for i, b in enumerate(band_order)})
    disc_agg = disc_agg.dropna(subset=["ord"]).sort_values("ord").reset_index(drop=True)

    _style_banner(
        ws_cust, 8,
        "Customer Segments, RFM Analysis & Discount Band Profitability",
        "RFM snapshot date = max valid order_date + 1 day (2018-02-01). Valid orders only.",
    )
    ws_cust.cell(4, 1, "1. Customer Segment Summary").font = SECTION_FONT
    _style_header_row(ws_cust, 5, ["Segment", "Customers", "Valid Orders", "Net Sales", "Profit", "Margin %", "True AOV", "Sales Share %"])
    for i, r in seg_agg.iterrows():
        rr = 6 + i
        ws_cust.cell(rr, 1, str(r["customer_segment"]))
        ws_cust.cell(rr, 2, int(r["customers"]))
        ws_cust.cell(rr, 3, int(r["orders"]))
        ws_cust.cell(rr, 4, round(float(r["net_sales"]), 2))
        ws_cust.cell(rr, 5, round(float(r["profit"]), 2))
        ws_cust.cell(rr, 6, f"=IF(D{rr}=0,0,E{rr}/D{rr})")
        ws_cust.cell(rr, 7, f"=IF(C{rr}=0,0,D{rr}/C{rr})")
        ws_cust.cell(rr, 8, f"=IF(SUM($D$6:$D$8)=0,0,D{rr}/SUM($D$6:$D$8))")
        _style_data_row(ws_cust, rr, 1, 8, i % 2 == 1)
        for c in (2, 3):
            ws_cust.cell(rr, c).number_format = "#,##0"
        for c in (4, 5, 7):
            ws_cust.cell(rr, c).number_format = "$#,##0.00"
        for c in (6, 8):
            ws_cust.cell(rr, c).number_format = "0.0%"

    ws_cust.cell(10, 1, "2. RFM Behavioral Segmentation").font = SECTION_FONT
    _style_header_row(ws_cust, 11, ["RFM Segment", "Customers", "Customer Share %", "Avg Recency (d)", "Avg Frequency", "Total Revenue", "Revenue Share %", "Avg LTV"])
    r_s, r_e = 12, 11 + len(rfm_agg)
    for i, r in rfm_agg.iterrows():
        rr = r_s + i
        ws_cust.cell(rr, 1, str(r["rfm_segment"]))
        ws_cust.cell(rr, 2, int(r["customers"]))
        ws_cust.cell(rr, 3, f"=IF(SUM($B${r_s}:$B${r_e})=0,0,B{rr}/SUM($B${r_s}:$B${r_e}))")
        ws_cust.cell(rr, 4, round(float(r["avg_recency"]), 1))
        ws_cust.cell(rr, 5, round(float(r["avg_freq"]), 2))
        ws_cust.cell(rr, 6, round(float(r["revenue"]), 2))
        ws_cust.cell(rr, 7, f"=IF(SUM($F${r_s}:$F${r_e})=0,0,F{rr}/SUM($F${r_s}:$F${r_e}))")
        ws_cust.cell(rr, 8, f"=IF(B{rr}=0,0,F{rr}/B{rr})")
        _style_data_row(ws_cust, rr, 1, 8, i % 2 == 1)
        ws_cust.cell(rr, 2).number_format = "#,##0"
        ws_cust.cell(rr, 3).number_format = "0.0%"
        ws_cust.cell(rr, 4).number_format = "0.0"
        ws_cust.cell(rr, 5).number_format = "0.00"
        ws_cust.cell(rr, 6).number_format = "$#,##0.00"
        ws_cust.cell(rr, 7).number_format = "0.0%"
        ws_cust.cell(rr, 8).number_format = "$#,##0.00"

    db_title = r_e + 2
    ws_cust.cell(db_title, 1, "3. Discount Band Profitability Impact").font = SECTION_FONT
    _style_header_row(ws_cust, db_title + 1, ["Discount Band", "Line Items", "Gross Sales", "Net Sales", "Profit", "Margin %", "Loss Items", "Loss Rate %"])
    for i, r in disc_agg.iterrows():
        rr = db_title + 2 + i
        ws_cust.cell(rr, 1, str(r["discount_band"]))
        ws_cust.cell(rr, 2, int(r["line_items"]))
        ws_cust.cell(rr, 3, round(float(r["gross_sales"]), 2))
        ws_cust.cell(rr, 4, round(float(r["net_sales"]), 2))
        ws_cust.cell(rr, 5, round(float(r["profit"]), 2))
        ws_cust.cell(rr, 6, f"=IF(D{rr}=0,0,E{rr}/D{rr})")
        ws_cust.cell(rr, 7, int(r["loss_items"]))
        ws_cust.cell(rr, 8, f"=IF(B{rr}=0,0,G{rr}/B{rr})")
        _style_data_row(ws_cust, rr, 1, 8, i % 2 == 1)
        for c in (2, 7):
            ws_cust.cell(rr, c).number_format = "#,##0"
        for c in (3, 4, 5):
            ws_cust.cell(rr, c).number_format = "$#,##0.00"
        for c in (6, 8):
            ws_cust.cell(rr, c).number_format = "0.0%"
    _autofit(ws_cust)

    # ------------------------------------------------------------------
    # 6. Regional_Analysis (Markets + 23 Regions + Shipping SLA)
    # ------------------------------------------------------------------
    mkt_agg = (
        valid.groupby("market", as_index=False)
        .agg(orders=("order_id", "nunique"), net_sales=("net_sales", "sum"), profit=("profit", "sum"), late_rate=("late_delivery_risk", "mean"))
        .sort_values("net_sales", ascending=False)
        .reset_index(drop=True)
    )
    reg_agg = (
        valid.groupby(["market", "order_region"], as_index=False)
        .agg(orders=("order_id", "nunique"), customers=("customer_id", "nunique"), net_sales=("net_sales", "sum"), profit=("profit", "sum"), late_rate=("late_delivery_risk", "mean"))
        .sort_values("net_sales", ascending=False)
        .reset_index(drop=True)
    )
    ship_agg = (
        valid.groupby("ship_mode", as_index=False)
        .agg(
            orders=("order_id", "nunique"),
            sched=("shipping_days_scheduled", "mean"),
            actual=("shipping_days_actual", "mean"),
            late_rate=("late_delivery_risk", "mean"),
        )
        .sort_values("sched")
        .reset_index(drop=True)
    )
    _style_banner(
        ws_reg, 9,
        "Global Market, Regional & Shipping SLA Performance",
        "All 5 global markets, 23 regions, and 4 shipping modes — valid orders reconciled to full dataset.",
    )
    ws_reg.cell(4, 1, "1. Global Market Summary").font = SECTION_FONT
    _style_header_row(ws_reg, 5, ["Market", "Valid Orders", "Net Sales", "Profit", "Margin %", "True AOV", "Sales Share %", "Late Risk %"])
    mk_s, mk_e = 6, 5 + len(mkt_agg)
    for i, r in mkt_agg.iterrows():
        rr = mk_s + i
        ws_reg.cell(rr, 1, str(r["market"]))
        ws_reg.cell(rr, 2, int(r["orders"]))
        ws_reg.cell(rr, 3, round(float(r["net_sales"]), 2))
        ws_reg.cell(rr, 4, round(float(r["profit"]), 2))
        ws_reg.cell(rr, 5, f"=IF(C{rr}=0,0,D{rr}/C{rr})")
        ws_reg.cell(rr, 6, f"=IF(B{rr}=0,0,C{rr}/B{rr})")
        ws_reg.cell(rr, 7, f"=IF(SUM($C${mk_s}:$C${mk_e})=0,0,C{rr}/SUM($C${mk_s}:$C${mk_e}))")
        ws_reg.cell(rr, 8, round(float(r["late_rate"]), 6))
        _style_data_row(ws_reg, rr, 1, 8, i % 2 == 1)
        ws_reg.cell(rr, 2).number_format = "#,##0"
        for c in (3, 4, 6):
            ws_reg.cell(rr, c).number_format = "$#,##0.00"
        for c in (5, 7, 8):
            ws_reg.cell(rr, c).number_format = "0.0%"

    sh_title = mk_e + 2
    ws_reg.cell(sh_title, 1, "2. Shipping Mode SLA Performance").font = SECTION_FONT
    _style_header_row(ws_reg, sh_title + 1, ["Shipping Mode", "Valid Orders", "Avg Scheduled (d)", "Avg Actual (d)", "Avg Delay (d)", "Late Risk %"])
    sh_s, sh_e = sh_title + 2, sh_title + 1 + len(ship_agg)
    for i, r in ship_agg.iterrows():
        rr = sh_s + i
        ws_reg.cell(rr, 1, str(r["ship_mode"]))
        ws_reg.cell(rr, 2, int(r["orders"]))
        ws_reg.cell(rr, 3, round(float(r["sched"]), 2))
        ws_reg.cell(rr, 4, round(float(r["actual"]), 2))
        ws_reg.cell(rr, 5, f"=D{rr}-C{rr}")
        ws_reg.cell(rr, 6, round(float(r["late_rate"]), 6))
        _style_data_row(ws_reg, rr, 1, 6, i % 2 == 1)
        ws_reg.cell(rr, 2).number_format = "#,##0"
        for c in (3, 4, 5):
            ws_reg.cell(rr, c).number_format = "0.00"
        ws_reg.cell(rr, 6).number_format = "0.0%"

    rg_title = sh_e + 2
    ws_reg.cell(rg_title, 1, "3. Regional Breakdown (23 Regions)").font = SECTION_FONT
    _style_header_row(ws_reg, rg_title + 1, ["Market", "Region", "Orders", "Customers", "Net Sales", "Profit", "Margin %", "True AOV", "Late Risk %"])
    rg_s = rg_title + 2
    for i, r in reg_agg.iterrows():
        rr = rg_s + i
        ws_reg.cell(rr, 1, str(r["market"]))
        ws_reg.cell(rr, 2, str(r["order_region"]))
        ws_reg.cell(rr, 3, int(r["orders"]))
        ws_reg.cell(rr, 4, int(r["customers"]))
        ws_reg.cell(rr, 5, round(float(r["net_sales"]), 2))
        ws_reg.cell(rr, 6, round(float(r["profit"]), 2))
        ws_reg.cell(rr, 7, f"=IF(E{rr}=0,0,F{rr}/E{rr})")
        ws_reg.cell(rr, 8, f"=IF(C{rr}=0,0,E{rr}/C{rr})")
        ws_reg.cell(rr, 9, round(float(r["late_rate"]), 6))
        _style_data_row(ws_reg, rr, 1, 9, i % 2 == 1)
        for c in (3, 4):
            ws_reg.cell(rr, c).number_format = "#,##0"
        for c in (5, 6, 8):
            ws_reg.cell(rr, c).number_format = "$#,##0.00"
        for c in (7, 9):
            ws_reg.cell(rr, c).number_format = "0.0%"
    _autofit(ws_reg)

    # ------------------------------------------------------------------
    # 7. Data_Dictionary
    # ------------------------------------------------------------------
    _style_banner(ws_dict, 4, "Analytical Data Dictionary (Core Cleaned & Engineered Fields)", "Source: DataCo Smart Supply Chain Dataset (DOI: 10.17632/8gx2fvg2k6.5, CC BY 4.0).")
    _style_header_row(ws_dict, 4, ["Column Name", "Data Type", "Role / Grain", "Definition & Business Rules"])
    dict_entries = [
        ("order_item_id", "Integer (PK)", "Line-item key", "Unique identifier for each order line item (180,519 unique values)."),
        ("order_id", "Integer", "Order key", "Identifies a customer order (65,752 unique; 1–5 items/order pre-Oct 2017, 1 item post-Oct 2017)."),
        ("order_date", "Datetime", "Temporal", "Timestamp when order was placed (2015-01-01 to 2018-01-31)."),
        ("ship_date", "Datetime", "Temporal", "Actual shipment timestamp (always >= order_date)."),
        ("shipping_days_actual", "Integer", "Metric", "Actual days from order placement to shipment."),
        ("shipping_days_scheduled", "Integer", "Metric", "Promised SLA shipping days based on ship_mode."),
        ("shipping_delay_days", "Integer", "Derived", "shipping_days_actual - shipping_days_scheduled (>0 indicates late delivery)."),
        ("ship_mode", "Text", "Dimension", "Standard Class, Second Class, First Class, or Same Day."),
        ("delivery_status", "Text", "Dimension", "Advance shipping, Shipping on time, Late delivery, or Shipping canceled."),
        ("late_delivery_risk", "Binary (0/1)", "Flag", "1 if shipment carries late-delivery risk per source system."),
        ("order_status", "Text", "Dimension", "9 order lifecycle statuses; CANCELED & SUSPECTED_FRAUD excluded from valid revenue."),
        ("is_valid_order", "Boolean", "Flag", "True unless order_status in {CANCELED, SUSPECTED_FRAUD}."),
        ("payment_type", "Text", "Dimension", "DEBIT, TRANSFER, PAYMENT, or CASH."),
        ("customer_id", "Integer", "FK", "Unique customer identifier (20,652 customers)."),
        ("customer_segment", "Text", "Dimension", "Consumer, Corporate, or Home Office."),
        ("market / order_region", "Text", "Geography", "5 global markets and 23 order destination regions."),
        ("order_country / state / city", "Text", "Geography", "Destination address (UTF-8 decoded from latin-1)."),
        ("order_zipcode", "Text (nullable)", "Geography", "5-digit zero-padded postal code; 86.2% missing (mostly non-US orders)."),
        ("department_id / name", "Int / Text", "Hierarchy L1", "11 top-level retail departments."),
        ("category_id / name", "Int / Text", "Hierarchy L2", "51 unique IDs / 50 unique names (ID 13 & 37 are both 'Electronics')."),
        ("category_full_label", "Text", "Derived", "department_name / category_name — disambiguates Electronics."),
        ("product_id / product_name", "Int / Text", "Product", "118 unique retail SKUs."),
        ("quantity", "Integer", "Measure", "Units sold on the line item (all > 0)."),
        ("gross_sales", "Decimal", "Measure", "Pre-discount sales amount (price * quantity)."),
        ("discount_amount", "Decimal", "Measure", "Dollar discount applied to the line item."),
        ("discount_pct", "Decimal", "Derived", "discount_amount / gross_sales * 100 (safe zero-denominator)."),
        ("net_sales", "Decimal", "Measure", "Post-discount line revenue (gross_sales - discount_amount)."),
        ("profit", "Decimal", "Measure", "Line-item profit/loss in USD (33,784 loss-making rows retained)."),
        ("profit_margin_pct", "Decimal", "Derived", "profit / net_sales * 100 (safe zero-denominator)."),
        ("is_any_iqr_outlier", "Boolean", "Quality Flag", "True if flagged outside 1.5*IQR fences; outliers retained for traceability."),
    ]
    for i, entry in enumerate(dict_entries):
        rr = 5 + i
        for c_idx, val in enumerate(entry, start=1):
            ws_dict.cell(rr, c_idx, val)
        _style_data_row(ws_dict, rr, 1, 4, i % 2 == 1)
    ws_dict.column_dimensions["A"].width = 28
    ws_dict.column_dimensions["B"].width = 16
    ws_dict.column_dimensions["C"].width = 16
    ws_dict.column_dimensions["D"].width = 78

    # ------------------------------------------------------------------
    # 8. Data_Sample (Documented 2,500-row stratified Excel Table)
    # ------------------------------------------------------------------
    sample_cols = [
        "order_item_id", "order_id", "order_date", "order_year", "ship_mode",
        "order_status", "is_valid_order", "payment_type", "customer_id",
        "customer_segment", "market", "order_region", "order_country",
        "department_name", "category_full_label", "product_name", "quantity",
        "gross_sales", "discount_amount", "net_sales", "profit",
        "shipping_days_actual", "shipping_days_scheduled", "late_delivery_risk",
    ]
    # Stratified sample across (order_year, is_valid_order) keeping exact seed=42
    n_target = 2500
    parts = []
    for _, grp in df.groupby(["order_year", "is_valid_order"]):
        take = max(1, round(n_target * len(grp) / len(df)))
        parts.append(grp.sample(n=min(take, len(grp)), random_state=42))
    sample_df = pd.concat(parts, ignore_index=True).sort_values("order_item_id").head(n_target)[sample_cols]

    _style_banner(
        ws_sample, len(sample_cols),
        "Representative Stratified Transaction Sample (2,500 of 180,519 Rows)",
        "Stratified by order_year & is_valid_order (seed=42). Kept compact for workbook performance; Dashboard/KPI sheets reconcile 100% of 180,519 rows.",
    )
    for c_idx, col_name in enumerate(sample_cols, start=1):
        ws_sample.cell(4, c_idx, col_name)
    for r_idx, row_vals in enumerate(sample_df.itertuples(index=False, name=None), start=5):
        for c_idx, val in enumerate(row_vals, start=1):
            if pd.isna(val):
                ws_sample.cell(r_idx, c_idx, "")
            elif c_idx == 3:
                ws_sample.cell(r_idx, c_idx, pd.Timestamp(val).to_pydatetime())
                ws_sample.cell(r_idx, c_idx).number_format = "yyyy-mm-dd"
            elif c_idx in (18, 19, 20, 21):
                ws_sample.cell(r_idx, c_idx, round(float(val), 2))
                ws_sample.cell(r_idx, c_idx).number_format = "$#,##0.00"
            elif c_idx == 7:
                ws_sample.cell(r_idx, c_idx, bool(val))
            else:
                ws_sample.cell(r_idx, c_idx, val)
    tbl_ref = f"A4:{get_column_letter(len(sample_cols))}{4 + len(sample_df)}"
    tbl = Table(displayName="tbl_retail_sample", ref=tbl_ref)
    tbl.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showFirstColumn=False, showLastColumn=False, showRowStripes=True, showColumnStripes=False)
    ws_sample.add_table(tbl)
    ws_sample.freeze_panes = "C5"
    for c_idx in range(1, len(sample_cols) + 1):
        ws_sample.column_dimensions[get_column_letter(c_idx)].width = 18

    # ------------------------------------------------------------------
    # 9. Dashboard (Executive Formula-Driven + Year Filter Dropdown + Charts)
    # ------------------------------------------------------------------
    _style_banner(
        ws_dash, 12,
        "Retail Sales — Advanced Data Analysis | Executive Dashboard",
        "Interactive formula-driven view reconciled to all 180,519 line items (valid orders only). Select Year filter in cell C4 to dynamically slice KPIs.",
    )
    ws_dash.cell(4, 1, "Filter — Order Year:").font = SECTION_FONT
    ws_dash.merge_cells("A4:B4")
    sel_cell = ws_dash.cell(4, 3, "ALL")
    sel_cell.font = Font(name="Calibri", size=11, bold=True, color=NAVY)
    sel_cell.fill = ACCENT_FILL
    sel_cell.alignment = Alignment(horizontal="center", vertical="center")
    sel_cell.border = THIN_BORDER
    dv = DataValidation(type="list", formula1='"ALL,2015,2016,2017,2018"', allow_blank=False)
    ws_dash.add_data_validation(dv)
    dv.add(sel_cell)

    ws_dash.merge_cells("E4:L4")
    ws_dash.cell(4, 5, "Tip: Change C4 between ALL, 2015, 2016, 2017, or 2018 (partial: Jan only) to update all KPI cards dynamically.").font = Font(name="Calibri", size=9.5, italic=True, color=MUTED)
    ws_dash.row_dimensions[4].height = 24

    # 6 KPI Cards across row 6-7
    kpi_defs = [
        (1, 2, "VALID NET SALES",
         f'=IF($C$4="ALL",SUM(Monthly_Performance!H{start_m}:H{end_m}),SUMIFS(Monthly_Performance!H{start_m}:H{end_m},Monthly_Performance!A{start_m}:A{end_m},VALUE($C$4)))',
         "$#,##0"),
        (3, 4, "VALID PROFIT",
         f'=IF($C$4="ALL",SUM(Monthly_Performance!I{start_m}:I{end_m}),SUMIFS(Monthly_Performance!I{start_m}:I{end_m},Monthly_Performance!A{start_m}:A{end_m},VALUE($C$4)))',
         "$#,##0"),
        (5, 6, "PROFIT MARGIN %",
         '=IF(A7=0,0,C7/A7)',
         "0.00%"),
        (7, 8, "VALID ORDERS",
         f'=IF($C$4="ALL",SUM(Monthly_Performance!D{start_m}:D{end_m}),SUMIFS(Monthly_Performance!D{start_m}:D{end_m},Monthly_Performance!A{start_m}:A{end_m},VALUE($C$4)))',
         "#,##0"),
        (9, 10, "TRUE ORDER AOV",
         '=IF(G7=0,0,A7/G7)',
         "$#,##0.00"),
        (11, 12, "LATE DELIVERY RISK %",
         f'=IF($C$4="ALL",AVERAGE(Monthly_Performance!O{start_m}:O{end_m}),AVERAGEIFS(Monthly_Performance!O{start_m}:O{end_m},Monthly_Performance!A{start_m}:A{end_m},VALUE($C$4)))',
         "0.0%"),
    ]
    ws_dash.row_dimensions[6].height = 18
    ws_dash.row_dimensions[7].height = 30
    for c_start_k, c_end_k, label, formula, num_fmt in kpi_defs:
        ws_dash.merge_cells(start_row=6, start_column=c_start_k, end_row=6, end_column=c_end_k)
        ws_dash.merge_cells(start_row=7, start_column=c_start_k, end_row=7, end_column=c_end_k)
        lbl_c = ws_dash.cell(6, c_start_k, label)
        lbl_c.font = KPI_LABEL_FONT
        lbl_c.alignment = Alignment(horizontal="center", vertical="center")
        val_c = ws_dash.cell(7, c_start_k, formula)
        val_c.font = KPI_VAL_FONT
        val_c.number_format = num_fmt
        val_c.alignment = Alignment(horizontal="center", vertical="center")
        for r in (6, 7):
            for c in range(c_start_k, c_end_k + 1):
                ws_dash.cell(r, c).fill = CARD_FILL
                ws_dash.cell(r, c).border = Border(
                    left=Side(style="medium" if c == c_start_k else None, color=NAVY),
                    right=Side(style="thin" if c == c_end_k else None, color=BORDER_COLOR),
                    top=Side(style="thin" if r == 6 else None, color=BORDER_COLOR),
                    bottom=Side(style="thin" if r == 7 else None, color=BORDER_COLOR),
                )

    # Compact summary tables for charts (rows 26-38) placed cleanly below charts
    # Chart 1: Monthly Net Sales Line Chart
    ch_line = LineChart()
    ch_line.title = "Monthly Valid Net Sales Trend (Jan 2015 – Jan 2018)"
    ch_line.y_axis.title = "Net Sales (USD)"
    ch_line.y_axis.numFmt = "$#,##0"
    ch_line.style = 2
    data_ref = Reference(ws_monthly, min_col=8, min_row=4, max_row=end_m)
    cats_ref = Reference(ws_monthly, min_col=2, min_row=5, max_row=end_m)
    ch_line.add_data(data_ref, titles_from_data=True)
    ch_line.set_categories(cats_ref)
    ch_line.series[0].graphicalProperties.line.solidFill = NAVY
    ch_line.series[0].graphicalProperties.line.width = 26000
    ch_line.legend = None
    ch_line.width = 20.5
    ch_line.height = 8.2
    ws_dash.add_chart(ch_line, "A9")

    # Chart 2: Department Net Sales Bar Chart
    ch_dept = BarChart()
    ch_dept.type = "bar"
    ch_dept.title = "Net Sales by Department (All Years)"
    ch_dept.style = 2
    d_data = Reference(ws_cat, min_col=5, min_row=5, max_row=d_end)
    d_cats = Reference(ws_cat, min_col=1, min_row=6, max_row=d_end)
    ch_dept.add_data(d_data, titles_from_data=True)
    ch_dept.set_categories(d_cats)
    ch_dept.series[0].graphicalProperties.solidFill = TEAL
    ch_dept.legend = None
    ch_dept.width = 16.5
    ch_dept.height = 8.2
    ws_dash.add_chart(ch_dept, "H9")

    # Chart 3: Global Market Net Sales & Profit
    ch_mkt = BarChart()
    ch_mkt.title = "Global Market Net Sales vs. Profit"
    ch_mkt.style = 2
    m_data = Reference(ws_reg, min_col=3, max_col=4, min_row=5, max_row=mk_e)
    m_cats = Reference(ws_reg, min_col=1, min_row=6, max_row=mk_e)
    ch_mkt.add_data(m_data, titles_from_data=True)
    ch_mkt.set_categories(m_cats)
    ch_mkt.series[0].graphicalProperties.solidFill = NAVY
    ch_mkt.series[1].graphicalProperties.solidFill = TEAL
    ch_mkt.width = 20.5
    ch_mkt.height = 7.8
    ws_dash.add_chart(ch_mkt, "A25")

    # Chart 4: Late Delivery Risk % by Shipping Mode
    ch_ship = BarChart()
    ch_ship.title = "Late Delivery Risk % by Shipping Mode"
    ch_ship.style = 2
    s_data = Reference(ws_reg, min_col=6, min_row=sh_title + 1, max_row=sh_e)
    s_cats = Reference(ws_reg, min_col=1, min_row=sh_s, max_row=sh_e)
    ch_ship.add_data(s_data, titles_from_data=True)
    ch_ship.set_categories(s_cats)
    ch_ship.series[0].graphicalProperties.solidFill = CORAL
    ch_ship.y_axis.numFmt = "0%"
    ch_ship.legend = None
    ch_ship.width = 16.5
    ch_ship.height = 7.8
    ws_dash.add_chart(ch_ship, "H25")

    # Bottom Executive Notes Panel (row 41+)
    ws_dash.merge_cells("A41:L41")
    ws_dash.cell(41, 1, "Key Methodology & Dashboard Notes").font = SECTION_FONT
    notes = [
        "1. Scope: All KPIs exclude CANCELED (3,692 line items) and SUSPECTED_FRAUD (4,062 line items) for accurate realized-revenue reporting.",
        "2. Grain: Source fact grain is 1 row per order_item_id (180,519 rows / 65,752 orders). True AOV uses order-level revenue / distinct valid orders.",
        "3. Time Regime: 2015–2017 are complete 12-month calendar years; 2018 contains January only. Oct 2017 shifted orders from ~3 items/order to 1 item/order.",
        "4. Subset Transparency: Data_Sample holds a reproducible 2,500-row stratified sample; Dashboard & analytical sheets reflect 100% of all 180,519 records.",
    ]
    for i, text in enumerate(notes):
        rr = 42 + i
        ws_dash.merge_cells(start_row=rr, start_column=1, end_row=rr, end_column=12)
        c = ws_dash.cell(rr, 1, text)
        c.font = Font(name="Calibri", size=9.5, color=MUTED)
        c.alignment = Alignment(horizontal="left", vertical="center")

    for col in range(1, 13):
        ws_dash.column_dimensions[get_column_letter(col)].width = 14.5

    # Tab colors
    ws_dash.sheet_properties.tabColor = NAVY
    ws_kpi.sheet_properties.tabColor = TEAL
    ws_monthly.sheet_properties.tabColor = "5FA8D3"
    ws_cat.sheet_properties.tabColor = "5FA8D3"
    ws_prod.sheet_properties.tabColor = "5FA8D3"
    ws_cust.sheet_properties.tabColor = "5FA8D3"
    ws_reg.sheet_properties.tabColor = "5FA8D3"
    ws_dict.sheet_properties.tabColor = "64748B"
    ws_sample.sheet_properties.tabColor = "64748B"

    wb.save(output_path)
    print(f"Saved Excel workbook to {output_path} ({output_path.stat().st_size:,} bytes)")
    return output_path


if __name__ == "__main__":
    build_workbook()
