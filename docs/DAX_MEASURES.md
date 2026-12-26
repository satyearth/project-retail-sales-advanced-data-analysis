# DAX measures

All 52 formulas are unexecuted reference measures. They use the [star schema](../sql/star_schema.sql) and [Power BI relationships](POWER_BI_GUIDE.md). No Power BI report is included.

Each fact row represents one order line. Valid sales exclude canceled orders and suspected fraud flags. Measures respond to the current filters unless they explicitly change them. `DIVIDE` returns blank for a zero or missing denominator. Distinct counts can overlap across groups.

## Sales, profit and volume

### M01 · Total Gross Sales
Adds sales before discounts. Compare with net sales to see the value of discounts.
```dax
Total Gross Sales = CALCULATE(SUM(fact_sales[gross_sales]), fact_sales[is_valid_order] = 1)
```

### M02 · Total Discount Amount
Sums recorded discounts. Check a department’s discounts against gross sales. Source rounding can leave a small difference.
```dax
Total Discount Amount = CALCULATE(SUM(fact_sales[discount_amount]), fact_sales[is_valid_order] = 1)
```

### M03 · Total Sales
Adds sales after discounts. Use for monthly revenue by market.
```dax
Total Sales = CALCULATE(SUM(fact_sales[net_sales]), fact_sales[is_valid_order] = 1)
```

### M04 · Total Profit
Sums gains and losses. Identify departments with negative profit.
```dax
Total Profit = CALCULATE(SUM(fact_sales[profit]), fact_sales[is_valid_order] = 1)
```

### M05 · Total Quantity
Counts units sold. Compare units with revenue when the product mix changes.
```dax
Total Quantity = CALCULATE(SUM(fact_sales[quantity]), fact_sales[is_valid_order] = 1)
```

### M06 · Total Orders
Counts each order once. Use for checkout volume. Department counts can overlap.
```dax
Total Orders = CALCULATE(DISTINCTCOUNT(fact_sales[order_id]), fact_sales[is_valid_order] = 1)
```

### M07 · Total Line Items
Counts valid lines. Use as the denominator for line-level rates.
```dax
Total Line Items = CALCULATE(COUNTROWS(fact_sales), fact_sales[is_valid_order] = 1)
```

### M08 · Total Customers
Counts distinct buyers with valid orders. Compare customer reach across markets without adding overlapping counts.
```dax
Total Customers = CALCULATE(DISTINCTCOUNT(fact_sales[customer_key]), fact_sales[is_valid_order] = 1)
```

### M09 · Total Products
Counts products sold. Compare the active range with the 118-product catalog.
```dax
Total Products = CALCULATE(DISTINCTCOUNT(fact_sales[product_key]), fact_sales[is_valid_order] = 1)
```

### M10 · Average Order Value
Divides sales by distinct orders. Compare basket values across markets. A department filter counts only that department’s sales per qualifying order.
```dax
Average Order Value = DIVIDE([Total Sales], [Total Orders])
```

### M11 · Profit Margin %
Divides total profit by net sales. Compare departmental margins with the overall 12.03%.
```dax
Profit Margin % = DIVIDE([Total Profit], [Total Sales])
```

### M12 · Weighted Discount %
Divides discounts by gross sales. Compare discount levels while giving larger sales more weight.
```dax
Weighted Discount % = DIVIDE([Total Discount Amount], [Total Gross Sales])
```

## Order size, exclusions and shipping

### M13 · Line-Item Avg Sales
Averages sales per line. Compare $183.17 per line with $503.12 per order.
```dax
Line-Item Avg Sales = DIVIDE([Total Sales], [Total Line Items])
```

### M14 · Lines per Order
Counts lines per order on average. Track the October 2017 change in basket size.
```dax
Lines per Order = DIVIDE([Total Line Items], [Total Orders])
```

### M15 · Catalog Gross Sales SUMX
Multiplies units by the related catalog price on each valid line. Check M01 where list prices are stable.
```dax
Catalog Gross Sales SUMX = SUMX(
    FILTER(fact_sales, fact_sales[is_valid_order] = 1),
    fact_sales[quantity] * RELATED(dim_product[list_unit_price])
)
```

### M16 · Excluded Revenue
Totals sales on canceled orders and orders flagged for suspected fraud. Audit exclusions by market. An order status filter can still hide excluded rows.
```dax
Excluded Revenue = CALCULATE(
    SUM(fact_sales[net_sales]),
    REMOVEFILTERS(dim_shipping[is_valid_order]),
    fact_sales[is_valid_order] = 0
)
```

### M17 · Excluded Revenue Rate %
Divides exclusions by recorded sales. Compare markets. Only the denominator clears the order status filter.
```dax
Excluded Revenue Rate % =
VAR AllRecorded = CALCULATE(
    SUM(fact_sales[net_sales]),
    ALL(fact_sales[is_valid_order]),
    REMOVEFILTERS(dim_shipping[order_status], dim_shipping[is_valid_order])
)
RETURN DIVIDE([Excluded Revenue], AllRecorded)
```

### M18 · Loss-Making Line Items
Counts valid lines with negative profit. Find products with frequent losses.
```dax
Loss-Making Line Items = CALCULATE(COUNTROWS(fact_sales), fact_sales[is_valid_order] = 1, fact_sales[profit] < 0)
```

### M19 · Loss Item Rate %
Measures the share of valid lines losing money. Compare discount bands against the 18.69% overall rate.
```dax
Loss Item Rate % = DIVIDE([Loss-Making Line Items], [Total Line Items])
```

### M20 · Sales by Ship Date
Switches to the ship date relationship. Compare booking and shipping months, including February 2018 shipments.
```dax
Sales by Ship Date = CALCULATE([Total Sales], USERELATIONSHIP(fact_sales[ship_date_key], dim_date[date_key]))
```

### M21 · Late Delivery Risk %
Measures the share of lines flagged for late delivery. Compare services within a market.
```dax
Late Delivery Risk % = DIVIDE(
    CALCULATE(SUM(fact_sales[late_delivery_risk]), fact_sales[is_valid_order] = 1),
    [Total Line Items]
)
```

### M22 · Avg Shipping Delay (Days)
Averages actual minus scheduled days across lines. Check which services run late. Negative values mean early shipping.
```dax
Avg Shipping Delay (Days) = CALCULATE(AVERAGE(fact_sales[shipping_delay_days]), fact_sales[is_valid_order] = 1)
```

### M23 · Revenue Share % (Selected)
Divides sales by the selected product and location total. Use for shares within a filtered chart.
```dax
Revenue Share % (Selected) =
VAR VisibleTotal = CALCULATE([Total Sales], ALLSELECTED(dim_product), ALLSELECTED(dim_location))
RETURN DIVIDE([Total Sales], VisibleTotal)
```

### M24 · Share of All Valid Sales %
Removes customer, product and location filters from the denominator. Compare a segment with all sales for the same dates and shipping filters.
```dax
Share of All Valid Sales % = DIVIDE(
    [Total Sales],
    CALCULATE([Total Sales], ALL(dim_customer), ALL(dim_product), ALL(dim_location))
)
```

## Dates and growth

Mark `dim_date[full_date]` as the daily calendar. Prior-period comparisons need matching dates. Orders end in January 2018, so exclude 2018 from full-year comparisons.

### M25 · Sales MTD
Adds sales since the month began. Track daily progress against a monthly goal.
```dax
Sales MTD = TOTALMTD([Total Sales], dim_date[full_date])
```

### M26 · Sales QTD
Adds sales since the quarter began. Compare progress at the same point in each quarter.
```dax
Sales QTD = TOTALQTD([Total Sales], dim_date[full_date])
```

### M27 · Sales YTD
Adds sales since January 1. Compare January 2018 with January 2017.
```dax
Sales YTD = TOTALYTD([Total Sales], dim_date[full_date])
```

### M28 · Sales PM
Shifts the selected dates back one month. Use as the baseline for monthly growth.
```dax
Sales PM = CALCULATE([Total Sales], DATEADD(dim_date[full_date], -1, MONTH))
```

### M29 · Sales PY
Returns sales for the same dates a year earlier. Compare seasonal peaks.
```dax
Sales PY = CALCULATE([Total Sales], SAMEPERIODLASTYEAR(dim_date[full_date]))
```

### M30 · Sales MoM Growth %
Measures change from the previous month. Look for sudden drops in monthly sales.
```dax
Sales MoM Growth % =
VAR CurrentSales = [Total Sales]
VAR PriorMonth = [Sales PM]
RETURN IF(NOT ISBLANK(PriorMonth), DIVIDE(CurrentSales - PriorMonth, PriorMonth))
```

### M31 · Sales QoQ Growth %
Measures change from the previous quarter. Compare complete quarters through 2017.
```dax
Sales QoQ Growth % =
VAR PriorQtr = CALCULATE([Total Sales], DATEADD(dim_date[full_date], -1, QUARTER))
RETURN IF(NOT ISBLANK(PriorQtr), DIVIDE([Total Sales] - PriorQtr, PriorQtr))
```

### M32 · Sales YoY Growth %
Measures change from the same period last year. Compare matched months across years.
```dax
Sales YoY Growth % =
VAR PriorYear = [Sales PY]
RETURN IF(NOT ISBLANK(PriorYear), DIVIDE([Total Sales] - PriorYear, PriorYear))
```

### M33 · Profit YoY Growth %
Scales the profit change by the absolute prior profit. Check which departments moved from loss to profit.
```dax
Profit YoY Growth % =
VAR PriorProfit = CALCULATE([Total Profit], SAMEPERIODLASTYEAR(dim_date[full_date]))
RETURN IF(NOT ISBLANK(PriorProfit), DIVIDE([Total Profit] - PriorProfit, ABS(PriorProfit)))
```

### M34 · Running Total Sales
Accumulates sales through each visible date. Plot daily totals within a date selection. Other calendar filters still apply.
```dax
Running Total Sales =
VAR MaxVisibleDate = MAX(dim_date[full_date])
RETURN CALCULATE(
    [Total Sales],
    FILTER(ALLSELECTED(dim_date[full_date]), dim_date[full_date] <= MaxVisibleDate)
)
```

### M35 · Rolling 3M Sales Avg
Averages a three-month calculation over visible month labels. Check the trend against the alternative below. A monthly axis can repeat the window total.
```dax
Rolling 3M Sales Avg =
VAR LastDateInContext = MAX(dim_date[full_date])
VAR WindowDates = DATESINPERIOD(dim_date[full_date], LastDateInContext, -3, MONTH)
RETURN AVERAGEX(VALUES(dim_date[year_month_label]), CALCULATE([Total Sales], WindowDates))
```

For month-end charts, divide window sales by the number of calendar months covered. Early windows contain fewer than three months. Months without sales can still count.
```dax
Rolling 3M Monthly Avg =
VAR Window3M = DATESINPERIOD(dim_date[full_date], MAX(dim_date[full_date]), -3, MONTH)
VAR WindowSales = CALCULATE([Total Sales], Window3M)
VAR WindowMonths = CALCULATE(
    DISTINCTCOUNT(dim_date[year_month_label]), Window3M, fact_sales[is_valid_order] = 1
)
RETURN DIVIDE(WindowSales, WindowMonths)
```

### M36 · Sales TTM
Adds sales over the trailing 12 months. Use December 2015 as the first complete month-end window.
```dax
Sales TTM = CALCULATE(
    [Total Sales],
    DATESINPERIOD(dim_date[full_date], MAX(dim_date[full_date]), -12, MONTH)
)
```

## Ranking and revenue concentration

### M37 · Product Revenue Rank
Ranks selected products by sales. Use one product ID per row to find bestsellers. Ties share a rank.
```dax
Product Revenue Rank = IF(
    HASONEVALUE(dim_product[product_id]),
    RANKX(ALLSELECTED(dim_product), [Total Sales], , DESC, DENSE)
)
```

### M38 · Category Rank in Dept
Attempts to rank categories within a department. Check against category totals before use. The iterator visits product rows and can mix levels.
```dax
Category Rank in Dept = IF(
    HASONEVALUE(dim_product[category_id]),
    RANKX(ALLEXCEPT(dim_product, dim_product[department_id]), [Total Sales], , DESC, DENSE)
)
```

### M39 · Top 10 Products Sales
Totals leading product sales. Compare with M03 to measure concentration. Ties at the cutoff can include extra products.
```dax
Top 10 Products Sales = CALCULATE(
    [Total Sales],
    KEEPFILTERS(TOPN(10, ALLSELECTED(dim_product[product_id]), [Total Sales], DESC))
)
```

### M40 · Is Top 10 Product
Flags ranks 1–10. Filter a product chart to 1 and allow for tied ranks.
```dax
Is Top 10 Product = IF([Product Revenue Rank] <= 10 && NOT ISBLANK([Product Revenue Rank]), 1, 0)
```

### M41 · Product Pareto Cum Sales
Adds sales of selected products earning at least as much as the current product. Sort by descending sales for a cumulative chart.
```dax
Product Pareto Cum Sales =
VAR CurrentSales = [Total Sales]
RETURN CALCULATE(
    [Total Sales],
    FILTER(ALLSELECTED(dim_product), [Total Sales] >= CurrentSales)
)
```

### M42 · Product Pareto Cum %
Divides cumulative sales by selected product sales. Find where the curve reaches 80%.
```dax
Product Pareto Cum % =
VAR AllProdSales = CALCULATE([Total Sales], ALLSELECTED(dim_product))
RETURN DIVIDE([Product Pareto Cum Sales], AllProdSales)
```

### M43 · Pareto Class
Labels products by cumulative share. Check the inventory shortlist carefully. The product that takes the share above 80% falls in the tail.
```dax
Pareto Class = IF(
    NOT ISBLANK([Product Pareto Cum %]),
    IF([Product Pareto Cum %] <= 0.80, "Top 80% Core", "Long Tail 20%")
)
```

## Customers and sensitivity checks

### M44 · Repeat Customers
Counts buyers with at least two valid orders in the selection. Use a month filter to study same-month repeats.
```dax
Repeat Customers = COUNTROWS(
    FILTER(
        VALUES(fact_sales[customer_key]),
        CALCULATE(DISTINCTCOUNT(fact_sales[order_id]), fact_sales[is_valid_order] = 1) >= 2
    )
)
```

### M45 · Repeat Customer Rate %
Divides repeat buyers by active buyers. Compare periods of equal length.
```dax
Repeat Customer Rate % = DIVIDE([Repeat Customers], [Total Customers])
```

### M46 · New Customers
Aims to count first purchases in the period. Check acquisition cohorts against order dates. With one-way filters, the calendar minimum can be the same for every buyer.
```dax
New Customers =
VAR MinDate = MIN(dim_date[full_date])
VAR MaxDate = MAX(dim_date[full_date])
RETURN COUNTROWS(
    FILTER(
        VALUES(fact_sales[customer_key]),
        VAR FirstOrderDate = CALCULATE(MIN(dim_date[full_date]), ALL(dim_date), fact_sales[is_valid_order] = 1)
        RETURN FirstOrderDate >= MinDate && FirstOrderDate <= MaxDate
    )
)
```

### M47 · Returning Customers
Counts visible buyers with an earlier valid order. For a returning-buyer report, also filter current orders to valid ones.
```dax
Returning Customers =
VAR PeriodStart = MIN(dim_date[full_date])
RETURN COUNTROWS(
    FILTER(
        VALUES(fact_sales[customer_key]),
        CALCULATE(
            COUNTROWS(fact_sales),
            fact_sales[is_valid_order] = 1,
            ALL(dim_date),
            dim_date[full_date] < PeriodStart
        ) > 0
    )
)
```

### M48 · Annual Retention Rate %
Divides buyers active in both periods by prior-year buyers. Compare 2016 and 2017 retention using full years.
```dax
Annual Retention Rate % =
VAR PriorCust = CALCULATETABLE(
    VALUES(fact_sales[customer_key]),
    SAMEPERIODLASTYEAR(dim_date[full_date]),
    fact_sales[is_valid_order] = 1
)
VAR CurrentCust = CALCULATETABLE(VALUES(fact_sales[customer_key]), fact_sales[is_valid_order] = 1)
RETURN DIVIDE(COUNTROWS(INTERSECT(PriorCust, CurrentCust)), COUNTROWS(PriorCust))
```

### M49 · Customer Recency (Days)
Estimates days since a buyer’s last order. Verify recency against order dates. One-way filters can return the calendar maximum for every buyer, and the calendar includes February shipments.
```dax
Customer Recency (Days) =
VAR SnapshotDate = CALCULATE(MAX(dim_date[full_date]), ALL(fact_sales), ALL(dim_date)) + 1
VAR LastPurchase = CALCULATE(MAX(dim_date[full_date]), fact_sales[is_valid_order] = 1)
RETURN IF(
    HASONEVALUE(dim_customer[customer_key]) && NOT ISBLANK(LastPurchase),
    DATEDIFF(LastPurchase, SnapshotDate, DAY)
)
```

### M50 · RFM Monetary LTV
Sums valid sales across dates. Score each buyer by historical spend. Other filters remain active.
```dax
RFM Monetary LTV = CALCULATE([Total Sales], ALL(dim_date))
```

### M51 · RFM Frequency
Counts distinct valid orders across dates. Score each buyer by purchase frequency.
```dax
RFM Frequency = CALCULATE([Total Orders], ALL(dim_date))
```

### M52 · Sales Excl IQR Outliers
Excludes lines flagged by the interquartile range rule. Compare with M03 to see how outliers affect sales.
```dax
Sales Excl IQR Outliers = CALCULATE([Total Sales], fact_sales[is_any_iqr_outlier] = 0)
```
