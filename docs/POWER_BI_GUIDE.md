# Power BI model guide

The [52 DAX measures](DAX_MEASURES.md) are unexecuted references. This repository contains no Power BI dashboard.

## Connect the tables

Import `fact_sales` and the five dimensions from [MySQL](DATA_MODEL.md#mysql-setup) or connect to the SQLite mirror through ODBC. A transformed CSV needs reshaping to match the [star schema](../sql/star_schema.sql).

Use one-to-many relationships with filters flowing from each dimension to `fact_sales`.

| Dimension | Fact column | Active |
| --- | --- | --- |
| `dim_date[date_key]` | `order_date_key` | Yes |
| `dim_date[date_key]` | `ship_date_key` | No. M20 activates it with `USERELATIONSHIP` |
| `dim_customer[customer_key]` | `customer_key` | Yes |
| `dim_product[product_key]` | `product_key` | Yes |
| `dim_location[location_key]` | `location_key` | Yes |
| `dim_shipping[shipping_key]` | `shipping_key` | Yes |

## Calendar

Turn off Auto date/time. Import `dim_date` or use the calculated table below and rename `Date` to `full_date`. Mark `dim_date` as the date table using `full_date`. Sort `month_name` and `month_short` by `month_num`, and `day_of_week_name` by `day_of_week_num`.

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

## Check the results

- Compare sales, profit and distinct orders with Q43 in [analytics.sql](../sql/analytics.sql) and the [verification totals](VERIFICATION.md). Check M35, M38, M46 and M49 against monthly, category and customer detail before relying on them.
- Use `category_full_label` for products. Mark October 2017 on trends and restrict annual comparisons to `is_full_calendar_year = 1`.
- Measures respond to report filters. Calculated columns and tables update on refresh. Keep row classifications in the source when available.
