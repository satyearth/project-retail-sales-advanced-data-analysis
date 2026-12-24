# Power BI Implementation Guide (Reference Blueprint)

> **Scope Notice:** Per project scope rules, **no `.pbix` or `.pbip` files are included** in this repository. This guide documents how an analyst can load the star schema (`sql/star_schema.sql`) and apply the 52 reference measures from [`docs/DAX_MEASURES.md`](./DAX_MEASURES.md) inside Power BI Desktop.

## 1. Data Loading Strategy

Connect Power BI Desktop to either:
- **MySQL 8.0+:** `Get Data -> MySQL database` using local credentials configured outside the repo (import `dim_date`, `dim_customer`, `dim_product`, `dim_location`, `dim_shipping`, `fact_sales`).
- **CSV / SQLite Alternative:** Load `data/processed/retail_sales_transformed.csv` or the SQLite star schema via ODBC, shaping into the same 5 dimensions + 1 fact table.

Disable **Auto Date/Time** under `File -> Options -> Data Load` to avoid hidden duplicate calendar tables bloating memory.

## 2. Creating & Marking the Date Table

If importing `dim_date` from SQL, skip DAX table creation. Otherwise, create a calculated Date table:

```dax
dim_date =
VAR StartDate = DATE( 2015, 1, 1 )
VAR EndDate   = DATE( 2018, 2, 6 )
RETURN
ADDCOLUMNS(
    CALENDAR( StartDate, EndDate ),
    "date_key",              VALUE( FORMAT( [Date], "YYYYMMDD" ) ),
    "year_num",              YEAR( [Date] ),
    "quarter_num",           QUARTER( [Date] ),
    "year_quarter",          YEAR( [Date] ) & "-Q" & QUARTER( [Date] ),
    "month_num",             MONTH( [Date] ),
    "month_name",            FORMAT( [Date], "MMMM" ),
    "month_short",           FORMAT( [Date], "MMM" ),
    "year_month_label",            FORMAT( [Date], "YYYY-MM" ),
    "day_of_week_num",       WEEKDAY( [Date], 2 ),
    "day_of_week_name",      FORMAT( [Date], "dddd" ),
    "is_weekend",            IF( WEEKDAY( [Date], 2 ) IN { 6, 7 }, 1, 0 ),
    "is_full_calendar_year", IF( YEAR( [Date] ) IN { 2015, 2016, 2017 }, 1, 0 )
)
```

1. Rename `[Date]` to `[full_date]`.
2. Right-click `dim_date` -> **Mark as date table** -> select `full_date`.
3. Set **Sort by column**:
   - `month_name` sorted by `month_num`
   - `month_short` sorted by `month_num`
   - `day_of_week_name` sorted by `day_of_week_num`

## 3. Model Relationships (Star Schema)

Configure **single-direction, one-to-many (`1:*`)** relationships radiating from dimensions into `fact_sales`:

| From (1-side) | To (*-side) | Active? | Cross-Filter Direction |
| --- | --- | :---: | --- |
| `dim_date[date_key]` | `fact_sales[order_date_key]` | **Yes** | Single |
| `dim_date[date_key]` | `fact_sales[ship_date_key]` | No (used via `USERELATIONSHIP`) | Single |
| `dim_customer[customer_key]` | `fact_sales[customer_key]` | **Yes** | Single |
| `dim_product[product_key]` | `fact_sales[product_key]` | **Yes** | Single |
| `dim_location[location_key]` | `fact_sales[location_key]` | **Yes** | Single |
| `dim_shipping[shipping_key]` | `fact_sales[shipping_key]` | **Yes** | Single |

> Avoid bi-directional cross-filtering unless solving a specific audited many-to-many scenario; single-direction star schemas prevent ambiguous filter propagation.

## 4. Recommended Report Pages

1. **Executive Overview:** KPI cards (`Total Sales`, `Total Profit`, `Profit Margin %`, `Total Orders`, `Average Order Value`, `Late Delivery Risk %`), Year slicer (annotating partial 2018), monthly revenue trend with `Rolling 3M Monthly Avg`, Market bar chart.
2. **Product & Discount Profitability:** Matrix by `department_name` -> `category_full_label` (prevents merging Electronics IDs 13 & 37!), Pareto 80/20 curve, discount band vs. `Loss Item Rate %`.
3. **Customers, RFM & Retention:** Customer segment comparison, repeat vs. new customer stacked trend, RFM scatter/summary, annual retention card.
4. **Global Logistics & Risk:** Shipping mode SLA gap, `Market × Ship Mode` late delivery heatmap, `Excluded Revenue Rate %` (Canceled & Suspected Fraud) by country/payment type.

## 5. Display Folder Organization

Store all 52 measures in a dedicated empty table named `_Measures` organized into folders:
- `01 Core KPIs` (M01–M12)
- `02 Intermediate & Diagnostics` (M13–M24)
- `03 Time Intelligence` (M25–M36)
- `04 Ranking, Pareto & Retention` (M37–M52)

## 6. Model Hygiene & Known Caveats

- Hide surrogate key columns (`*_key`) and `is_valid_order` from Report View; use semantic labels and measures.
- Explicitly annotate **October 2017** on all trend charts so stakeholders do not misread the 3.0 → 1.0 items/order shift as organic churn.
- Exclude `2018` (`is_full_calendar_year = 0`) on annual YoY comparison visuals.
- All DAX formulas in `docs/DAX_MEASURES.md` are **reference definitions** and should be validated against `sql/validation.sql` KPI totals immediately upon importing into Power BI Desktop.
