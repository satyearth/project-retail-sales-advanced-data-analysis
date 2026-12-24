# Verification & Audit Report

This document records the exact commands executed, verified results, skipped/unavailable external checks, and remaining limitations for **Retail Sales — Advanced Data Analysis**.

## Environment

- **OS:** Windows (`win32`)
- **Python Environment:** Project `.venv` — **Python 3.12.16**
- **Excel Verification Host:** Microsoft Excel **16.0.19127.21032** (COM automation via `win32com.client`)
- **MySQL Server:** **Not installed / unavailable** in this execution environment
- **GitHub CLI (`gh`):** Not installed (Git credential manager used for push; verify repository metadata/topics separately)

## Executed Checks & Results

| Check | Exact Command | Result |
| --- | --- | --- |
| Raw dataset integrity & SHA-256 | `python -m scripts.download_data --ensure-raw` | PASS — `DataCoSupplyChainDataset.csv` (95,729,629 bytes, SHA-256 `994b3c8d...`), `DescriptionDataCoSupplyChain.csv` (3,391 bytes, SHA-256 `1812b786...`) |
| Cleaning pipeline | `python -m scripts.cleaning` | PASS — 180,519 → 180,519 rows (100% retained), 53 → 62 columns, 25,526 whitespace cells trimmed, 3 shifted US customer rows repaired, 8 missing last names marked `"Unknown"`, 0 invalid dates, 0 PK duplicates |
| Transformation pipeline | `python -m scripts.transformation` | PASS — 180,519 × 93 transformed rows, 65,752 orders (62,897 valid), true valid AOV `$503.12` vs. line-item mean `$183.17`, zero pandas deprecation warnings |
| Static SQL validation | `python -m scripts.etl --target sqlite --validate-sql` | PASS — 5/5 SQL files present, balanced parentheses, 0 hardcoded secrets, **72 unique queries** (`Q01`–`Q72`), 0 unknown table references |
| SQLite 3NF + Star Schema ETL | `python -m scripts.etl --target sqlite --validate-sql` | PASS — 14 tables & 2 views loaded, **0 FK violations**, `reconciled: True` across staging/3NF/star schema (`$31,644,665.09` valid net sales, `$3,806,420.63` profit) |
| Visualization generation | `python -m scripts.generate_visuals` | PASS — **19 files** (16 PNGs + 3 interactive Plotly HTMLs); visual inspection verified `01`, `06`, `07`, `10`, `16` and fixed two label overlaps before regenerating |
| Excel workbook & COM formula audit | `python -m scripts.build_excel` + Excel 16.0 COM `CalculateFullRebuild()` | PASS — 9 sheets, **833 live formulas**, **0 formula errors**, dynamic filter `C4` tested on `ALL` (`$31,644,665.08`, 62,897 orders, `$503.12` AOV) and `2017` (`$10,140,401.10`, 20,910 orders, `$484.95` AOV), cross-sheet reconcile diff `$0.01` (monthly rounding) |
| Notebook execution (all 7) | `jupyter nbconvert --to notebook --execute --inplace` | PASS — **49/49 code cells executed, 0 errors** (`01`: 8/8, `02`: 8/8, `03`: 6/6, `04`: 6/6, `05`: 7/7, `06`: 9/9, `07`: 5/5) |
| Automated pytest suite | `pytest tests/ -v` | PASS — **13 passed in 5.28s** (8 unit/boundary tests + 5 integration tests) |
| Python syntax check | `python -m compileall -q scripts/ tests/` | PASS — exit code 0 |
| Link, secret, scope & path audit | Python regex scan across Markdown, SQL, Python, YAML | PASS — 0 broken relative links (post-creation of this file), 0 hardcoded user paths, 0 secrets, 0 `.pbix`/`.pbip` files, **52 DAX measures** |

## Skipped / Unverified Items & Limitations

1. **Live MySQL 8.0+ server integration:** **Not executed** because no MySQL daemon (`mysql`/`mysqld`) is installed in this environment. All MySQL scripts (`sql/schema.sql`, `normalization.sql`, `star_schema.sql`, `analytics.sql`, `validation.sql`) passed static checks and equivalent DDL/ETL reconciliation passed in SQLite (`PRAGMA foreign_keys = ON`). To verify against live MySQL:
   ```bash
   cp .env.example .env   # Fill in local MySQL 8.0+ credentials
   python -m scripts.etl --target mysql --validate-sql
   mysql -u "$DB_USER" -p retail_sales_analytics < sql/validation.sql
   mysql -u "$DB_USER" -p retail_sales_analytics < sql/analytics.sql
   ```
2. **Power BI Desktop DAX execution:** All **52 measures** in [`docs/DAX_MEASURES.md`](./DAX_MEASURES.md) are explicitly labeled as **reference measures** and were not executed in Power BI Desktop (no `.pbix`/`.pbip` files created per project scope).
3. **Excel native PivotTables / Slicers:** Implemented via a formula-driven Dashboard with a Data Validation dropdown (`Dashboard!C4`), live `SUMIFS`/`AVERAGEIFS`/`RANK`/cumulative formulas, and an AutoFilter Excel Table (`Data_Sample`) for cross-platform reliability across `openpyxl` and Excel.
4. **GitHub Actions CI & Repo Metadata:** Push status is verified via `git push`; remote CI execution and GitHub repository description/topics depend on authenticated GitHub access and runner completion after push.
