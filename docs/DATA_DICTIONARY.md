# Data dictionary

Each row represents one order line. All 180,519 rows remain after [cleaning](../scripts/cleaning.py). The [source](../data/README.md) has 53 columns, the cleaned file has 60 and [transformation](../scripts/transformation.py) brings the total to 91. Orders run from 2015-01-01 00:00 to 2018-01-31 23:38. Shipments extend to 2018-02-06 22:14.

## Source fields

Types describe the cleaned data. Nullable refers to [MySQL staging](../sql/schema.sql). Only `order_zipcode` has missing values after cleaning. Money is in USD.

| Field | Source | Type | Nullable | Meaning |
| --- | --- | --- | --- | --- |
| `order_item_id` | `Order Item Id` | `Int64` (PK) | No | Unique line key |
| `order_id` | `Order Id` | `Int64` | No | 65,752 orders with 1–5 lines each |
| `order_date` | `order date (DateOrders)` | `datetime64` | No | Placement time |
| `ship_date` | `shipping date (DateOrders)` | `datetime64` | No | Shipment time, on or after placement |
| `shipping_days_actual` | `Days for shipping (real)` | `Int64` | No | Recorded days, 0–6 |
| `shipping_days_scheduled` | `Days for shipment (scheduled)` | `Int64` | No | Promised days, 0, 1, 2 or 4 |
| `ship_mode` | `Shipping Mode` | `string` | No | Same Day, First Class, Second Class or Standard Class |
| `delivery_status` | `Delivery Status` | `string` | No | Late delivery, Advance shipping, Shipping on time or Shipping canceled |
| `late_delivery_risk` | `Late_delivery_risk` | `Int64` (0/1) | No | Source risk flag, 1 for at risk |
| `order_status` | `Order Status` | `string` | No | Nine uppercase statuses |
| `payment_type` | `Type` | `string` | No | DEBIT, TRANSFER, PAYMENT or CASH |
| `customer_id` | `Customer Id` | `Int64` (FK) | No | 20,652 customers |
| `customer_code` | *(derived)* | `string` | No | Pseudonym such as CUST-00001 |
| `customer_segment` | `Customer Segment` | `string` | No | Consumer, Corporate or Home Office |
| `customer_city` | `Customer City` | `string` | No | Unknown on three repaired rows |
| `customer_state` | `Customer State` | `string` | No | Uppercase state code |
| `customer_zipcode` | `Customer Zipcode` | `string` | Yes | Five digits, including restored ZIPs on three rows |
| `customer_country` | `Customer Country` | `string` | No | EE. UU. becomes United States. Puerto Rico stays unchanged. |
| `store_latitude` / `store_longitude` | `Latitude` / `Longitude` | `float64` | Yes | Store coordinates |
| `market` | `Market` | `string` | No | LATAM, Europe, Pacific Asia, USCA or Africa |
| `order_region` | `Order Region` | `string` | No | 23 destination regions |
| `order_country` | `Order Country` | `string` | No | 164 destinations with original Spanish labels |
| `order_state` / `order_city` | `Order State` / `Order City` | `string` | No | 1,089 states and 3,597 cities after trimming whitespace |
| `order_zipcode` | `Order Zipcode` | `string` | Yes | 155,679 missing (86.24%), mostly outside the US |
| `department_id` / `department_name` | `Department Id` / `Department Name` | `Int64` / `string` | No | 11 departments |
| `category_id` / `category_name` | `Category Id` / `Category Name` | `Int64` / `string` | No | 51 IDs and 50 names. Electronics has IDs 13 and 37. |
| `product_id` / `product_name` | `Product Card Id` / `Product Name` | `Int64` / `string` | No | 118 distinct products and names |
| `product_unit_price` | `Product Price` | `float64` | No | List price per unit |
| `product_image_url` | `Product Image` | `string` | Yes | Source image URL |
| `quantity` | `Order Item Quantity` | `Int64` | No | 1–5 units per line |
| `gross_sales` | `Sales` | `float64` | No | Sales before discounts |
| `discount_amount` | `Order Item Discount` | `float64` | No | Discount in USD |
| `discount_rate_reported` | `Order Item Discount Rate` | `float64` | No | Source fraction. Gross sales times this rate differs from the recorded discount by over $0.05 on 10,026 lines. |
| `net_sales` | `Order Item Total` | `float64` | No | Sales after discounts |
| `profit` | `Order Profit Per Order` | `float64` | No | Line profit, including 33,784 losses across all statuses |
| `profit_ratio_reported` | `Order Item Profit Ratio` | `float64` | Yes | Source profit as a fraction of net sales |

## Removed fields

The [quality report](../data/processed/data_quality_report.json) records 13 removals.

- Six duplicates matched retained fields exactly. `Order Customer Id`, `Order Item Cardprod Id` and `Product Category Id` repeated their respective IDs. `Benefit per order`, `Sales per customer` and `Order Item Product Price` repeated profit, net sales and unit price.
- `Product Description` was empty, `Product Status` was always 0 and `Customer Email` and `Customer Password` were masked.
- `Customer Fname`, `Customer Lname` (eight missing) and `Customer Street` contained synthetic personal details. Use `customer_code` for display.

## Cleaning checks

- `is_valid_order` excludes `CANCELED` and `SUSPECTED_FRAUD`. The second status is a flag only.
- `customer_row_shifted_flag` marks corrected city, state and ZIP fields. `is_order_zipcode_missing` marks missing destination codes.
- `is_invalid_ship_sequence` flags shipping before ordering. `is_invalid_quantity` and `is_nonpositive_net_sales` flag missing or nonpositive values.
- `net_sales_reconcile_diff` is net sales minus (gross sales minus discount), rounded to four decimals. No absolute difference exceeded $0.02.
- `outlier_iqr_*` and `outlier_z_*` apply to `gross_sales`, `net_sales`, `discount_amount`, `profit` and `shipping_days_actual`. The first flags values beyond 1.5 interquartile ranges from the quartiles. The second flags absolute z-scores above 3. `is_any_iqr_outlier` and `is_any_z_outlier` combine each set of flags.

## Derived fields

| Fields | Definition |
| --- | --- |
| `order_year`, `order_quarter`, `order_month`, `order_hour` | Calendar parts of the order timestamp |
| `order_year_quarter`, `order_year_month` | Labels such as 2017-Q4 and 2017-10 |
| `order_day_of_week`, `order_day_of_week_num`, `is_weekend` | Weekday name, Monday = 0 through Sunday = 6, and Saturday or Sunday flag. SQL uses 1–7. |
| `is_full_calendar_year` | True for 2015–2017. Only January has orders in 2018. |
| `shipping_days_computed`, `shipping_delay_days`, `is_late_delivery_actual` | Elapsed days from timestamps, actual minus scheduled days, and positive delay flag |
| `discount_pct`, `is_discounted`, `discount_band` | Discount as a percentage of gross sales, positive discount flag and band (0%, then five-point bands through 20%, then above 20%, or Unknown) |
| `profit_margin_pct`, `gross_profit_margin_pct`, `is_loss_making` | Profit as a percentage of net and gross sales, and negative profit flag |
| `unit_net_price`, `category_full_label` | Net sales per unit and department / category label |
| `line_item_count`, `order_net_sales`, `order_profit` | Line count and sums per order, repeated on each line |
| `customer_order_frequency`, `customer_lifetime_net_sales`, `customer_lifetime_profit` | Distinct valid orders and total valid sales and profit per buyer |
| `customer_first_order_date`, `customer_last_order_date`, `customer_aov`, `customer_is_repeat` | First and last valid purchase, average order value and at least two valid orders |

Count repeated totals once per order or customer. Buyers without valid orders have zero totals, missing dates and average value, and a false repeat flag. Ratios with zero denominators are missing.

The local `orders_summary.csv` also includes `order_total_quantity`, `order_gross_sales`, `order_discount_amount`, `order_profit_margin_pct` and `order_discount_pct` for each order. `order_shipping_days_actual` and `order_shipping_days_scheduled` use the first line. `order_late_delivery_risk` takes the highest line flag.
