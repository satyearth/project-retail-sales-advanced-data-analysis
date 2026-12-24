# SQL Analytics Guide (72 Queries)

All SQL scripts live under [`sql/`](../sql/) and target **MySQL 8.0+** (`utf8mb4`, `InnoDB`, CTEs, window functions).

## Script Inventory

| File | Purpose | Statements |
| --- | --- | ---: |
| [`sql/schema.sql`](../sql/schema.sql) | Database creation (`utf8mb4`) and `stg_retail_sales` staging table DDL | 4 |
| [`sql/normalization.sql`](../sql/normalization.sql) | 3NF operational tables, constraints, indexes, and idempotent ETL loads | 15 |
| [`sql/star_schema.sql`](../sql/star_schema.sql) | 5 dimensions, `fact_sales`, recursive `dim_date` population, and 2 views | 17 |
| [`sql/analytics.sql`](../sql/analytics.sql) | **72 nonredundant analytical queries** (`Q01`–`Q72`) | 73 |
| [`sql/validation.sql`](../sql/validation.sql) | Row-count reconciliation, PK/FK orphan audits, arithmetic & KPI checks | 8 |

## Query Catalog (`sql/analytics.sql`)

### Section A — SQL Fundamentals (`Q01`–`Q10`)
- `Q01`–`Q04`: Grain inspection, `DISTINCT` markets/statuses, `WHERE` filtering & `ORDER BY`
- `Q05`–`Q08`: `GROUP BY`, `HAVING` thresholds, negative-profit product detection
- `Q09`–`Q10`: Date coverage summary and maximum discount audit

### Section B — Intermediate SQL (`Q11`–`Q24`)
- `Q11`–`Q13`: `INNER JOIN` rollups and `LEFT JOIN` anti-patterns (unused SKUs / fraud-only buyers)
- `Q14`–`Q16`: `CASE` order tiers, `COALESCE` postal completeness, **Electronics ID 13 vs 37 disambiguation**
- `Q17`–`Q20`: Scalar/correlated subqueries, CTEs, weekend vs. weekday AOV, conditional segment-by-market pivot
- `Q21`–`Q24`: Payment fraud rates, role-playing `ship_date` vs. `order_date`, 3NF join verification, canceled/fraud scope quantification

### Section C — Advanced SQL: Window Functions & Time Patterns (`Q25`–`Q42`)
- `Q25`–`Q27`: `ROW_NUMBER`, `RANK`, `DENSE_RANK`, and Top-N per department/market
- `Q28`–`Q32`: Cumulative running totals, 3M moving averages, `LAG` (MoM/YoY), `LEAD`, QoQ growth
- `Q33`–`Q36`: Inter-order purchase gaps (`DATEDIFF` + `LAG`), `FIRST_VALUE`/`LAST_VALUE`, `NTILE(4)` LTV quartiles, % share of department
- `Q37`–`Q42`: Monthly basket shift tracker, 7-day rolling daily sales, YTD resets, conditional year pivots, peak month `RANK()`, `PERCENT_RANK`/`CUME_DIST`

### Section D — Business Analytics SQL (`Q43`–`Q72`)
- `Q43`–`Q46`: Executive scorecard, full-year 2015–2017 YoY summary, department launch timeline, category profitability matrix
- `Q47`–`Q52`: Customer segments, top LTV customers, top-margin & worst-loss SKUs, 23 regions & top 20 countries
- `Q53`–`Q56`: Discount bands, shipping mode SLA gap, late-delivery profit comparison, Market × Ship Mode late matrix
- `Q57`–`Q61`: **Pareto 80/20** (products & customers), **RFM segmentation**, **monthly cohort retention (M1/M3/M6/M12)**, repeat frequency buckets
- `Q62`–`Q63`: **Market Basket co-occurrence pairs** (scoped pre-Oct 2017!), monthly seasonality (2015–2017)
- `Q64`–`Q72`: Fraud/canceled leakage by market & country, gross loss concentration, unit economics, day-of-week AOV, 3-year annual retention, cross-department baskets, IQR outlier sensitivity, 2017 quarterly market profit matrix

## Best Practices Applied

1. **Zero division safety:** Every ratio uses `NULLIF(denominator, 0)`.
2. **True AOV everywhere:** Always `SUM(net_sales) / COUNT(DISTINCT order_id)`.
3. **Explicit scope filtering:** Financial queries restrict to `is_valid_order = 1` unless auditing excluded orders.
4. **CTE readability:** Complex multi-step logic (cohorts, RFM, Pareto) is decomposed into named CTEs.
5. **No MySQL-only traps forgotten:** Uses `sql/analytics.sql` for MySQL 8.0+ (note that `DATE_FORMAT`, `DATEDIFF(a, b)`, `MONTHNAME`, and `GROUP_CONCAT` are MySQL 8 syntax; `scripts/etl.py` validates SQLite-mirror execution separately in integration tests).
