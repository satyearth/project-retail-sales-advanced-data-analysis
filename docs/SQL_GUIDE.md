# SQL guide

Follow the [MySQL setup](DATA_MODEL.md#mysql-setup), then open [analytics.sql](../sql/analytics.sql) in a MySQL 8 client. Select the `retail_sales_analytics` database and run one numbered query at a time. The SQLite checks do not run these 72 MySQL queries.

## Start with an order

1. Run Q01. Each row represents one line. An order can contain several lines.
2. Run Q03 to see which statuses count toward sales. Q24 shows what the filter removes.
3. Run Q43. Divide net sales by distinct orders for $503.12 per order. Averaging the lines gives $183.17. `NULLIF` prevents division by zero.
4. Run Q13. A left join keeps customers without matching valid orders. The null check finds all 391 of them.

## Query map

| Queries | What to try |
| --- | --- |
| Q01–Q10 | Filter rows with `WHERE`, group them and use `HAVING` to filter groups. Check date coverage and discounts. |
| Q11–Q16 | Join tables, find missing matches and group orders by value. Q16 separates two Electronics categories. |
| Q17–Q24 | Compare averages with subqueries. Q19 uses a named intermediate result (a CTE) to compare weekdays and weekends. Check payments, dates and excluded orders. |
| Q25–Q32 | Rank products, calculate moving averages and use `LAG` to compare periods. |
| Q33–Q42 | Measure purchase gaps, group buyers by value and track basket size, daily sales and cumulative totals. |
| Q43–Q52 | Compare full years, departments, categories, customers, products and destinations. |
| Q53–Q56 | Compare margins across discount bands and delivery risk across services. |
| Q57–Q61 | Find the 80% sales threshold, group buyers by purchase history and track returns by first purchase month. |
| Q62–Q63 | Check product pairs before October 2017 and monthly patterns for 2015–2017. |
| Q64–Q72 | Review exclusions, losses, unit prices, retention, mixed baskets, outliers and quarterly profit. |

The [database model](DATA_MODEL.md) explains staging, normalized tables and the star schema. Use [validation.sql](../sql/validation.sql) to check keys and totals against the [recorded results](VERIFICATION.md).
