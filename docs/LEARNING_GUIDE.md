# Learning Guide — How to Study & Reproduce This Project

This repository is structured as a realistic end-to-end data analytics curriculum progressing from raw CSV profiling through dimensional warehousing, advanced SQL, statistical inference, business frameworks, and Excel/DAX reporting.

## Recommended Learning Path

1. **Understand the Data (`notebooks/01_data_understanding.ipynb` + `docs/DATA_DICTIONARY.md`)**
   - Practice spotting *silent* defects before modeling: duplicate display names (`Electronics` ID 13 vs 37), float32 rounding (`discount_rate_reported`), column-shifted customer records, and regime shifts (`Oct 2017`).
2. **Clean with Traceability (`scripts/cleaning.py` + `notebooks/02_data_cleaning.ipynb`)**
   - Learn why **flagging outliers** beats silently deleting legitimate high-value or heavy-loss orders.
   - Always output a before/after audit log (`data/processed/data_quality_report.json`).
3. **Engineer Features & Guard Grain (`scripts/transformation.py` + `notebooks/03_data_transformation.ipynb`)**
   - Master the difference between **line-item mean ($183.17)** and **true order-level AOV ($503.12)**.
4. **Model the Warehouse (`sql/schema.sql`, `normalization.sql`, `star_schema.sql`, `scripts/etl.py`)**
   - Compare **3NF operational design** (eliminates update anomalies) vs. **Star Schema** (optimizes BI joins and slicing).
   - Inspect why `order_zipcode_key = COALESCE(order_zipcode, '')` prevents duplicate rows in SQL `UNIQUE` constraints.
5. **Practice SQL Progression (`sql/analytics.sql`)**
   - Start with `Q01`–`Q10`, then joins/CTEs (`Q11`–`Q24`), window functions (`Q25`–`Q42`), and executive business analytics (`Q43`–`Q72`).
6. **Move from Plots to Statistics (`notebooks/04_exploratory_analysis.ipynb` → `05_statistical_analysis.ipynb`)**
   - Notice why large-sample p-values (*n* > 170,000) must always be paired with **effect sizes** (Cramér's V, dollar deltas, confidence intervals).
   - Check assumptions before choosing tests (Welch's *t* + Mann-Whitney U, ANOVA + Kruskal-Wallis, HC3 robust OLS).
7. **Apply Business & Time-Series Frameworks (`notebooks/06_business_analytics.ipynb` → `07_advanced_analytics.ipynb`)**
   - Observe how recognizing the **Oct 2017 single-item shift** protects both **Market Basket Analysis** and **Forecasting** from misleading conclusions.
8. **Translate into Stakeholder Deliverables**
   - Open `excel/Retail_Sales_Analytics.xlsx` and toggle cell `C4` on `Dashboard`.
   - Read `docs/DAX_MEASURES.md` to map SQL KPIs directly into Power BI filter context.
   - Read `reports/EXECUTIVE_SUMMARY.md` to see how technical findings become concise executive recommendations.

## Common Beginner Mistakes Avoided Here

- Averaging `net_sales` per row and calling it AOV.
- Mixing `CANCELED` and `SUSPECTED_FRAUD` rows into realized sales KPIs.
- Grouping solely by `category_name` instead of `category_id` / `category_full_label`.
- Comparing partial year `2018` (Jan only) directly against full 12-month years `2015`–`2017`.
- Claiming correlation/regression proves causation or deploying forecasts across an unmodeled structural break.
- Hardcoding database credentials or absolute laptop paths inside scripts/notebooks.
