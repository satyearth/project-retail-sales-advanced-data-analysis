# Retail Sales — Advanced Data Analysis

End-to-end retail sales data analysis using Python, MySQL, SQL, Excel, statistics, and advanced business analytics, with reusable DAX documentation.

![Monthly Net Sales and Profit Trend](visuals/01_monthly_sales_profit_trend.png)

## Project Overview

A portfolio-grade, reproducible **data analytics** project transforming 180,519 raw retail/supply-chain transaction line items into a validated 3NF operational database, analytical star schema, 72 MySQL analytics queries, 7 executed Jupyter notebooks, 19 visualizations, a formula-driven Excel executive dashboard, 52 reference DAX measures, and an automated `pytest` + GitHub Actions CI suite.

> **Scope discipline:** Pure analytics deliverables — no web apps, Streamlit dashboards, APIs, ML platforms, or `.pbix`/`.pbip` files.

## Business Problem

Global retail operators face four intertwined decisions:
1. Where is revenue growing versus shrinking across departments, products, regions, and customer segments?
2. Why are nearly **1 in 5 line items** losing money, and how much does discounting actually drive profit erosion?
3. What causes persistent late deliveries and **$1.41M** in canceled/suspected-fraud revenue leakage?
4. Which customers deserve retention investment, and can historical sales reliably forecast next year?

## Dataset Information & Attribution

- **Dataset:** DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS (Version 5)
- **Authors:** Fabián Constante, Fernando Silva, António Pereira
- **Source / DOI:** [Mendeley Data — 10.17632/8gx2fvg2k6.5](https://data.mendeley.com/datasets/8gx2fvg2k6/5)
- **License:** [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/)
- **Scale:** **180,519** line items · **65,752** distinct orders · **20,652** customers · **118** products · **51** category IDs (**11** departments) · **5** global markets (`2015-01-01` – `2018-01-31`)
- **Why not Sample - Superstore?** The concept reference repository (`dndn15/MySQL-Python-Data-Analytics-Mini-Project`) uses a 9,994-row CSV matching Tableau's proprietary *Sample - Superstore*, whose standalone redistribution license is unclear. DataCo provides all preferred transactional fields **plus** real-world shipping SLA, order status, and payment fields under an explicit **CC BY 4.0** open license. Full provenance and SHA-256 verification live in [`data/README.md`](data/README.md).

## Technology Stack

| Layer | Tools |
| --- | --- |
| Python Data & Stats | Python 3.12, pandas, NumPy, SciPy, statsmodels |
| Visualization | Matplotlib, Seaborn, Plotly (interactive HTML) |
| Database & ETL | MySQL 8.0+ DDL/SQL, SQLAlchemy, PyMySQL, SQLite verification mirror |
| Reporting & BI Docs | Excel (`openpyxl`, verified via Microsoft Excel COM), DAX reference docs |
| Quality & CI | pytest, nbformat/nbconvert, GitHub Actions |

## Key Findings (Valid Orders — Excl. Canceled & Suspected Fraud)

| KPI | Verified Value |
| --- | ---: |
| Valid Net Sales | **$31,644,665.09** |
| Valid Profit (Margin) | **$3,806,420.63** (`12.03%`) |
| Valid Distinct Orders | **62,897** (`172,765` line items) |
| True Order-Level AOV | **$503.12** *(vs. `$183.17` line-item average)* |
| Excluded Revenue (Canceled + Fraud) | **$1,409,737.30** (`$668.2K` canceled, `$741.5K` suspected fraud) |
| Late Delivery Risk Rate | **57.29%** |

- **Expedited SLA Failure:** `First Class` is **100.0% late** (1-day promise vs. 2.00 actual days); `Second Class` is **79.8% late** (2-day vs. 3.99 days) — `χ² = 40,058.7, Cramér's V = 0.4815`.
- **Fraud Concentrated in One Payment Rail:** **8.23%** of `TRANSFER` orders are suspected fraud vs. **0.00%** on `CASH`, `DEBIT`, and `PAYMENT`.
- **Oct 2017 Regime Shift:** Orders shifted from **3.00 items/order (`$537.13` AOV)** pre-Oct 2017 to **1.02 items/order (`$271.16` AOV; `$139.75` in Jan 2018)** afterward. Simple Naive forecasting drops from **3.67% MAPE** (pre-shift holdout) to **32.62% MAPE** across the break.
- **Extreme SKU Concentration & Unexplained Profit Variance:** **8 of 118 products (6.8%)** drive **80%** of revenue. Loss-making line items stay flat at **18.3%–19.0%** across all discount bands, and `net_sales` explains just **1.83%** of profit variance (`r = 0.1353`, HC3 OLS `R² = 0.0183`) — highlighting missing COGS data.
- **Customer Insights:** Segment AOV does not differ significantly (`p = 0.092`), `At Risk` customers (`37.1%`) represent **$17.37M (54.9%)** of historical revenue, and top pre-Oct 2017 basket pairs show **Lift = 0.93–0.94** (popularity-driven, not true cross-sell affinity).

Read the full executive brief in [`reports/EXECUTIVE_SUMMARY.md`](reports/EXECUTIVE_SUMMARY.md) and deep-dive evidence log in [`docs/BUSINESS_INSIGHTS.md`](docs/BUSINESS_INSIGHTS.md).

## Selected Visualizations

| Discount Band vs. Margin & Loss Rate | Shipping Mode SLA & Late Risk |
| :---: | :---: |
| ![Discount Margin Erosion](visuals/06_discount_margin_erosion.png) | ![Shipping SLA Gap](visuals/07_shipping_sla_late_delivery.png) |

| Basket Regime Shift (Oct 2017) | Cohort Retention Heatmap |
| :---: | :---: |
| ![Basket Regime Shift](visuals/16_basket_regime_shift.png) | ![Cohort Retention](visuals/10_cohort_retention_heatmap.png) |

Interactive Plotly HTML charts are saved under [`visuals/`](visuals/) (`interactive_monthly_trends.html`, `interactive_regional_matrix.html`, `interactive_discount_profit_scatter.html`).

## Database Architecture

Three reconciled layers documented in [`docs/DATA_MODEL.md`](docs/DATA_MODEL.md):
- **Staging:** `stg_retail_sales` (`180,519` rows)
- **3NF Operational:** `departments` (11), `categories` (51 — preserving both `Electronics` IDs 13 & 37), `products` (118), `customers` (20,652 — pseudonymized via `customer_code`), `locations` (3,800), `orders` (65,752), `order_items` (180,519)
- **Analytical Star Schema:** `dim_date` (1,133; uses `year_month_label` to avoid MySQL 8.0 reserved word `YEAR_MONTH`), `dim_customer` (20,652), `dim_product` (118), `dim_location` (3,800), `dim_shipping` (64), `fact_sales` (180,519; grain = 1 row per `order_item_id`), plus `vw_valid_sales` and `vw_order_summary`.

All **72 MySQL 8.0+ analytical queries** (`Q01`–`Q72`) are cataloged in [`sql/analytics.sql`](sql/analytics.sql) and [`docs/SQL_GUIDE.md`](docs/SQL_GUIDE.md) — **72/72 executed and passed on real MySQL 8.0.44 (`ONLY_FULL_GROUP_BY`, `STRICT_TRANS_TABLES`) in 35.81s**.

## Excel Dashboard & DAX Documentation

- **Workbook:** [`excel/Retail_Sales_Analytics.xlsx`](excel/Retail_Sales_Analytics.xlsx) — 9 sheets, **833 live Excel formulas**, **0 errors** (recalculated & verified via Microsoft Excel 16.0 COM), dynamic **Order Year dropdown** (`Dashboard!C4`), 4 native charts, conditional formatting, and a 2,500-row stratified Excel Table (`Data_Sample`) paired with 100%-reconciled dataset aggregates.
- **DAX Reference:** [`docs/DAX_MEASURES.md`](docs/DAX_MEASURES.md) (52 unexecuted reference measures with filter-context and edge-case notes) + [`docs/POWER_BI_GUIDE.md`](docs/POWER_BI_GUIDE.md).

## Reproduction Instructions

```bash
git clone https://github.com/satyearth/project-retail-sales-advanced-data-analysis.git
cd project-retail-sales-advanced-data-analysis

python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# 1. Provision raw CC BY 4.0 CSV & verify SHA-256
python -m scripts.download_data --ensure-raw

# 2. Clean & engineer features
python -m scripts.cleaning
python -m scripts.transformation

# 3. Validate SQL & run ETL (use --target mysql after configuring .env from .env.example)
python -m scripts.etl --target sqlite --validate-sql

# 4. Generate visualizations & Excel workbook
python -m scripts.generate_visuals
python -m scripts.build_excel

# 5. Execute all automated tests
pytest tests/ -v
```

## Project Structure

```text
project-retail-sales-advanced-data-analysis/
├── data/
│   ├── raw/                        # Compressed CC BY 4.0 raw CSV + data dictionary
│   ├── processed/                  # Cleaned/transformed outputs (gitignored; regenerable)
│   └── README.md                   # Licensing, provenance & SHA-256
├── notebooks/                      # 7 executed Jupyter notebooks (01–07)
├── sql/                            # schema, normalization, star_schema, analytics (72), validation
├── scripts/                        # Modular Python pipeline (download, clean, transform, ETL, Excel, viz)
├── excel/                          # Retail_Sales_Analytics.xlsx (833 verified formulas)
├── visuals/                        # 16 PNG charts + 3 interactive Plotly HTMLs
├── reports/EXECUTIVE_SUMMARY.md
├── docs/                           # Data Dictionary, Model, Insights, DAX (52), Power BI, SQL, Learning, Verification
├── tests/                          # Unit/boundary + integration pytest suite
└── .github/workflows/ci.yml        # Automated CI pipeline
```

## Verification Status & Limitations

- **Verified:** Dataset integrity (SHA-256), cleaning/transformation (180,519 rows retained, 0 names/streets retained in processed/SQL layers), 7/7 executed notebooks (`49/49` code cells, 0 errors), **MySQL 8.0.44 live execution (ETL + `validation.sql` + reload idempotency + 72/72 queries passed in 35.81s)**, SQLite mirror (0 FK violations), 19 visually reviewed visualizations, Excel workbook (833 formulas, 0 errors via Excel 16.0 COM), 52 DAX measures (schema-verified reference definitions), Bandit security scan (0 High / 0 Medium), `pip check`, link check, and pytest unit + integration suites (`13/13` passed).
- **Analytical limitations:** Missing unit-cost (COGS) fields limit profit-driver modeling; Oct 2017 introduces a basket regime shift limiting 2018 forecasting; DAX formulas are reference definitions not executed in Power BI Desktop. See [`docs/VERIFICATION.md`](docs/VERIFICATION.md) for the complete four-engine reconciliation and privacy audit.
