# DAX Measures Reference Library (52 Measures)

> **Important Status Notice:** All formulas below are **unexecuted reference DAX measures** authored for the analytical star schema defined in [`sql/star_schema.sql`](../sql/star_schema.sql). No `.pbix` or `.pbip` files are built in this repository, and these measures have **not** been executed inside Power BI Desktop.

## Schema & Naming Conventions

- **Fact table:** `fact_sales` (grain: **1 row per `order_item_id`**; degenerate order ID: `order_id`).
- **Dimensions:** `dim_date` (active relationship on `order_date_key`, inactive relationship on `ship_date_key`), `dim_customer`, `dim_product`, `dim_location`, `dim_shipping`.
- **Validity convention:** Financial KPIs filter `fact_sales[is_valid_order] = 1` (excludes `CANCELED` and `SUSPECTED_FRAUD`), unless a measure explicitly inspects excluded revenue.
- **Zero-denominator safety:** All ratios use `DIVIDE(numerator, denominator, BLANK())`.

---

## Section 1 — Basic Core KPI Measures (M01–M12)

### M01 — Total Gross Sales (Valid)
- **Business Objective:** Measure total pre-discount merchandise value across valid orders.
- **DAX Formula:**
```dax
Total Gross Sales =
CALCULATE(
    SUM( fact_sales[gross_sales] ),
    fact_sales[is_valid_order] = 1
)
```
- **Required Tables/Columns:** `fact_sales[gross_sales]`, `fact_sales[is_valid_order]`.
- **Filter Context:** Respects all active dimension filters; restricts to valid orders.
- **Expected Interpretation:** Baseline top-line revenue before promotional discounts.
- **Edge Cases:** Returns `BLANK()` when no valid rows exist in current filter context.

### M02 — Total Discount Amount (Valid)
- **Business Objective:** Track total dollar value granted in line-item discounts.
- **DAX Formula:**
```dax
Total Discount Amount =
CALCULATE(
    SUM( fact_sales[discount_amount] ),
    fact_sales[is_valid_order] = 1
)
```
- **Required Tables/Columns:** `fact_sales[discount_amount]`, `fact_sales[is_valid_order]`.
- **Filter Context:** Slices cleanly by department, product, discount band, or region.
- **Expected Interpretation:** Reconciles `Total Gross Sales - Total Discount Amount ≈ Total Net Sales`.
- **Edge Cases:** Float rounding in raw exports can produce ±$0.01 aggregate differences.

### M03 — Total Sales (Valid Net Sales)
- **Business Objective:** Primary realized net revenue KPI (post-discount, excluding canceled/fraud).
- **DAX Formula:**
```dax
Total Sales =
CALCULATE(
    SUM( fact_sales[net_sales] ),
    fact_sales[is_valid_order] = 1
)
```
- **Required Tables/Columns:** `fact_sales[net_sales]`, `fact_sales[is_valid_order]`.
- **Filter Context:** Respects active filters on Date, Customer, Product, Location, Shipping.
- **Expected Interpretation:** Reference revenue metric for all profitability and growth measures.
- **Edge Cases:** Wrap with `COALESCE(..., 0)` only for visuals requiring explicit zero bars.

### M04 — Total Profit (Valid)
- **Business Objective:** Measure net profit dollars earned across valid transactions.
- **DAX Formula:**
```dax
Total Profit =
CALCULATE(
    SUM( fact_sales[profit] ),
    fact_sales[is_valid_order] = 1
)
```
- **Required Tables/Columns:** `fact_sales[profit]`, `fact_sales[is_valid_order]`.
- **Filter Context:** Aggregates positive and negative line items faithfully.
- **Expected Interpretation:** Negative values indicate net loss-making segments or periods.
- **Edge Cases:** Outlier high-loss items are retained intentionally in `fact_sales`.

### M05 — Total Quantity (Units Sold)
- **Business Objective:** Track physical unit volume shipped on valid orders.
- **DAX Formula:**
```dax
Total Quantity =
CALCULATE(
    SUM( fact_sales[quantity] ),
    fact_sales[is_valid_order] = 1
)
```
- **Required Tables/Columns:** `fact_sales[quantity]`, `fact_sales[is_valid_order]`.
- **Filter Context:** Additive across every dimension.
- **Expected Interpretation:** Useful for distinguishing price/mix shifts from volume growth.
- **Edge Cases:** Compare carefully across Oct 2017 when basket sizes shifted to 1 item/order.

### M06 — Total Orders (Distinct Valid Orders)
- **Business Objective:** Count distinct valid orders without inflating by multi-line items.
- **DAX Formula:**
```dax
Total Orders =
CALCULATE(
    DISTINCTCOUNT( fact_sales[order_id] ),
    fact_sales[is_valid_order] = 1
)
```
- **Required Tables/Columns:** `fact_sales[order_id]`, `fact_sales[is_valid_order]`.
- **Filter Context:** Semi-additive across products/departments (one order can span multiple departments!).
- **Expected Interpretation:** Sum of department order counts exceeds grand `Total Orders`.
- **Edge Cases:** Never use `COUNTROWS(fact_sales)` for order counts.

### M07 — Total Line Items
- **Business Objective:** Count individual transaction rows (fact-table grain check).
- **DAX Formula:**
```dax
Total Line Items =
CALCULATE(
    COUNTROWS( fact_sales ),
    fact_sales[is_valid_order] = 1
)
```
- **Required Tables/Columns:** `fact_sales[is_valid_order]`.
- **Filter Context:** Strictly additive across all dimensions.
- **Expected Interpretation:** Divided by `Total Orders`, yields average basket lines per order.
- **Edge Cases:** Drops sharply per order starting October 2017 (~3.0 → 1.0).

### M08 — Total Customers (Active Valid)
- **Business Objective:** Count distinct customers with at least one valid order in context.
- **DAX Formula:**
```dax
Total Customers =
CALCULATE(
    DISTINCTCOUNT( fact_sales[customer_key] ),
    fact_sales[is_valid_order] = 1
)
```
- **Required Tables/Columns:** `fact_sales[customer_key]`, `fact_sales[is_valid_order]`.
- **Filter Context:** Non-additive across time/product/region (same customer buys across periods).
- **Expected Interpretation:** Unique active buyers, not catalog size (`COUNTROWS(dim_customer)`).
- **Edge Cases:** Excludes customers whose only orders were canceled or flagged as fraud.

### M09 — Total Products (Active SKUs Sold)
- **Business Objective:** Count unique products with at least one valid sale in filter context.
- **DAX Formula:**
```dax
Total Products =
CALCULATE(
    DISTINCTCOUNT( fact_sales[product_key] ),
    fact_sales[is_valid_order] = 1
)
```
- **Required Tables/Columns:** `fact_sales[product_key]`, `fact_sales[is_valid_order]`.
- **Filter Context:** Non-additive across months or regions.
- **Expected Interpretation:** Measures active assortment breadth versus the 118-SKU catalog.
- **Edge Cases:** New departments launched Oct 2017 expand active SKU count over time.

### M10 — Average Order Value (True AOV)
- **Business Objective:** Compute order-level revenue per distinct valid order.
- **DAX Formula:**
```dax
Average Order Value =
DIVIDE( [Total Sales], [Total Orders] )
```
- **Required Tables/Columns:** Depends on `[Total Sales]`, `[Total Orders]`.
- **Filter Context:** Evaluated cleanly at any grain; avoids line-item average distortion.
- **Expected Interpretation:** Revenue generated per customer checkout ($503.12 overall vs. $183.17 line avg).
- **Edge Cases:** At department grain, represents *department revenue per order containing that department*.

### M11 — Profit Margin %
- **Business Objective:** Measure net profit earned per dollar of realized net sales.
- **DAX Formula:**
```dax
Profit Margin % =
DIVIDE( [Total Profit], [Total Sales] )
```
- **Required Tables/Columns:** Depends on `[Total Profit]`, `[Total Sales]`.
- **Filter Context:** Properly weighted (ratio of sums, never average of row-level percentages).
- **Expected Interpretation:** Format as `0.00%`; benchmark against company average (~12.03%).
- **Edge Cases:** Returns `BLANK()` when `[Total Sales]` is zero or blank.

### M12 — Weighted Discount %
- **Business Objective:** Track true revenue-weighted discount intensity.
- **DAX Formula:**
```dax
Weighted Discount % =
DIVIDE( [Total Discount Amount], [Total Gross Sales] )
```
- **Required Tables/Columns:** Depends on `[Total Discount Amount]`, `[Total Gross Sales]`.
- **Filter Context:** Weights high-ticket items proportionally rather than averaging row rates.
- **Expected Interpretation:** Avoids the float-rounded `discount_rate_reported` artifact.
- **Edge Cases:** Returns `BLANK()` if gross sales = 0.

---

## Section 2 — Intermediate DAX: Filter Context & Iterators (M13–M24)

### M13 — Line-Item Average Sales (Diagnostic)
- **Business Objective:** Show per-line-item ticket size strictly for grain diagnostics vs. AOV.
- **DAX Formula:**
```dax
Line-Item Avg Sales =
DIVIDE( [Total Sales], [Total Line Items] )
```
- **Required Tables/Columns:** `[Total Sales]`, `[Total Line Items]`.
- **Filter Context:** Line-item grain.
- **Expected Interpretation:** Always ≤ `[Average Order Value]`.
- **Edge Cases:** Do not label this "AOV" on executive dashboards.

### M14 — Basket Size (Lines per Order)
- **Business Objective:** Monitor average distinct line items per order over time.
- **DAX Formula:**
```dax
Lines per Order =
DIVIDE( [Total Line Items], [Total Orders] )
```
- **Required Tables/Columns:** `[Total Line Items]`, `[Total Orders]`.
- **Filter Context:** Reveals the Oct 2017 shift from ~3.0 to 1.0 lines/order.
- **Expected Interpretation:** Crucial context whenever interpreting AOV drops.
- **Edge Cases:** Always ≥ 1.00 whenever valid orders exist.

### M15 — Gross Sales Calculated via SUMX
- **Business Objective:** Demonstrate row-by-row iterator matching catalog list price × quantity.
- **DAX Formula:**
```dax
Catalog Gross Sales SUMX =
SUMX(
    FILTER( fact_sales, fact_sales[is_valid_order] = 1 ),
    fact_sales[quantity] * RELATED( dim_product[list_unit_price] )
)
```
- **Required Tables/Columns:** `fact_sales[quantity]`, `fact_sales[is_valid_order]`, `dim_product[list_unit_price]`.
- **Filter Context:** Uses `RELATED()` over many-to-one relationship `fact_sales -> dim_product`.
- **Expected Interpretation:** Cross-checks stored `gross_sales` against master catalog price.
- **Edge Cases:** Diverges only if historical prices ever change without SCD Type 2 tracking.

### M16 — Excluded Revenue (Canceled & Fraud)
- **Business Objective:** Quantify uncollected revenue excluded from valid KPIs.
- **DAX Formula:**
```dax
Excluded Revenue =
CALCULATE(
    SUM( fact_sales[net_sales] ),
    REMOVEFILTERS( dim_shipping[is_valid_order] ),
    fact_sales[is_valid_order] = 0
)
```
- **Required Tables/Columns:** `fact_sales[net_sales]`, `fact_sales[is_valid_order]`, `dim_shipping[is_valid_order]`.
- **Filter Context:** `REMOVEFILTERS` overrides any active `is_valid_order = 1` report filter.
- **Expected Interpretation:** Combine with `Total Sales` to audit gross recorded value.
- **Edge Cases:** If a slicer filters specifically to `COMPLETE`, this still evaluates `is_valid_order = 0` unless `order_status` is also cleared.

### M17 — Excluded Revenue Rate %
- **Business Objective:** Measure share of recorded revenue lost to cancellations or fraud.
- **DAX Formula:**
```dax
Excluded Revenue Rate % =
VAR AllRecorded =
    CALCULATE(
        SUM( fact_sales[net_sales] ),
        ALL( fact_sales[is_valid_order] ),
        REMOVEFILTERS( dim_shipping[order_status], dim_shipping[is_valid_order] )
    )
RETURN
    DIVIDE( [Excluded Revenue], AllRecorded )
```
- **Required Tables/Columns:** `fact_sales[net_sales]`, `fact_sales[is_valid_order]`, `dim_shipping`.
- **Filter Context:** Preserves market/region/date slicers while resetting order status validity.
- **Expected Interpretation:** High rates in a market signal fraud-control or fulfillment issues.
- **Edge Cases:** Returns `BLANK()` when no orders exist in the filtered slice.

### M18 — Loss-Making Line Items Count
- **Business Objective:** Count valid line items producing negative profit.
- **DAX Formula:**
```dax
Loss-Making Line Items =
CALCULATE(
    COUNTROWS( fact_sales ),
    fact_sales[is_valid_order] = 1,
    fact_sales[profit] < 0
)
```
- **Required Tables/Columns:** `fact_sales[is_valid_order]`, `fact_sales[profit]`.
- **Filter Context:** Respects all active dimension slicers.
- **Expected Interpretation:** Monitors discount/pricing leakage volume.
- **Edge Cases:** Break-even items (`profit = 0`) are excluded.

### M19 — Loss-Making Line Item Rate %
- **Business Objective:** Percentage of valid transactions generating negative profit.
- **DAX Formula:**
```dax
Loss Item Rate % =
DIVIDE( [Loss-Making Line Items], [Total Line Items] )
```
- **Required Tables/Columns:** `[Loss-Making Line Items]`, `[Total Line Items]`.
- **Filter Context:** Ideal for heatmaps by department × discount band.
- **Expected Interpretation:** Benchmark against overall ~18.7% rate.
- **Edge Cases:** Returns `BLANK()` on empty slices.

### M20 — Sales by Ship Date (Role-Playing Date)
- **Business Objective:** Report recognized net sales based on shipment date instead of order date.
- **DAX Formula:**
```dax
Sales by Ship Date =
CALCULATE(
    [Total Sales],
    USERELATIONSHIP( fact_sales[ship_date_key], dim_date[date_key] )
)
```
- **Required Tables/Columns:** `fact_sales[ship_date_key]`, `dim_date[date_key]`.
- **Filter Context:** Activates the inactive `ship_date_key` relationship for this measure only.
- **Expected Interpretation:** Reconciles order-booking revenue against fulfillment-period revenue.
- **Edge Cases:** Extends into early Feb 2018 for late-Jan 2018 orders.

### M21 — Late Delivery Risk Rate %
- **Business Objective:** Track share of valid line items carrying late-delivery risk.
- **DAX Formula:**
```dax
Late Delivery Risk % =
DIVIDE(
    CALCULATE(
        SUM( fact_sales[late_delivery_risk] ),
        fact_sales[is_valid_order] = 1
    ),
    [Total Line Items]
)
```
- **Required Tables/Columns:** `fact_sales[late_delivery_risk]`, `fact_sales[is_valid_order]`.
- **Filter Context:** Slices cleanly by `dim_shipping[ship_mode]` and `dim_location[market]`.
- **Expected Interpretation:** Highlights SLA reliability bottlenecks (e.g., First Class).
- **Edge Cases:** Verify `late_delivery_risk` is strictly binary `{0, 1}` in ETL validation.

### M22 — Average Shipping Delay (Days)
- **Business Objective:** Measure actual minus scheduled shipping days across valid line items.
- **DAX Formula:**
```dax
Avg Shipping Delay (Days) =
CALCULATE(
    AVERAGE( fact_sales[shipping_delay_days] ),
    fact_sales[is_valid_order] = 1
)
```
- **Required Tables/Columns:** `fact_sales[shipping_delay_days]`, `fact_sales[is_valid_order]`.
- **Filter Context:** Positive = late; negative = shipped ahead of schedule.
- **Expected Interpretation:** Directly quantifies SLA miss magnitude in calendar days.
- **Edge Cases:** For order-weighted (not line-weighted) SLA, iterate `VALUES(fact_sales[order_id])`.

### M23 — Revenue Share % (ALLSELECTED)
- **Business Objective:** Calculate dynamic % share of visible total under user slicer selections.
- **DAX Formula:**
```dax
Revenue Share % (Selected) =
VAR VisibleTotal =
    CALCULATE(
        [Total Sales],
        ALLSELECTED( dim_product ),
        ALLSELECTED( dim_location )
    )
RETURN
    DIVIDE( [Total Sales], VisibleTotal )
```
- **Required Tables/Columns:** `[Total Sales]`, `dim_product`, `dim_location`.
- **Filter Context:** Denominator adapts dynamically to report slicers (`ALLSELECTED`), unlike `ALL`.
- **Expected Interpretation:** Sums to 100% across visible rows in a table or stacked bar.
- **Edge Cases:** Tailor `ALLSELECTED(...)` to the exact column/table displayed on the visual axis.

### M24 — Consumer Segment Share % (ALL)
- **Business Objective:** Fixed share of total global revenue ignoring category/region filters where desired.
- **DAX Formula:**
```dax
Share of All Valid Sales % =
DIVIDE(
    [Total Sales],
    CALCULATE( [Total Sales], ALL( dim_customer ), ALL( dim_product ), ALL( dim_location ) )
)
```
- **Required Tables/Columns:** `[Total Sales]`, `dim_customer`, `dim_product`, `dim_location`.
- **Filter Context:** Retains Date slicer while removing customer/product/location filters.
- **Expected Interpretation:** Measures global footprint share independent of row grouping.
- **Edge Cases:** Use `ALLSELECTED` instead if you want filtered sub-universes summing to 100%.

---

## Section 3 — Time Intelligence Measures (M25–M36)

> **Prerequisite:** `dim_date` must be marked as a **Date Table** on `dim_date[full_date]` with contiguous daily dates (2015-01-01 to 2018-02-06 — satisfied by `sql/star_schema.sql`).

### M25 — Sales MTD (Month-to-Date)
- **Business Objective:** Track cumulative valid sales from the 1st of the selected month.
- **DAX Formula:**
```dax
Sales MTD =
TOTALMTD( [Total Sales], dim_date[full_date] )
```
- **Required Tables/Columns:** `[Total Sales]`, `dim_date[full_date]`.
- **Filter Context:** Works at daily grain; at monthly grain equals monthly `[Total Sales]`.
- **Expected Interpretation:** Tracks pacing within the current month.
- **Edge Cases:** `dim_date` must contain no gaps.

### M26 — Sales QTD (Quarter-to-Date)
- **Business Objective:** Cumulative valid sales within the current calendar quarter.
- **DAX Formula:**
```dax
Sales QTD =
TOTALQTD( [Total Sales], dim_date[full_date] )
```
- **Required Tables/Columns:** `[Total Sales]`, `dim_date[full_date]`.
- **Filter Context:** Resets every Jan 1, Apr 1, Jul 1, Oct 1.
- **Expected Interpretation:** Tracks quarterly booking pace.
- **Edge Cases:** Partial Q1 2018 stops at 2018-01-31.

### M27 — Sales YTD (Year-to-Date)
- **Business Objective:** Cumulative valid sales from January 1 of the filtered year.
- **DAX Formula:**
```dax
Sales YTD =
TOTALYTD( [Total Sales], dim_date[full_date] )
```
- **Required Tables/Columns:** `[Total Sales]`, `dim_date[full_date]`.
- **Filter Context:** Resets each January 1.
- **Expected Interpretation:** Monitors annual revenue accumulation.
- **Edge Cases:** Compare 2018-01 strictly against Jan 2017 (not full-year 2017).

### M28 — Sales Previous Month (PM)
- **Business Objective:** Retrieve valid sales from the immediately preceding calendar month.
- **DAX Formula:**
```dax
Sales PM =
CALCULATE(
    [Total Sales],
    DATEADD( dim_date[full_date], -1, MONTH )
)
```
- **Required Tables/Columns:** `[Total Sales]`, `dim_date[full_date]`.
- **Filter Context:** Shifts date context back 1 month preserving all non-date slicers.
- **Expected Interpretation:** Denominator for MoM growth.
- **Edge Cases:** Returns `BLANK()` for January 2015.

### M29 — Sales Previous Year (PY)
- **Business Objective:** Retrieve same-period valid sales from one year prior.
- **DAX Formula:**
```dax
Sales PY =
CALCULATE(
    [Total Sales],
    SAMEPERIODLASTYEAR( dim_date[full_date] )
)
```
- **Required Tables/Columns:** `[Total Sales]`, `dim_date[full_date]`.
- **Filter Context:** Exact calendar offset handling leap year 2016 automatically.
- **Expected Interpretation:** Benchmark for seasonal YoY performance.
- **Edge Cases:** Returns `BLANK()` for all of 2015.

### M30 — Sales MoM Growth %
- **Business Objective:** Month-over-month percentage change in valid net sales.
- **DAX Formula:**
```dax
Sales MoM Growth % =
VAR CurrentSales = [Total Sales]
VAR PriorMonth = [Sales PM]
RETURN
    IF( NOT ISBLANK( PriorMonth ), DIVIDE( CurrentSales - PriorMonth, PriorMonth ) )
```
- **Required Tables/Columns:** `[Total Sales]`, `[Sales PM]`.
- **Filter Context:** Designed for month/year visual axes.
- **Expected Interpretation:** Positive indicates sequential expansion; Oct 2017 drops sharply due to basket shift.
- **Edge Cases:** Suppresses misleading `+∞` or `-100%` when prior month is blank.

### M31 — Sales QoQ Growth %
- **Business Objective:** Quarter-over-quarter percentage change in valid net sales.
- **DAX Formula:**
```dax
Sales QoQ Growth % =
VAR PriorQtr =
    CALCULATE(
        [Total Sales],
        DATEADD( dim_date[full_date], -1, QUARTER )
    )
RETURN
    IF( NOT ISBLANK( PriorQtr ), DIVIDE( [Total Sales] - PriorQtr, PriorQtr ) )
```
- **Required Tables/Columns:** `[Total Sales]`, `dim_date[full_date]`.
- **Filter Context:** Intended for quarter-level axes.
- **Expected Interpretation:** Smooths single-month noise; exclude partial `2018-Q1` from comparisons.
- **Edge Cases:** Blank in `2015-Q1`.

### M32 — Sales YoY Growth %
- **Business Objective:** Year-over-year percentage revenue growth vs. same period last year.
- **DAX Formula:**
```dax
Sales YoY Growth % =
VAR PriorYear = [Sales PY]
RETURN
    IF( NOT ISBLANK( PriorYear ), DIVIDE( [Total Sales] - PriorYear, PriorYear ) )
```
- **Required Tables/Columns:** `[Total Sales]`, `[Sales PY]`.
- **Filter Context:** Compare full years (`2016` vs `2015`, `2017` vs `2016`) or same month (`2018-01` vs `2017-01`).
- **Expected Interpretation:** Accounts for annual seasonality cleanly.
- **Edge Cases:** Always flag the Oct 2017 regime shift when interpreting late-2017/Jan-2018 YoY deltas.

### M33 — Profit YoY Growth %
- **Business Objective:** Track whether profit expands or contracts relative to prior year.
- **DAX Formula:**
```dax
Profit YoY Growth % =
VAR PriorProfit =
    CALCULATE(
        [Total Profit],
        SAMEPERIODLASTYEAR( dim_date[full_date] )
    )
RETURN
    IF( NOT ISBLANK( PriorProfit ), DIVIDE( [Total Profit] - PriorProfit, ABS( PriorProfit ) ) )
```
- **Required Tables/Columns:** `[Total Profit]`, `dim_date[full_date]`.
- **Filter Context:** Uses `ABS(PriorProfit)` in denominator so sign changes remain interpretable.
- **Expected Interpretation:** Positive means profit improved over last year.
- **Edge Cases:** Verify sign carefully if a department flipped from loss to profit.

### M34 — Cumulative Running Total Sales
- **Business Objective:** Compute inception-to-date running revenue across the visible timeline.
- **DAX Formula:**
```dax
Running Total Sales =
VAR MaxVisibleDate = MAX( dim_date[full_date] )
RETURN
    CALCULATE(
        [Total Sales],
        FILTER(
            ALLSELECTED( dim_date[full_date] ),
            dim_date[full_date] <= MaxVisibleDate
        )
    )
```
- **Required Tables/Columns:** `[Total Sales]`, `dim_date[full_date]`.
- **Filter Context:** `ALLSELECTED` respects outer date slicer bounds while accumulating forward.
- **Expected Interpretation:** Monotonically non-decreasing cumulative revenue curve.
- **Edge Cases:** Do not confuse with `TOTALYTD` (which resets every year).

### M35 — Rolling 3-Month Sales Average
- **Business Objective:** Smooth monthly volatility using a trailing 3-month window.
- **DAX Formula:**
```dax
Rolling 3M Sales Avg =
VAR LastDateInContext = MAX( dim_date[full_date] )
VAR WindowDates =
    DATESINPERIOD( dim_date[full_date], LastDateInContext, -3, MONTH )
RETURN
    AVERAGEX(
        VALUES( dim_date[year_month_label] ),
        CALCULATE( [Total Sales], WindowDates )
    )
```
- **Required Tables/Columns:** `[Total Sales]`, `dim_date[full_date]`, `dim_date[year_month_label]`.
- **Filter Context:** Safer alternative using `SUMX / DISTINCTCOUNT` when exact monthly average is desired:
```dax
Rolling 3M Monthly Avg =
VAR Window3M = DATESINPERIOD( dim_date[full_date], MAX( dim_date[full_date] ), -3, MONTH )
VAR WindowSales = CALCULATE( [Total Sales], Window3M )
VAR WindowMonths = CALCULATE( DISTINCTCOUNT( dim_date[year_month_label] ), Window3M, fact_sales[is_valid_order] = 1 )
RETURN
    DIVIDE( WindowSales, WindowMonths )
```
- **Expected Interpretation:** Use the second formula (`Rolling 3M Monthly Avg`) on month-axis charts to avoid averaging the window scalar repeatedly.
- **Edge Cases:** Early months (Jan–Feb 2015) average over 1–2 available months.

### M36 — Rolling 12-Month Sales (TTM)
- **Business Objective:** Trailing twelve-month (TTM) valid revenue eliminating seasonality.
- **DAX Formula:**
```dax
Sales TTM =
CALCULATE(
    [Total Sales],
    DATESINPERIOD( dim_date[full_date], MAX( dim_date[full_date] ), -12, MONTH )
)
```
- **Required Tables/Columns:** `[Total Sales]`, `dim_date[full_date]`.
- **Filter Context:** Displays true annualized run-rate at every month-end starting Dec 2015.
- **Expected Interpretation:** Guard visual start to `>= 2015-12` so partial-year windows aren't misread.
- **Edge Cases:** Sensitive to the Oct 2017 basket regime shift.

---

## Section 4 — Advanced Business, Ranking, Pareto & Retention DAX (M37–M52)

### M37 — Product Revenue Rank
- **Business Objective:** Rank products dynamically by valid net sales within active slicers.
- **DAX Formula:**
```dax
Product Revenue Rank =
IF(
    HASONEVALUE( dim_product[product_id] ),
    RANKX( ALLSELECTED( dim_product ), [Total Sales], , DESC, DENSE )
)
```
- **Required Tables/Columns:** `dim_product[product_id]`, `[Total Sales]`.
- **Filter Context:** Returns `BLANK()` on total rows via `HASONEVALUE`.
- **Expected Interpretation:** `1` = top-selling SKU within current filter context.
- **Edge Cases:** Ties receive identical rank under `DENSE`.

### M38 — Category Revenue Rank (Within Department)
- **Business Objective:** Rank categories inside their parent department (respecting `category_id`!).
- **DAX Formula:**
```dax
Category Rank in Dept =
IF(
    HASONEVALUE( dim_product[category_id] ),
    RANKX(
        ALLEXCEPT( dim_product, dim_product[department_id] ),
        [Total Sales],
        ,
        DESC,
        DENSE
    )
)
```
- **Required Tables/Columns:** `dim_product[category_id]`, `dim_product[department_id]`, `[Total Sales]`.
- **Filter Context:** Keys by `category_id` so Footwear/Electronics (13) and Outdoors/Electronics (37) never collide.
- **Expected Interpretation:** Identifies #1–#N category per department.
- **Edge Cases:** Always group visuals by `category_full_label` or `category_id`.

### M39 — Top 10 Products Sales
- **Business Objective:** Total revenue contributed strictly by the Top 10 products in context.
- **DAX Formula:**
```dax
Top 10 Products Sales =
CALCULATE(
    [Total Sales],
    KEEPFILTERS(
        TOPN( 10, ALLSELECTED( dim_product[product_id] ), [Total Sales], DESC )
    )
)
```
- **Required Tables/Columns:** `dim_product[product_id]`, `[Total Sales]`.
- **Filter Context:** `KEEPFILTERS` intersects Top 10 with row-level product context cleanly.
- **Expected Interpretation:** Shows concentration of flagship SKUs vs. total revenue.
- **Edge Cases:** Replace `10` with a What-If parameter `[Top N Value]` for dynamic slicing.

### M40 — Top N Product Filter Flag
- **Business Objective:** Boolean flag to filter matrix/table visuals to Top 10 products.
- **DAX Formula:**
```dax
Is Top 10 Product =
IF( [Product Revenue Rank] <= 10 && NOT ISBLANK( [Product Revenue Rank] ), 1, 0 )
```
- **Required Tables/Columns:** `[Product Revenue Rank]`.
- **Filter Context:** Apply as a visual-level filter `= 1`.
- **Expected Interpretation:** Clean dynamic Top-N display without altering grand-total semantics.
- **Edge Cases:** Ties at rank 10 may display 11 rows.

### M41 — Product Cumulative Revenue (Pareto)
- **Business Objective:** Running cumulative revenue of products ordered from highest to lowest sales.
- **DAX Formula:**
```dax
Product Pareto Cum Sales =
VAR CurrentSales = [Total Sales]
RETURN
    CALCULATE(
        [Total Sales],
        FILTER(
            ALLSELECTED( dim_product ),
            [Total Sales] >= CurrentSales
        )
    )
```
- **Required Tables/Columns:** `dim_product`, `[Total Sales]`.
- **Filter Context:** Sorts conceptually by descending `[Total Sales]` across visible products.
- **Expected Interpretation:** Forms the numerator of the Pareto 80/20 curve.
- **Edge Cases:** Exact ties in `[Total Sales]` jump simultaneously (rare with decimal revenue).

### M42 — Product Pareto Cumulative %
- **Business Objective:** Cumulative revenue % for Pareto 80/20 classification.
- **DAX Formula:**
```dax
Product Pareto Cum % =
VAR AllProdSales = CALCULATE( [Total Sales], ALLSELECTED( dim_product ) )
RETURN
    DIVIDE( [Product Pareto Cum Sales], AllProdSales )
```
- **Required Tables/Columns:** `[Product Pareto Cum Sales]`, `[Total Sales]`, `dim_product`.
- **Filter Context:** Scales from top SKU share up to `100.0%`.
- **Expected Interpretation:** Core SKUs lie at `<= 0.80`; long tail lies above `0.80`.
- **Edge Cases:** Format as `0.0%`.

### M43 — Pareto Classification Label
- **Business Objective:** Label each product as Top 80% Core or Long Tail 20%.
- **DAX Formula:**
```dax
Pareto Class =
IF(
    NOT ISBLANK( [Product Pareto Cum %] ),
    IF( [Product Pareto Cum %] <= 0.80, "Top 80% Core", "Long Tail 20%" )
)
```
- **Required Tables/Columns:** `[Product Pareto Cum %]`.
- **Filter Context:** Row-level visual classification.
- **Expected Interpretation:** Guides inventory prioritization and rationalization.
- **Edge Cases:** Boundary SKU crossing 80% flips into Long Tail; inspect cumulatively if needed.

### M44 — Repeat Customers Count
- **Business Objective:** Count customers who placed 2 or more distinct valid orders in context.
- **DAX Formula:**
```dax
Repeat Customers =
COUNTROWS(
    FILTER(
        VALUES( fact_sales[customer_key] ),
        CALCULATE( DISTINCTCOUNT( fact_sales[order_id] ), fact_sales[is_valid_order] = 1 ) >= 2
    )
)
```
- **Required Tables/Columns:** `fact_sales[customer_key]`, `fact_sales[order_id]`, `fact_sales[is_valid_order]`.
- **Filter Context:** Evaluates order count inside the active time/region slicer.
- **Expected Interpretation:** Core customer-loyalty volume metric.
- **Edge Cases:** Inside a single month window, repeat count reflects *same-month* repeat buyers only.

### M45 — Repeat Customer Rate %
- **Business Objective:** Percentage of active customers who are repeat purchasers.
- **DAX Formula:**
```dax
Repeat Customer Rate % =
DIVIDE( [Repeat Customers], [Total Customers] )
```
- **Required Tables/Columns:** `[Repeat Customers]`, `[Total Customers]`.
- **Filter Context:** Sensitive to observation window length (overall dataset ≈ 57%).
- **Expected Interpretation:** Higher rates signify stronger customer stickiness.
- **Edge Cases:** Returns `BLANK()` if zero active customers.

### M46 — New Customers (First-Time Buyers)
- **Business Objective:** Count customers whose very first valid order falls inside the current period.
- **DAX Formula:**
```dax
New Customers =
VAR MinDate = MIN( dim_date[full_date] )
VAR MaxDate = MAX( dim_date[full_date] )
RETURN
    COUNTROWS(
        FILTER(
            VALUES( fact_sales[customer_key] ),
            VAR FirstOrderDate =
                CALCULATE(
                    MIN( dim_date[full_date] ),
                    ALL( dim_date ),
                    fact_sales[is_valid_order] = 1
                )
            RETURN
                FirstOrderDate >= MinDate && FirstOrderDate <= MaxDate
        )
    )
```
- **Required Tables/Columns:** `fact_sales[customer_key]`, `fact_sales[is_valid_order]`, `dim_date[full_date]`.
- **Filter Context:** Uses `ALL(dim_date)` to inspect each customer's true lifetime first order.
- **Expected Interpretation:** Note that Jan 2015 counts all buyers as "new" due to left-censoring.
- **Edge Cases:** Left-censoring bias affects early months of any finite transaction dataset.

### M47 — Returning Customers (Period Retention)
- **Business Objective:** Customers buying in the current period who also bought before the period began.
- **DAX Formula:**
```dax
Returning Customers =
VAR PeriodStart = MIN( dim_date[full_date] )
RETURN
    COUNTROWS(
        FILTER(
            VALUES( fact_sales[customer_key] ),
            CALCULATE(
                COUNTROWS( fact_sales ),
                fact_sales[is_valid_order] = 1,
                ALL( dim_date ),
                dim_date[full_date] < PeriodStart
            ) > 0
        )
    )
```
- **Required Tables/Columns:** `fact_sales[customer_key]`, `fact_sales[is_valid_order]`, `dim_date[full_date]`.
- **Filter Context:** Strictly evaluates prior-period activity across entire customer history.
- **Expected Interpretation:** Together `[New Customers] + [Returning Customers] = [Total Customers]`.
- **Edge Cases:** Zero in Jan 2015 by definition.

### M48 — Prior-Year Customer Retention Rate %
- **Business Objective:** Share of prior-year buyers who placed at least one valid order this year.
- **DAX Formula:**
```dax
Annual Retention Rate % =
VAR PriorCust =
    CALCULATETABLE(
        VALUES( fact_sales[customer_key] ),
        SAMEPERIODLASTYEAR( dim_date[full_date] ),
        fact_sales[is_valid_order] = 1
    )
VAR CurrentCust =
    CALCULATETABLE(
        VALUES( fact_sales[customer_key] ),
        fact_sales[is_valid_order] = 1
    )
RETURN
    DIVIDE( COUNTROWS( INTERSECT( PriorCust, CurrentCust ) ), COUNTROWS( PriorCust ) )
```
- **Required Tables/Columns:** `fact_sales[customer_key]`, `fact_sales[is_valid_order]`, `dim_date[full_date]`.
- **Filter Context:** Intended for full calendar-year comparisons (2016 vs 2015, 2017 vs 2016).
- **Expected Interpretation:** Direct measure of annual customer loyalty.
- **Edge Cases:** Returns `BLANK()` for 2015; exclude partial 2018.

### M49 — Customer Recency (Days Since Last Order)
- **Business Objective:** Compute RFM Recency relative to dataset snapshot date (`MAX(full_date) + 1`).
- **DAX Formula:**
```dax
Customer Recency (Days) =
VAR SnapshotDate =
    CALCULATE( MAX( dim_date[full_date] ), ALL( fact_sales ), ALL( dim_date ) ) + 1
VAR LastPurchase =
    CALCULATE( MAX( dim_date[full_date] ), fact_sales[is_valid_order] = 1 )
RETURN
    IF(
        HASONEVALUE( dim_customer[customer_key] ) && NOT ISBLANK( LastPurchase ),
        DATEDIFF( LastPurchase, SnapshotDate, DAY )
    )
```
- **Required Tables/Columns:** `dim_customer[customer_key]`, `dim_date[full_date]`, `fact_sales[is_valid_order]`.
- **Filter Context:** Replace `SnapshotDate` with `MAX(dim_date[full_date])` of the fact table if `dim_date` extends past orders.
- **Expected Interpretation:** Lower values = more recently active customer.
- **Edge Cases:** Blank for customers with zero valid orders.

### M50 — RFM Monetary Value (Customer Lifetime Sales)
- **Business Objective:** Total lifetime valid net sales per customer for RFM `M` scoring.
- **DAX Formula:**
```dax
RFM Monetary LTV =
CALCULATE(
    [Total Sales],
    ALL( dim_date )
)
```
- **Required Tables/Columns:** `[Total Sales]`, `dim_date`.
- **Filter Context:** Ignores date filter to capture full historical spend per customer.
- **Expected Interpretation:** Pair with `RANKX` or `PERCENTILEX.INC` quintiles to assign 1–5 M-scores.
- **Edge Cases:** Keep `dim_customer` context intact at customer grain.

### M51 — RFM Frequency (Customer Lifetime Orders)
- **Business Objective:** Count lifetime distinct valid orders per customer for RFM `F` scoring.
- **DAX Formula:**
```dax
RFM Frequency =
CALCULATE(
    [Total Orders],
    ALL( dim_date )
)
```
- **Required Tables/Columns:** `[Total Orders]`, `dim_date`.
- **Filter Context:** Full-history distinct order count per customer.
- **Expected Interpretation:** High values identify Champions and Loyal Customers.
- **Edge Cases:** Do not sum across customers to avoid double-counting if shared filters apply.

### M52 — Dynamic Outlier Sensitivity (Revenue Excl. IQR Outliers)
- **Business Objective:** Test whether headline sales KPIs are overly dependent on IQR outlier rows.
- **DAX Formula:**
```dax
Sales Excl IQR Outliers =
CALCULATE(
    [Total Sales],
    fact_sales[is_any_iqr_outlier] = 0
)
```
- **Required Tables/Columns:** `[Total Sales]`, `fact_sales[is_any_iqr_outlier]`.
- **Filter Context:** Filters out rows flagged outside 1.5×IQR fences during cleaning without deleting data.
- **Expected Interpretation:** Compare against `[Total Sales]` to evaluate revenue stability.
- **Edge Cases:** Profit margins change substantially if high-loss outlier rows are excluded — always report both.

---

## Calculated Columns vs. Calculated Tables vs. Measures

| Object Type | Evaluation Time | Stored in RAM? | Example in This Model |
| --- | --- | :---: | --- |
| **Measure** | Query time (filter context) | No | All 52 KPI formulas above (`[Total Sales]`, `[Average Order Value]`, etc.) |
| **Calculated Column** | Data refresh (row context) | Yes | Optional `RFM_Segment` bucket on `dim_customer` or `discount_band` (preferred upstream in SQL/Python!) |
| **Calculated Table** | Data refresh | Yes | Standalone `dim_date` generated via `CALENDAR(...)` if not imported from SQL |

> **Best Practice:** Push row-level classification columns (`discount_band`, `is_valid_order`, `category_full_label`, `is_any_iqr_outlier`) upstream into SQL/Python ETL (as done here) to keep the VertiPaq model lean and fast.
