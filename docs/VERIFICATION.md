# Verification & Final Audit Report

This document records exact executed checks, live **MySQL 8.0.44** verification, four-engine KPI reconciliation, data privacy audit findings, security/dependency audits, and remaining limitations for **Retail Sales — Advanced Data Analysis**.

## Environment

- **OS:** Windows (`win32`, non-admin)
- **Python Environment:** Project `.venv` — **Python 3.12.16**
- **Live MySQL Server (Isolated Audit Instance):** **MySQL Community Server 8.0.44** (`mysqld.exe Ver 8.0.44 for Win64 on x86_64`), bound strictly to `127.0.0.1:3307`, `sql_mode = ONLY_FULL_GROUP_BY,STRICT_TRANS_TABLES,NO_ZERO_IN_DATE,NO_ZERO_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION` — cleanly shut down and removed after verification.
- **Excel Verification Host:** Microsoft Excel **16.0.19127.21032** (COM automation via `win32com.client`)

## Issues Found & Fixed During Final Audit

1. **MySQL 8.0 reserved keyword bug (`year_month`):** `dim_date.year_month` crashed MySQL 8.0 with error `1064`. Renamed to `year_month_label` across `sql/star_schema.sql`, `sql/analytics.sql`, `scripts/etl.py`, `docs/DAX_MEASURES.md`, and `docs/POWER_BI_GUIDE.md`.
2. **Inline `-- ...;` comment splitting bug:** `split_sql_statements()` in `scripts/etl.py` previously skipped only full-line `--` comments, splitting at a semicolon inside an inline column comment. Updated to strip inline `--` comments safely outside single-quoted literals.
3. **Slow `Q13` query plan in MySQL 8.0:** `LEFT JOIN ... GROUP BY ... HAVING COUNT(...) = 0` stalled for >250s. Rewrote `Q13` as a `LEFT JOIN ... WHERE f.order_item_id IS NULL` anti-join — now executes in **0.281s** (returning 391 canceled/fraud-only customers, matching `20,652 - 20,261 = 391`).
4. **GitHub Actions CI `ModuleNotFoundError: No module named 'scripts'`:** CI run `#51571321363` ran bare `pytest tests/`. Added `pythonpath = .` to `pytest.ini` and switched CI to `python -m pytest`.
5. **Data minimization & local path leak:** Removed synthetic name/street columns (`Customer Fname`, `Customer Lname`, `Customer Street`) from cleaned/transformed outputs, SQL `customers`/`dim_customer`, and notebook `head(5)` display, introducing pseudonymized `customer_code` (`CUST-XXXXX`). Fixed `run_cleaning()` stdout print to output a repo-relative path (eliminating `C:\Users\Satya` from `notebooks/02_data_cleaning.ipynb`).
6. **Bandit Medium security findings (now 0 High / 0 Medium):** Added explicit `https://` scheme validation before `urllib.request.urlopen` in `scripts/download_data.py` (B310) and replaced dynamic `f"SELECT COUNT(*) FROM {t}"` with an explicit dict of literal queries in `scripts/etl.py` (B608).
7. **Visual polish:** Fixed currency tick formatting in `scripts/viz_theme.py` (preventing repeated `$1K` ticks on chart `14`), shifted chart `11` Pareto bars to 1-indexed ranks `1..30`, adjusted label spacing on chart `02`, and annotated the Oct 2017 regime-shift cause behind the Nov–Dec SD flare on chart `12`.

## Four-Engine KPI Reconciliation (Valid Orders — Excl. Canceled & Suspected Fraud)

| KPI | MySQL 8.0.44 (`DECIMAL(14,4)`) | SQLite (`REAL`) | Python (`pandas float64`) | Excel (`Dashboard`, cached via COM) | Max Diff / Explanation |
| --- | ---: | ---: | ---: | ---: | --- |
| Valid Line Items | `172,765` | `172,765` | `172,765` | `172,765` | **0** (exact) |
| Valid Orders | `62,897` | `62,897` | `62,897` | `62,897` | **0** (exact) |
| Active Customers | `20,261` | `20,261` | `20,261` | — *(segment-level only)* | **0** (exact) |
| Gross Sales (USD) | `$35,214,428.98` | `$35,214,429.67` | `$35,214,429.67` | `$35,214,429.67` | `$0.69` (`DECIMAL(14,4)` 4-dp rounding over 172,765 rows vs 6-dp float) |
| Net Sales (USD) | `$31,644,664.75` | `$31,644,665.09` | `$31,644,665.09` | `$31,644,665.08` | `$0.34` (MySQL 4-dp rounding; Excel `$0.01` across 37 rounded monthly sums) |
| Profit (USD) | `$3,806,420.63` | `$3,806,420.63` | `$3,806,420.63` | `$3,806,420.63` | **$0.00** (exact) |
| Profit Margin % | `12.03%` | `12.03%` | `12.03%` | `12.03%` | **0.00%** (exact) |
| True Order AOV | `$503.12` | `$503.12` | `$503.12` | `$503.12` | **$0.00** (exact) |
| Late Delivery Risk % | `57.29%` | `57.29%` | `57.29%` | `57.30%` *(unweighted avg of 37 months)* | `0.01 pp` (method documented) |

*Additional cross-engine note:* `Q58` (Customer Pareto) reports `8,352` customers strictly `<= 80.00%` (MySQL) vs `8,353` including the threshold-crossing customer (Python). `Q59` (RFM) matches `At Risk` identically (`7,512` customers, `$17,373,878`); minor `Loyal Customers` variance (`3,236` SQL vs `3,258` Python) comes from `NTILE(5)` tie-breaking across equal integer frequencies vs pandas `rank(method="first")`.

## Executed Verification Suite

| Check | Result |
| --- | --- |
| Live MySQL 8.0.44 ETL (`python -m scripts.etl --target mysql --validate-sql`) | PASS — `180,519` staging / `order_items` / `fact_sales`, `65,752` orders, `reconciled: True` |
| Live MySQL 8.0.44 `sql/validation.sql` | PASS — 0 duplicates, 0 FK orphans, 0 negative qty/sales, 0 `ship < order`, 0 net-sales diff > $0.02, 2 distinct `Electronics` IDs (`13`, `37`) |
| Live MySQL 8.0.44 reload idempotency | PASS — re-running `normalization.sql` + `star_schema.sql` kept `(172765, 62897, 31644664.75, 3806420.63)` unchanged |
| Live MySQL 8.0.44 `sql/analytics.sql` (`Q01`–`Q72`) | PASS — **72/72 passed in 35.81s**, `0` failures (`Q48`: 2.22s, `Q62`: 2.01s; all others < 2s) |
| SQLite mirror ETL (`python -m scripts.etl --target sqlite --validate-sql`) | PASS — 14 tables + 2 views, 0 FK violations, `reconciled: True` |
| Automated test suite (`python -m pytest tests/ -v`) | PASS — **13/13 passed in 5.40s** (8 unit/boundary + 5 integration) |
| Dependency audit (`python -m pip check`) | PASS — `No broken requirements found.` |
| Security audit (`bandit -r scripts/ tests/ -ll -q`) | PASS — exit code `0` (**0 High, 0 Medium** issues across 3,820+ LOC) |
| Notebook execution (7/7) | PASS — **49/49 code cells executed, 0 errors** |
| Excel workbook (`excel/Retail_Sales_Analytics.xlsx`) | PASS — 9 sheets, **833 live formulas**, **0 errors** (Excel 16.0 COM `CalculateFullRebuild()`) |
| DAX schema compatibility (`docs/DAX_MEASURES.md`) | PASS — **52 measures**, 23 unique `table[col]` refs checked against `sql/star_schema.sql`, **0 invalid refs** *(labeled unexecuted reference measures)* |
| Visual inspection (`visuals/*.png`) | PASS — all 16 PNGs visually inspected; 3 interactive Plotly HTMLs present |

## Data Privacy Audit Findings

- **Real Personal Data / Secrets Exposure:** **NONE found.**
  - `Customer Email` (raw): 1 unique masked value (`XXXXXXXXX`) — 0 real emails.
  - `Customer Password` (raw): 1 unique masked value (`XXXXXXXXX`) — 0 real passwords.
  - Phone/email regex scan across raw CSV, processed CSV, Excel workbook, SQL, scripts, notebooks, reports, and docs: **0 hits**.
  - Git history scan: 4 commits contain standard Git author commit metadata (no API keys, tokens, `.env`, or passwords committed).
- **Synthetic Fields Found & Minimized:**
  - Raw `DataCoSupplyChainDataset.csv.gz` (already published on GitHub, **CC BY 4.0**) contains **fictional/synthetic** customer names (`Mary` = 65,150 rows; `Smith` = 64,104 rows) and synthetic street strings (e.g., `5365 Noble Nectar Island`).
  - **Remediation applied:** `Customer Email`, `Customer Password`, `Customer Fname`, `Customer Lname`, and `Customer Street` are now dropped during cleaning and replaced with pseudonymized `customer_code` (`CUST-XXXXX`) across all cleaned/transformed CSVs, SQLite/MySQL tables (`customers`, `dim_customer`), and notebook outputs. Excel `Data_Sample` already excluded all name/street fields.
  - **Note on already-published raw archive:** Because the unmodified CC BY 4.0 raw archive (`data/raw/DataCoSupplyChainDataset.csv.gz`) contains strictly **fictional/anonymized** data (zero real PII), rewriting public Git history (`filter-repo` / force-push) is **not recommended** — it would break reproducibility against the official Mendeley Data SHA-256 checksum. If your organization's policy forbids even synthetic names in raw archives, remove the archive from history and rely solely on `scripts/download_data.py` to fetch from the upstream CC BY 4.0 source.

## Remaining Limitations

- **Power BI Desktop DAX execution:** All **52 measures** remain **unexecuted reference measures** (no `.pbix`/`.pbip` files built per scope).
- **No COGS / actual freight cost data:** Limits causal profit-erosion diagnosis (`r(net_sales, profit) = 0.1353`, OLS `R² = 0.0183`).
- **Oct 2017 regime shift & partial 2018:** Only 4 post-shift months (`2017-10`–`2018-01`) exist; 12-month 2018 forecasting is deferred until 12–18 months of post-shift data accrue.
- **Git commit author email:** Standard public Git commit metadata is visible in Git history; users preferring private email can configure GitHub's `noreply` address for future commits.
