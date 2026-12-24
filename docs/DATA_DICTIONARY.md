# Data Dictionary — Retail Sales Advanced Data Analysis

## Dataset Overview & Attribution

- **Dataset Name:** DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS (Version 5)
- **Authors:** Fabián Constante, Fernando Silva, António Pereira
- **Original Source URL / DOI:** [https://data.mendeley.com/datasets/8gx2fvg2k6/5](https://data.mendeley.com/datasets/8gx2fvg2k6/5) (`10.17632/8gx2fvg2k6.5`)
- **License & Permitted Use:** **CC BY 4.0** — free to copy, redistribute, transform, and analyze for any purpose with attribution.
- **Records (Raw & Cleaned):** **180,519** order line items (**65,752** distinct orders; **20,652** distinct customers; **118** distinct products)
- **Columns:** **53** raw → **60** cleaned (13 redundant/masked/empty/PII-like columns dropped + quality, pseudonym, & outlier flags added) → **91** transformed
- **Date Range:** `2015-01-01 00:00:00` to `2018-01-31 23:38:00` (`ship_date` extends to `2018-02-06 22:14:00`)

## Raw-to-Cleaned Column Mapping

### Core Order, Shipping & Payment Fields

| Cleaned Column | Raw Column | Type | Nullable | Description & Cleaning Rule |
| --- | --- | --- | :---: | --- |
| `order_item_id` | `Order Item Id` | `Int64` (PK) | No | Unique line-item identifier (180,519 unique; fact-table grain) |
| `order_id` | `Order Id` | `Int64` | No | Customer order header ID (65,752 unique; 1–5 items/order) |
| `order_date` | `order date (DateOrders)` | `datetime64` | No | Order placement timestamp (0 invalid dates) |
| `ship_date` | `shipping date (DateOrders)` | `datetime64` | No | Actual shipment timestamp (always `>= order_date`) |
| `shipping_days_actual` | `Days for shipping (real)` | `Int64` | No | Actual calendar days to ship (range 0–6) |
| `shipping_days_scheduled` | `Days for shipment (scheduled)` | `Int64` | No | Scheduled SLA days (0=Same Day, 1=First, 2=Second, 4=Standard) |
| `ship_mode` | `Shipping Mode` | `string` | No | `Standard Class`, `Second Class`, `First Class`, `Same Day` |
| `delivery_status` | `Delivery Status` | `string` | No | `Late delivery`, `Advance shipping`, `Shipping on time`, `Shipping canceled` |
| `late_delivery_risk` | `Late_delivery_risk` | `Int64` (0/1) | No | Binary flag indicating late-delivery risk (1 = at risk) |
| `order_status` | `Order Status` | `string` | No | Standardized uppercase; 9 statuses (`COMPLETE`..`SUSPECTED_FRAUD`) |
| `payment_type` | `Type` | `string` | No | Standardized uppercase: `DEBIT`, `TRANSFER`, `PAYMENT`, `CASH` |

### Customer & Geography Fields

| Cleaned Column | Raw Column | Type | Nullable | Description & Cleaning Rule |
| --- | --- | --- | :---: | --- |
| `customer_id` | `Customer Id` | `Int64` (FK) | No | Unique customer identifier (verified identical to `Order Customer Id`) |
| `customer_code` | *(derived)* | `string` | No | Pseudonymized customer key (`CUST-00001`); replaces synthetic names/streets |
| `customer_segment` | `Customer Segment` | `string` | No | `Consumer`, `Corporate`, `Home Office` |
| `customer_city` | `Customer City` | `string` | No | 3 column-shifted rows (`'CA'`) replaced with `"Unknown"` |
| `customer_state` | `Customer State` | `string` | No | Uppercased; 3 shifted ZIP codes moved to `customer_zipcode` |
| `customer_zipcode` | `Customer Zipcode` | `string` | Yes | Zero-padded 5-digit string; repaired 3 missing shifted US ZIPs |
| `customer_country` | `Customer Country` | `string` | No | `'EE. UU.'` standardized to `'United States'`; `'Puerto Rico'` kept |
| `store_latitude` / `store_longitude` | `Latitude` / `Longitude` | `float64` | Yes | Store geographic coordinates |
| `market` | `Market` | `string` | No | 5 global markets: `LATAM`, `Europe`, `Pacific Asia`, `USCA`, `Africa` |
| `order_region` | `Order Region` | `string` | No | 23 global destination sub-regions |
| `order_country` | `Order Country` | `string` | No | 164 destination countries (Spanish labels decoded from `latin-1` to UTF-8) |
| `order_state` / `order_city` | `Order State` / `Order City` | `string` | No | 1,089 states / 3,597 cities; trimmed and collapsed whitespace |
| `order_zipcode` | `Order Zipcode` | `string` | Yes | 155,679 nulls (86.24% — mostly non-US addresses); preserved honestly |

### Product & Financial Fields

| Cleaned Column | Raw Column | Type | Nullable | Description & Cleaning Rule |
| --- | --- | --- | :---: | --- |
| `department_id` / `department_name` | `Department Id` / `Department Name` | `Int64` / `string` | No | 11 top-level departments |
| `category_id` / `category_name` | `Category Id` / `Category Name` | `Int64` / `string` | No | 51 IDs / 50 names (`13` = Footwear/Electronics, `37` = Outdoors/Electronics) |
| `product_id` / `product_name` | `Product Card Id` / `Product Name` | `Int64` / `string` | No | 118 unique retail SKUs (1:1 mapping verified) |
| `product_unit_price` | `Product Price` | `float64` | No | List price before discount |
| `product_image_url` | `Product Image` | `string` | Yes | Reference URL string from source system |
| `quantity` | `Order Item Quantity` | `Int64` | No | Units ordered per line item (1–5; 0 invalid rows) |
| `gross_sales` | `Sales` | `float64` | No | Pre-discount line-item sales (`price * quantity`) |
| `discount_amount` | `Order Item Discount` | `float64` | No | Dollar discount applied on line item |
| `discount_rate_reported` | `Order Item Discount Rate` | `float64` | No | Source rate (note float32 rounding: 10,026 rows differ from `discount/gross` by `>$0.05`) |
| `net_sales` | `Order Item Total` | `float64` | No | Post-discount net sales (`gross_sales - discount_amount`, 0 diffs `>$0.02`) |
| `profit` | `Order Profit Per Order` | `float64` | No | Line-item profit/loss USD (33,784 negative rows preserved) |
| `profit_ratio_reported` | `Order Item Profit Ratio` | `float64` | Yes | Source profit ratio (`profit / net_sales`) |

## Dropped Raw Columns (13 Total)

- **6 verified exact duplicates:** `Order Customer Id`, `Order Item Cardprod Id`, `Product Category Id`, `Benefit per order`, `Sales per customer`, `Order Item Product Price`.
- **4 empty, constant, or masked columns:** `Product Description` (100% null), `Customer Email` (`XXXXXXXXX`), `Customer Password` (`XXXXXXXXX`), `Product Status` (constant `0`).
- **3 synthetic PII-like columns removed for data minimization:** `Customer Fname`, `Customer Lname` (8 nulls in raw), `Customer Street` — replaced with `customer_code` (`CUST-XXXXX`).

## Key Engineered & Flag Fields

- **Validity & Quality Flags:** `is_valid_order` (`False` for `CANCELED` & `SUSPECTED_FRAUD`), `is_order_zipcode_missing`, `customer_row_shifted_flag`, `is_invalid_ship_sequence`, `is_invalid_quantity`, `is_nonpositive_net_sales`, `outlier_iqr_*`, `outlier_z_*`, `is_any_iqr_outlier`, `is_any_z_outlier`.
- **Temporal:** `order_year`, `order_quarter`, `order_month`, `order_year_quarter`, `order_year_month`, `order_day_of_week`, `order_day_of_week_num`, `order_hour`, `is_weekend`, `is_full_calendar_year` (`True` for 2015–2017).
- **Shipping & Financials:** `shipping_days_computed`, `shipping_delay_days`, `is_late_delivery_actual`, `discount_pct`, `discount_band`, `profit_margin_pct`, `gross_profit_margin_pct`, `unit_net_price`, `is_loss_making`, `category_full_label`.
- **Aggregated Rollups:** `line_item_count`, `order_net_sales`, `order_profit`, `customer_order_frequency`, `customer_lifetime_net_sales`, `customer_lifetime_profit`, `customer_aov`, `customer_is_repeat`.

## Known Limitations

1. **No unit-cost (COGS) column:** Profit is supplied directly; extreme profit variance (`r(net_sales, profit) = 0.1353`) cannot be decomposed into product cost vs. shipping cost.
2. **Oct 2017 basket regime shift:** Pre-Oct 2017 averaged **3.00 items/order** (`$537.13` AOV); Oct 2017–Jan 2018 averaged **1.02 items/order** (`$271.16` AOV, `$139.75` in Jan 2018).
3. **Spanish country labels:** Destination country labels retain UTF-8 Spanish names (e.g., `Estados Unidos`, `Francia`, `Alemania`) to avoid lossy manual translation errors.
4. **Fictionalized customer records:** Names/streets are synthetic/anonymized and unsuitable for real-world PII matching.
