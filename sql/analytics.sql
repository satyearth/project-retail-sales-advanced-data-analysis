-- ============================================================================
-- Retail Sales — Advanced Data Analysis
-- File: sql/analytics.sql
-- Target RDBMS: MySQL 8.0+
-- Schema: Analytical Star Schema (sql/star_schema.sql) + 3NF tables where noted
-- Total Queries: 72 nonredundant analytical queries (Q01–Q72)
--
-- Revenue Integrity Note:
--   - Unless a query explicitly audits order statuses or canceled/fraud leakage,
--     financial KPIs filter to valid orders (is_valid_order = 1, i.e., excluding
--     CANCELED and SUSPECTED_FRAUD).
--   - Average Order Value (AOV) is ALWAYS SUM(net_sales) / COUNT(DISTINCT order_id).
-- ============================================================================

USE retail_sales_analytics;

-- ============================================================================
-- SECTION A: SQL FUNDAMENTALS (Q01–Q10)
-- ============================================================================

-- Q01: Preview sample line-item records to verify star-schema fact grain.
SELECT order_item_id, order_id, order_date_key, customer_key, product_key,
       quantity, gross_sales, discount_amount, net_sales, profit
FROM fact_sales
ORDER BY order_item_id
LIMIT 20;

-- Q02: List distinct global markets and order regions served by the business.
SELECT DISTINCT market, order_region
FROM dim_location
ORDER BY market, order_region;

-- Q03: List all distinct order statuses and whether they count as valid revenue.
SELECT DISTINCT order_status, delivery_status, is_valid_order
FROM dim_shipping
ORDER BY is_valid_order DESC, order_status, delivery_status;

-- Q04: Identify high-value valid line items exceeding $1,000 net sales.
SELECT order_item_id, order_id, product_key, quantity, net_sales, profit
FROM fact_sales
WHERE is_valid_order = 1 AND net_sales >= 1000
ORDER BY net_sales DESC
LIMIT 25;

-- Q05: Count distinct customer segments and customers per segment.
SELECT customer_segment, COUNT(*) AS customer_count
FROM dim_customer
GROUP BY customer_segment
ORDER BY customer_count DESC;

-- Q06: Count products per department and sort largest catalogs first.
SELECT department_name, COUNT(*) AS product_count, ROUND(AVG(list_unit_price), 2) AS avg_list_price
FROM dim_product
GROUP BY department_name
ORDER BY product_count DESC;

-- Q07: Filter to destination countries with at least 1,000 valid line items.
SELECT l.order_country, COUNT(*) AS line_items, ROUND(SUM(f.net_sales), 2) AS net_sales
FROM fact_sales AS f
INNER JOIN dim_location AS l ON f.location_key = l.location_key
WHERE f.is_valid_order = 1
GROUP BY l.order_country
HAVING COUNT(*) >= 1000
ORDER BY net_sales DESC;

-- Q08: Identify products generating negative total profit across valid orders.
SELECT p.product_id, p.product_name, p.category_full_label,
       COUNT(*) AS line_items, ROUND(SUM(f.profit), 2) AS total_profit
FROM fact_sales AS f
INNER JOIN dim_product AS p ON f.product_key = p.product_key
WHERE f.is_valid_order = 1
GROUP BY p.product_id, p.product_name, p.category_full_label
HAVING SUM(f.profit) < 0
ORDER BY total_profit ASC;

-- Q09: Summarize distinct date coverage and full calendar year span.
SELECT MIN(full_date) AS min_date,
       MAX(full_date) AS max_date,
       COUNT(*) AS calendar_days,
       SUM(is_full_calendar_year) AS days_in_full_years
FROM dim_date;

-- Q10: Find line items with maximum discount rate (>= 20%) and their profit impact.
SELECT order_item_id, order_id, gross_sales, discount_pct, net_sales, profit
FROM fact_sales
WHERE is_valid_order = 1 AND discount_pct >= 20.00
ORDER BY profit ASC
LIMIT 30;

-- ============================================================================
-- SECTION B: INTERMEDIATE SQL (Q11–Q24)
-- ============================================================================

-- Q11: Revenue, profit, margin, and AOV by department (INNER JOIN across dims).
SELECT p.department_name,
       COUNT(DISTINCT f.order_id) AS orders,
       SUM(f.quantity) AS units_sold,
       ROUND(SUM(f.net_sales), 2) AS net_sales,
       ROUND(SUM(f.profit), 2) AS profit,
       ROUND(SUM(f.profit) / NULLIF(SUM(f.net_sales), 0) * 100, 2) AS profit_margin_pct,
       ROUND(SUM(f.net_sales) / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS dept_order_value
FROM fact_sales AS f
INNER JOIN dim_product AS p ON f.product_key = p.product_key
WHERE f.is_valid_order = 1
GROUP BY p.department_name
ORDER BY net_sales DESC;

-- Q12: Audit catalog products with zero valid sales (LEFT JOIN anti-pattern check).
SELECT p.product_id, p.product_name, p.department_name, p.category_name,
       COUNT(f.order_item_id) AS valid_line_items
FROM dim_product AS p
LEFT JOIN fact_sales AS f
    ON p.product_key = f.product_key AND f.is_valid_order = 1
GROUP BY p.product_id, p.product_name, p.department_name, p.category_name
HAVING COUNT(f.order_item_id) = 0
ORDER BY p.product_id;

-- Q13: Audit customers who only placed canceled or suspected-fraud orders (LEFT JOIN anti-join).
SELECT c.customer_id, c.customer_code, c.customer_segment
FROM dim_customer AS c
LEFT JOIN fact_sales AS f
    ON c.customer_key = f.customer_key AND f.is_valid_order = 1
WHERE f.order_item_id IS NULL
ORDER BY c.customer_id;

-- Q14: Classify orders into revenue tiers using CASE expressions.
WITH order_totals AS (
    SELECT order_id, SUM(net_sales) AS order_revenue, SUM(profit) AS order_profit
    FROM fact_sales
    WHERE is_valid_order = 1
    GROUP BY order_id
)
SELECT
    CASE
        WHEN order_revenue < 150  THEN 'Tier 1: Micro (<$150)'
        WHEN order_revenue < 400  THEN 'Tier 2: Small ($150-$399)'
        WHEN order_revenue < 800  THEN 'Tier 3: Medium ($400-$799)'
        WHEN order_revenue < 1500 THEN 'Tier 4: Large ($800-$1,499)'
        ELSE 'Tier 5: Enterprise ($1,500+)'
    END AS order_tier,
    COUNT(*) AS orders,
    ROUND(SUM(order_revenue), 2) AS total_revenue,
    ROUND(AVG(order_revenue), 2) AS avg_order_revenue,
    ROUND(SUM(order_profit) / NULLIF(SUM(order_revenue), 0) * 100, 2) AS margin_pct
FROM order_totals
GROUP BY order_tier
ORDER BY MIN(order_revenue);

-- Q15: Evaluate postal-code completeness by global market using COALESCE.
SELECT l.market,
       COUNT(*) AS line_items,
       SUM(CASE WHEN COALESCE(l.order_zipcode, '') = '' THEN 1 ELSE 0 END) AS missing_zip_rows,
       ROUND(AVG(CASE WHEN COALESCE(l.order_zipcode, '') = '' THEN 100.0 ELSE 0.0 END), 2) AS missing_zip_pct
FROM fact_sales AS f
INNER JOIN dim_location AS l ON f.location_key = l.location_key
GROUP BY l.market
ORDER BY missing_zip_pct DESC;

-- Q16: Disambiguate identically named 'Electronics' categories across departments.
SELECT p.department_name, p.category_id, p.category_name, p.category_full_label,
       COUNT(DISTINCT p.product_id) AS sku_count,
       COUNT(*) AS valid_line_items,
       ROUND(SUM(f.net_sales), 2) AS net_sales,
       ROUND(SUM(f.profit), 2) AS profit
FROM fact_sales AS f
INNER JOIN dim_product AS p ON f.product_key = p.product_key
WHERE f.is_valid_order = 1 AND p.category_name = 'Electronics'
GROUP BY p.department_name, p.category_id, p.category_name, p.category_full_label
ORDER BY p.category_id;

-- Q17: Products outperforming the overall average net sales per line item (scalar subquery).
SELECT p.product_id, p.product_name, p.category_full_label,
       ROUND(AVG(f.net_sales), 2) AS avg_line_net_sales
FROM fact_sales AS f
INNER JOIN dim_product AS p ON f.product_key = p.product_key
WHERE f.is_valid_order = 1
GROUP BY p.product_id, p.product_name, p.category_full_label
HAVING AVG(f.net_sales) > (
    SELECT AVG(net_sales) FROM fact_sales WHERE is_valid_order = 1
)
ORDER BY avg_line_net_sales DESC;

-- Q18: Correlated check — orders whose net sales exceed their customer's average order value.
WITH cust_orders AS (
    SELECT customer_key, order_id, SUM(net_sales) AS order_net_sales
    FROM fact_sales
    WHERE is_valid_order = 1
    GROUP BY customer_key, order_id
),
cust_avg AS (
    SELECT customer_key, AVG(order_net_sales) AS avg_order_sales
    FROM cust_orders
    GROUP BY customer_key
)
SELECT COUNT(*) AS above_personal_avg_orders,
       ROUND(AVG(co.order_net_sales - ca.avg_order_sales), 2) AS avg_uplift_usd
FROM cust_orders AS co
INNER JOIN cust_avg AS ca ON co.customer_key = ca.customer_key
WHERE co.order_net_sales > ca.avg_order_sales;

-- Q19: Compare weekend vs weekday valid sales volume and average order value (CTE).
WITH daily_orders AS (
    SELECT d.is_weekend, f.order_id, SUM(f.net_sales) AS order_rev, SUM(f.profit) AS order_prof
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1
    GROUP BY d.is_weekend, f.order_id
)
SELECT CASE WHEN is_weekend = 1 THEN 'Weekend' ELSE 'Weekday' END AS day_type,
       COUNT(*) AS orders,
       ROUND(SUM(order_rev), 2) AS net_sales,
       ROUND(AVG(order_rev), 2) AS aov,
       ROUND(SUM(order_prof) / NULLIF(SUM(order_rev), 0) * 100, 2) AS margin_pct
FROM daily_orders
GROUP BY is_weekend;

-- Q20: Compare customer segment mix across global markets (CTE + conditional pivots).
SELECT l.market,
       ROUND(SUM(CASE WHEN c.customer_segment = 'Consumer'    THEN f.net_sales ELSE 0 END), 2) AS consumer_sales,
       ROUND(SUM(CASE WHEN c.customer_segment = 'Corporate'   THEN f.net_sales ELSE 0 END), 2) AS corporate_sales,
       ROUND(SUM(CASE WHEN c.customer_segment = 'Home Office' THEN f.net_sales ELSE 0 END), 2) AS home_office_sales,
       ROUND(SUM(f.net_sales), 2) AS total_market_sales
FROM fact_sales AS f
INNER JOIN dim_location AS l ON f.location_key = l.location_key
INNER JOIN dim_customer AS c ON f.customer_key = c.customer_key
WHERE f.is_valid_order = 1
GROUP BY l.market
ORDER BY total_market_sales DESC;

-- Q21: Payment method performance and suspected-fraud exposure rate.
SELECT s.payment_type,
       COUNT(DISTINCT f.order_id) AS total_orders,
       COUNT(DISTINCT CASE WHEN s.order_status = 'SUSPECTED_FRAUD' THEN f.order_id END) AS fraud_orders,
       COUNT(DISTINCT CASE WHEN s.order_status = 'CANCELED'        THEN f.order_id END) AS canceled_orders,
       ROUND(COUNT(DISTINCT CASE WHEN s.order_status = 'SUSPECTED_FRAUD' THEN f.order_id END) * 100.0
             / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS fraud_order_pct,
       ROUND(SUM(f.net_sales), 2) AS gross_recorded_net_sales
FROM fact_sales AS f
INNER JOIN dim_shipping AS s ON f.shipping_key = s.shipping_key
GROUP BY s.payment_type
ORDER BY total_orders DESC;

-- Q22: Compare ship_date-based revenue vs order_date-based revenue (role-playing dim_date).
SELECT d_ord.year_num,
       ROUND(SUM(f.net_sales), 2) AS net_sales_by_order_date
FROM fact_sales AS f
INNER JOIN dim_date AS d_ord ON f.order_date_key = d_ord.date_key
WHERE f.is_valid_order = 1
GROUP BY d_ord.year_num
ORDER BY d_ord.year_num;

-- Q23: Operational 3NF join verification — top 10 cities by valid orders via normalized tables.
SELECT l.order_city, l.order_country, COUNT(DISTINCT o.order_id) AS valid_orders,
       ROUND(SUM(oi.net_sales), 2) AS net_sales
FROM order_items AS oi
INNER JOIN orders AS o ON oi.order_id = o.order_id
INNER JOIN locations AS l ON o.location_id = l.location_id
WHERE o.is_valid_order = 1
GROUP BY l.order_city, l.order_country
ORDER BY net_sales DESC
LIMIT 10;

-- Q24: Quantify data impact of excluding canceled and suspected-fraud orders.
SELECT
    CASE WHEN is_valid_order = 1 THEN 'Valid Orders' ELSE 'Excluded (Canceled/Fraud)' END AS status_bucket,
    COUNT(*) AS line_items,
    COUNT(DISTINCT order_id) AS distinct_orders,
    ROUND(SUM(net_sales), 2) AS net_sales,
    ROUND(SUM(profit), 2) AS profit,
    ROUND(SUM(net_sales) / NULLIF((SELECT SUM(net_sales) FROM fact_sales), 0) * 100, 2) AS share_of_total_sales_pct
FROM fact_sales
GROUP BY is_valid_order;

-- ============================================================================
-- SECTION C: ADVANCED SQL — WINDOW FUNCTIONS & TIME PATTERNS (Q25–Q42)
-- ============================================================================

-- Q25: Rank all products by net sales using ROW_NUMBER, RANK, and DENSE_RANK.
WITH prod_sales AS (
    SELECT p.product_id, p.product_name, p.department_name,
           ROUND(SUM(f.net_sales), 2) AS net_sales
    FROM fact_sales AS f
    INNER JOIN dim_product AS p ON f.product_key = p.product_key
    WHERE f.is_valid_order = 1
    GROUP BY p.product_id, p.product_name, p.department_name
)
SELECT product_id, product_name, department_name, net_sales,
       ROW_NUMBER() OVER (ORDER BY net_sales DESC) AS rn,
       RANK()       OVER (ORDER BY net_sales DESC) AS rnk,
       DENSE_RANK() OVER (ORDER BY net_sales DESC) AS dense_rnk
FROM prod_sales
ORDER BY rn
LIMIT 20;

-- Q26: Top 3 products per department by valid net sales (Top-N per group).
WITH dept_prod AS (
    SELECT p.department_name, p.product_id, p.product_name,
           ROUND(SUM(f.net_sales), 2) AS net_sales,
           ROUND(SUM(f.profit), 2) AS profit,
           ROW_NUMBER() OVER (
               PARTITION BY p.department_name
               ORDER BY SUM(f.net_sales) DESC
           ) AS dept_rank
    FROM fact_sales AS f
    INNER JOIN dim_product AS p ON f.product_key = p.product_key
    WHERE f.is_valid_order = 1
    GROUP BY p.department_name, p.product_id, p.product_name
)
SELECT department_name, dept_rank, product_id, product_name, net_sales, profit
FROM dept_prod
WHERE dept_rank <= 3
ORDER BY department_name, dept_rank;

-- Q27: Top 2 highest-revenue regions within each global market.
WITH market_reg AS (
    SELECT l.market, l.order_region,
           COUNT(DISTINCT f.order_id) AS orders,
           ROUND(SUM(f.net_sales), 2) AS net_sales,
           DENSE_RANK() OVER (PARTITION BY l.market ORDER BY SUM(f.net_sales) DESC) AS region_rank
    FROM fact_sales AS f
    INNER JOIN dim_location AS l ON f.location_key = l.location_key
    WHERE f.is_valid_order = 1
    GROUP BY l.market, l.order_region
)
SELECT market, region_rank, order_region, orders, net_sales
FROM market_reg
WHERE region_rank <= 2
ORDER BY market, region_rank;

-- Q28: Monthly revenue, cumulative running total, and 3-month moving average.
WITH monthly AS (
    SELECT d.year_month_label,
           COUNT(DISTINCT f.order_id) AS orders,
           SUM(f.net_sales) AS net_sales
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1
    GROUP BY d.year_month_label
)
SELECT year_month_label,
       orders,
       ROUND(net_sales, 2) AS monthly_net_sales,
       ROUND(SUM(net_sales) OVER (ORDER BY year_month_label ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS running_total_sales,
       ROUND(AVG(net_sales) OVER (ORDER BY year_month_label ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS ma_3m_sales
FROM monthly
ORDER BY year_month_label;

-- Q29: Month-over-Month (MoM) revenue delta and % growth using LAG.
WITH monthly AS (
    SELECT d.year_month_label, SUM(f.net_sales) AS net_sales
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1
    GROUP BY d.year_month_label
)
SELECT year_month_label,
       ROUND(net_sales, 2) AS net_sales,
       ROUND(LAG(net_sales) OVER (ORDER BY year_month_label), 2) AS prev_month_sales,
       ROUND(net_sales - LAG(net_sales) OVER (ORDER BY year_month_label), 2) AS mom_delta,
       ROUND((net_sales - LAG(net_sales) OVER (ORDER BY year_month_label))
             / NULLIF(LAG(net_sales) OVER (ORDER BY year_month_label), 0) * 100, 2) AS mom_growth_pct
FROM monthly
ORDER BY year_month_label;

-- Q30: Forward-looking month comparison using LEAD (identifies inflection drops like Oct 2017).
WITH monthly AS (
    SELECT d.year_month_label, COUNT(DISTINCT f.order_id) AS orders, SUM(f.net_sales) AS net_sales
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1
    GROUP BY d.year_month_label
)
SELECT year_month_label,
       orders,
       ROUND(net_sales, 2) AS net_sales,
       ROUND(LEAD(net_sales) OVER (ORDER BY year_month_label), 2) AS next_month_sales,
       ROUND((LEAD(net_sales) OVER (ORDER BY year_month_label) - net_sales) / NULLIF(net_sales, 0) * 100, 2) AS next_month_chg_pct
FROM monthly
ORDER BY year_month_label;

-- Q31: Quarter-over-Quarter (QoQ) revenue, profit, and AOV trends (full quarters 2015-Q1..2017-Q4).
WITH qtr AS (
    SELECT d.year_quarter,
           COUNT(DISTINCT f.order_id) AS orders,
           SUM(f.net_sales) AS net_sales,
           SUM(f.profit) AS profit
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1 AND d.is_full_calendar_year = 1
    GROUP BY d.year_quarter
)
SELECT year_quarter, orders,
       ROUND(net_sales, 2) AS net_sales,
       ROUND(profit, 2) AS profit,
       ROUND(net_sales / NULLIF(orders, 0), 2) AS aov,
       ROUND((net_sales - LAG(net_sales) OVER (ORDER BY year_quarter))
             / NULLIF(LAG(net_sales) OVER (ORDER BY year_quarter), 0) * 100, 2) AS qoq_growth_pct
FROM qtr
ORDER BY year_quarter;

-- Q32: Same-month Year-over-Year (YoY) revenue comparison using LAG(..., 12).
WITH monthly AS (
    SELECT d.year_month_label, d.year_num, d.month_num, SUM(f.net_sales) AS net_sales
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1
    GROUP BY d.year_month_label, d.year_num, d.month_num
)
SELECT year_month_label,
       ROUND(net_sales, 2) AS net_sales,
       ROUND(LAG(net_sales, 12) OVER (ORDER BY year_month_label), 2) AS prior_year_month_label_sales,
       ROUND((net_sales - LAG(net_sales, 12) OVER (ORDER BY year_month_label))
             / NULLIF(LAG(net_sales, 12) OVER (ORDER BY year_month_label), 0) * 100, 2) AS yoy_growth_pct
FROM monthly
ORDER BY year_month_label;

-- Q33: Customer inter-order purchase gap (days between consecutive valid orders).
WITH cust_orders AS (
    SELECT f.customer_key, f.order_id, d.full_date AS order_dt
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1
    GROUP BY f.customer_key, f.order_id, d.full_date
),
gaps AS (
    SELECT customer_key, order_id, order_dt,
           DATEDIFF(order_dt, LAG(order_dt) OVER (PARTITION BY customer_key ORDER BY order_dt, order_id)) AS days_since_prev_order
    FROM cust_orders
)
SELECT COUNT(*) AS repeat_order_events,
       ROUND(AVG(days_since_prev_order), 2) AS avg_days_between_orders,
       MIN(days_since_prev_order) AS min_gap_days,
       MAX(days_since_prev_order) AS max_gap_days
FROM gaps
WHERE days_since_prev_order IS NOT NULL;

-- Q34: First and most recent purchase date and order revenue per customer (FIRST_VALUE / LAST_VALUE).
WITH cust_orders AS (
    SELECT f.customer_key, f.order_id, d.full_date AS order_dt, SUM(f.net_sales) AS order_rev
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1
    GROUP BY f.customer_key, f.order_id, d.full_date
)
SELECT DISTINCT customer_key,
       FIRST_VALUE(order_rev) OVER (
           PARTITION BY customer_key ORDER BY order_dt, order_id
           ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
       ) AS first_order_revenue,
       LAST_VALUE(order_rev) OVER (
           PARTITION BY customer_key ORDER BY order_dt, order_id
           ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
       ) AS latest_order_revenue
FROM cust_orders
ORDER BY customer_key
LIMIT 25;

-- Q35: Assign customers into monetary value quartiles using NTILE(4).
WITH cust_ltv AS (
    SELECT customer_key, COUNT(DISTINCT order_id) AS orders, SUM(net_sales) AS lifetime_sales
    FROM fact_sales
    WHERE is_valid_order = 1
    GROUP BY customer_key
)
SELECT value_quartile,
       COUNT(*) AS customers,
       ROUND(MIN(lifetime_sales), 2) AS min_ltv,
       ROUND(MAX(lifetime_sales), 2) AS max_ltv,
       ROUND(SUM(lifetime_sales), 2) AS total_segment_sales
FROM (
    SELECT customer_key, lifetime_sales,
           NTILE(4) OVER (ORDER BY lifetime_sales DESC) AS value_quartile
    FROM cust_ltv
) AS q
GROUP BY value_quartile
ORDER BY value_quartile;

-- Q36: Percent share of department revenue contributed by each category.
WITH cat_rev AS (
    SELECT p.department_name, p.category_id, p.category_name, SUM(f.net_sales) AS cat_sales
    FROM fact_sales AS f
    INNER JOIN dim_product AS p ON f.product_key = p.product_key
    WHERE f.is_valid_order = 1
    GROUP BY p.department_name, p.category_id, p.category_name
)
SELECT department_name, category_id, category_name,
       ROUND(cat_sales, 2) AS net_sales,
       ROUND(cat_sales / NULLIF(SUM(cat_sales) OVER (PARTITION BY department_name), 0) * 100, 2) AS share_of_dept_pct
FROM cat_rev
ORDER BY department_name, net_sales DESC;

-- Q37: Track monthly shift from multi-item baskets to single-item orders (structural shift check).
WITH ord_lines AS (
    SELECT d.year_month_label, f.order_id, COUNT(*) AS items_in_order, SUM(f.net_sales) AS order_rev
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1
    GROUP BY d.year_month_label, f.order_id
)
SELECT year_month_label,
       COUNT(*) AS valid_orders,
       ROUND(AVG(items_in_order), 2) AS avg_items_per_order,
       ROUND(AVG(order_rev), 2) AS aov,
       ROUND(SUM(CASE WHEN items_in_order = 1 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS pct_single_item_orders
FROM ord_lines
GROUP BY year_month_label
ORDER BY year_month_label;

-- Q38: Rolling 7-day daily sales smoothing (useful for operational anomaly inspection).
WITH daily AS (
    SELECT d.full_date, SUM(f.net_sales) AS daily_sales
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1
    GROUP BY d.full_date
)
SELECT full_date,
       ROUND(daily_sales, 2) AS daily_sales,
       ROUND(AVG(daily_sales) OVER (ORDER BY full_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2) AS rolling_7d_avg
FROM daily
ORDER BY full_date DESC
LIMIT 30;

-- Q39: Year-to-date (YTD) running revenue reset per calendar year (PARTITION BY year_num).
WITH monthly AS (
    SELECT d.year_num, d.month_num, d.year_month_label, SUM(f.net_sales) AS net_sales
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1
    GROUP BY d.year_num, d.month_num, d.year_month_label
)
SELECT year_num, year_month_label,
       ROUND(net_sales, 2) AS monthly_sales,
       ROUND(SUM(net_sales) OVER (PARTITION BY year_num ORDER BY month_num), 2) AS ytd_sales
FROM monthly
ORDER BY year_month_label;

-- Q40: Conditional aggregation — market-by-year net sales pivot (2015–2017 full years + Jan 2018).
SELECT l.market,
       ROUND(SUM(CASE WHEN d.year_num = 2015 THEN f.net_sales ELSE 0 END), 2) AS sales_2015,
       ROUND(SUM(CASE WHEN d.year_num = 2016 THEN f.net_sales ELSE 0 END), 2) AS sales_2016,
       ROUND(SUM(CASE WHEN d.year_num = 2017 THEN f.net_sales ELSE 0 END), 2) AS sales_2017,
       ROUND(SUM(CASE WHEN d.year_num = 2018 THEN f.net_sales ELSE 0 END), 2) AS sales_2018_jan
FROM fact_sales AS f
INNER JOIN dim_location AS l ON f.location_key = l.location_key
INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
WHERE f.is_valid_order = 1
GROUP BY l.market
ORDER BY sales_2017 DESC;

-- Q41: Identify peak revenue month within each calendar year using RANK().
WITH ym AS (
    SELECT d.year_num, d.year_month_label, SUM(f.net_sales) AS net_sales
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1 AND d.is_full_calendar_year = 1
    GROUP BY d.year_num, d.year_month_label
)
SELECT year_num, year_month_label, ROUND(net_sales, 2) AS net_sales
FROM (
    SELECT *, RANK() OVER (PARTITION BY year_num ORDER BY net_sales DESC) AS rnk
    FROM ym
) AS ranked
WHERE rnk = 1
ORDER BY year_num;

-- Q42: Cumulative product distribution (PERCENT_RANK & CUME_DIST) across profitability.
WITH prod_prof AS (
    SELECT p.product_id, p.product_name, SUM(f.profit) AS profit
    FROM fact_sales AS f
    INNER JOIN dim_product AS p ON f.product_key = p.product_key
    WHERE f.is_valid_order = 1
    GROUP BY p.product_id, p.product_name
)
SELECT product_id, product_name,
       ROUND(profit, 2) AS profit,
       ROUND(PERCENT_RANK() OVER (ORDER BY profit), 4) AS pct_rank,
       ROUND(CUME_DIST()    OVER (ORDER BY profit), 4) AS cume_dist_val
FROM prod_prof
ORDER BY profit DESC
LIMIT 20;

-- ============================================================================
-- SECTION D: BUSINESS ANALYTICS SQL (Q43–Q72)
-- ============================================================================

-- Q43: Executive KPI scorecard (valid orders vs all recorded orders).
SELECT
    COUNT(*) AS valid_line_items,
    COUNT(DISTINCT order_id) AS valid_orders,
    COUNT(DISTINCT customer_key) AS active_customers,
    COUNT(DISTINCT product_key) AS active_products,
    SUM(quantity) AS total_units_sold,
    ROUND(SUM(gross_sales), 2) AS total_gross_sales,
    ROUND(SUM(discount_amount), 2) AS total_discount,
    ROUND(SUM(net_sales), 2) AS total_net_sales,
    ROUND(SUM(profit), 2) AS total_profit,
    ROUND(SUM(profit) / NULLIF(SUM(net_sales), 0) * 100, 2) AS profit_margin_pct,
    ROUND(SUM(net_sales) / NULLIF(COUNT(DISTINCT order_id), 0), 2) AS true_aov,
    ROUND(AVG(net_sales), 2) AS line_item_avg_sales,
    ROUND(AVG(late_delivery_risk) * 100, 2) AS late_delivery_risk_pct
FROM fact_sales
WHERE is_valid_order = 1;

-- Q44: Full calendar year YoY KPI summary (strictly 2015 vs 2016 vs 2017).
WITH fy AS (
    SELECT d.year_num,
           COUNT(DISTINCT f.order_id) AS orders,
           COUNT(DISTINCT f.customer_key) AS customers,
           SUM(f.net_sales) AS net_sales,
           SUM(f.profit) AS profit
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1 AND d.is_full_calendar_year = 1
    GROUP BY d.year_num
)
SELECT year_num, orders, customers,
       ROUND(net_sales, 2) AS net_sales,
       ROUND(profit, 2) AS profit,
       ROUND(profit / NULLIF(net_sales, 0) * 100, 2) AS profit_margin_pct,
       ROUND(net_sales / NULLIF(orders, 0), 2) AS aov,
       ROUND((net_sales - LAG(net_sales) OVER (ORDER BY year_num))
             / NULLIF(LAG(net_sales) OVER (ORDER BY year_num), 0) * 100, 2) AS yoy_sales_pct
FROM fy
ORDER BY year_num;

-- Q45: Department launch timeline (explaining the Oct 2017 structural shift).
SELECT p.department_name,
       MIN(d.full_date) AS first_sale_date,
       MAX(d.full_date) AS last_sale_date,
       COUNT(DISTINCT f.order_id) AS orders,
       ROUND(SUM(f.net_sales), 2) AS net_sales
FROM fact_sales AS f
INNER JOIN dim_product AS p ON f.product_key = p.product_key
INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
WHERE f.is_valid_order = 1
GROUP BY p.department_name
ORDER BY first_sale_date, net_sales DESC;

-- Q46: Category-level profitability matrix (disambiguated by category_full_label).
SELECT p.category_id, p.category_full_label,
       COUNT(DISTINCT f.order_id) AS orders,
       SUM(f.quantity) AS units,
       ROUND(SUM(f.net_sales), 2) AS net_sales,
       ROUND(SUM(f.profit), 2) AS profit,
       ROUND(SUM(f.profit) / NULLIF(SUM(f.net_sales), 0) * 100, 2) AS profit_margin_pct,
       ROUND(AVG(f.discount_pct), 2) AS avg_discount_pct
FROM fact_sales AS f
INNER JOIN dim_product AS p ON f.product_key = p.product_key
WHERE f.is_valid_order = 1
GROUP BY p.category_id, p.category_full_label
ORDER BY net_sales DESC;

-- Q47: Customer segment KPI comparison including true AOV and repeat rate.
WITH cust_ord AS (
    SELECT c.customer_segment, f.customer_key,
           COUNT(DISTINCT f.order_id) AS order_cnt,
           SUM(f.net_sales) AS sales,
           SUM(f.profit) AS prof
    FROM fact_sales AS f
    INNER JOIN dim_customer AS c ON f.customer_key = c.customer_key
    WHERE f.is_valid_order = 1
    GROUP BY c.customer_segment, f.customer_key
)
SELECT customer_segment,
       COUNT(*) AS active_customers,
       SUM(order_cnt) AS valid_orders,
       ROUND(SUM(sales), 2) AS net_sales,
       ROUND(SUM(prof), 2) AS profit,
       ROUND(SUM(prof) / NULLIF(SUM(sales), 0) * 100, 2) AS profit_margin_pct,
       ROUND(SUM(sales) / NULLIF(SUM(order_cnt), 0), 2) AS aov,
       ROUND(AVG(CASE WHEN order_cnt > 1 THEN 100.0 ELSE 0.0 END), 2) AS repeat_customer_pct
FROM cust_ord
GROUP BY customer_segment
ORDER BY net_sales DESC;

-- Q48: Top 20 customers by lifetime valid net sales.
SELECT c.customer_id, c.customer_code, c.customer_segment, c.customer_country,
       COUNT(DISTINCT f.order_id) AS valid_orders,
       ROUND(SUM(f.net_sales), 2) AS lifetime_net_sales,
       ROUND(SUM(f.profit), 2) AS lifetime_profit,
       ROUND(SUM(f.net_sales) / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS customer_aov
FROM fact_sales AS f
INNER JOIN dim_customer AS c ON f.customer_key = c.customer_key
WHERE f.is_valid_order = 1
GROUP BY c.customer_id, c.customer_code, c.customer_segment, c.customer_country
ORDER BY lifetime_net_sales DESC
LIMIT 20;

-- Q49: Top 15 products by total revenue AND top-margin leaders (min 100 line items).
SELECT p.product_id, p.product_name, p.category_full_label,
       COUNT(*) AS line_items,
       ROUND(SUM(f.net_sales), 2) AS net_sales,
       ROUND(SUM(f.profit), 2) AS profit,
       ROUND(SUM(f.profit) / NULLIF(SUM(f.net_sales), 0) * 100, 2) AS profit_margin_pct
FROM fact_sales AS f
INNER JOIN dim_product AS p ON f.product_key = p.product_key
WHERE f.is_valid_order = 1
GROUP BY p.product_id, p.product_name, p.category_full_label
HAVING COUNT(*) >= 100
ORDER BY profit_margin_pct DESC
LIMIT 15;

-- Q50: Worst 15 products by loss-making rate (share of line items with profit < 0).
SELECT p.product_id, p.product_name, p.category_full_label,
       COUNT(*) AS line_items,
       SUM(f.is_loss_making) AS loss_items,
       ROUND(AVG(f.is_loss_making) * 100, 2) AS loss_rate_pct,
       ROUND(SUM(f.profit), 2) AS total_profit
FROM fact_sales AS f
INNER JOIN dim_product AS p ON f.product_key = p.product_key
WHERE f.is_valid_order = 1
GROUP BY p.product_id, p.product_name, p.category_full_label
ORDER BY loss_rate_pct DESC, total_profit ASC
LIMIT 15;

-- Q51: Global regional performance leaderboard with AOV and late-delivery risk.
SELECT l.market, l.order_region,
       COUNT(DISTINCT f.order_id) AS orders,
       COUNT(DISTINCT f.customer_key) AS customers,
       ROUND(SUM(f.net_sales), 2) AS net_sales,
       ROUND(SUM(f.profit), 2) AS profit,
       ROUND(SUM(f.profit) / NULLIF(SUM(f.net_sales), 0) * 100, 2) AS profit_margin_pct,
       ROUND(SUM(f.net_sales) / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS aov,
       ROUND(AVG(f.late_delivery_risk) * 100, 2) AS late_risk_pct
FROM fact_sales AS f
INNER JOIN dim_location AS l ON f.location_key = l.location_key
WHERE f.is_valid_order = 1
GROUP BY l.market, l.order_region
ORDER BY net_sales DESC;

-- Q52: Top 20 destination countries by valid net sales and margin.
SELECT l.order_country, l.market,
       COUNT(DISTINCT f.order_id) AS orders,
       ROUND(SUM(f.net_sales), 2) AS net_sales,
       ROUND(SUM(f.profit), 2) AS profit,
       ROUND(SUM(f.profit) / NULLIF(SUM(f.net_sales), 0) * 100, 2) AS profit_margin_pct
FROM fact_sales AS f
INNER JOIN dim_location AS l ON f.location_key = l.location_key
WHERE f.is_valid_order = 1
GROUP BY l.order_country, l.market
ORDER BY net_sales DESC
LIMIT 20;

-- Q53: Discount band profitability & loss-rate analysis (pricing elasticity check).
SELECT
    CASE
        WHEN discount_pct = 0      THEN '0% (No Discount)'
        WHEN discount_pct <= 5     THEN '0.01-5%'
        WHEN discount_pct <= 10    THEN '5.01-10%'
        WHEN discount_pct <= 15    THEN '10.01-15%'
        WHEN discount_pct <= 20    THEN '15.01-20%'
        ELSE '20.01%+'
    END AS discount_band,
    COUNT(*) AS line_items,
    ROUND(SUM(gross_sales), 2) AS gross_sales,
    ROUND(SUM(discount_amount), 2) AS total_discount,
    ROUND(SUM(net_sales), 2) AS net_sales,
    ROUND(SUM(profit), 2) AS profit,
    ROUND(SUM(profit) / NULLIF(SUM(net_sales), 0) * 100, 2) AS profit_margin_pct,
    ROUND(AVG(is_loss_making) * 100, 2) AS loss_item_pct
FROM fact_sales
WHERE is_valid_order = 1
GROUP BY discount_band
ORDER BY MIN(discount_pct);

-- Q54: Shipping mode SLA performance (actual vs scheduled days and late rate).
SELECT s.ship_mode,
       COUNT(DISTINCT f.order_id) AS valid_orders,
       ROUND(AVG(f.shipping_days_scheduled), 2) AS avg_scheduled_days,
       ROUND(AVG(f.shipping_days_actual), 2) AS avg_actual_days,
       ROUND(AVG(f.shipping_delay_days), 2) AS avg_delay_days,
       ROUND(AVG(CASE WHEN f.shipping_delay_days > 0 THEN 100.0 ELSE 0.0 END), 2) AS actual_late_pct,
       ROUND(AVG(f.late_delivery_risk) * 100, 2) AS reported_late_risk_pct
FROM fact_sales AS f
INNER JOIN dim_shipping AS s ON f.shipping_key = s.shipping_key
WHERE f.is_valid_order = 1
GROUP BY s.ship_mode
ORDER BY actual_late_pct DESC;

-- Q55: Late delivery impact on profitability (does late shipping correlate with lower margins?).
SELECT CASE WHEN f.shipping_delay_days > 0 THEN 'Late (> Scheduled)' ELSE 'On Time / Early' END AS sla_status,
       COUNT(DISTINCT f.order_id) AS orders,
       ROUND(SUM(f.net_sales), 2) AS net_sales,
       ROUND(SUM(f.profit), 2) AS profit,
       ROUND(SUM(f.profit) / NULLIF(SUM(f.net_sales), 0) * 100, 2) AS margin_pct
FROM fact_sales AS f
WHERE f.is_valid_order = 1
GROUP BY sla_status;

-- Q56: Late delivery rate matrix by Market x Shipping Mode.
SELECT l.market,
       ROUND(AVG(CASE WHEN s.ship_mode = 'Same Day'       THEN f.late_delivery_risk * 100.0 END), 2) AS same_day_late_pct,
       ROUND(AVG(CASE WHEN s.ship_mode = 'First Class'    THEN f.late_delivery_risk * 100.0 END), 2) AS first_class_late_pct,
       ROUND(AVG(CASE WHEN s.ship_mode = 'Second Class'   THEN f.late_delivery_risk * 100.0 END), 2) AS second_class_late_pct,
       ROUND(AVG(CASE WHEN s.ship_mode = 'Standard Class' THEN f.late_delivery_risk * 100.0 END), 2) AS standard_class_late_pct
FROM fact_sales AS f
INNER JOIN dim_location AS l ON f.location_key = l.location_key
INNER JOIN dim_shipping AS s ON f.shipping_key = s.shipping_key
WHERE f.is_valid_order = 1
GROUP BY l.market
ORDER BY l.market;

-- Q57: Pareto (80/20) analysis of product revenue contribution.
WITH prod_rev AS (
    SELECT p.product_id, p.product_name, SUM(f.net_sales) AS net_sales
    FROM fact_sales AS f
    INNER JOIN dim_product AS p ON f.product_key = p.product_key
    WHERE f.is_valid_order = 1
    GROUP BY p.product_id, p.product_name
),
pareto AS (
    SELECT product_id, product_name, net_sales,
           SUM(net_sales) OVER (ORDER BY net_sales DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_sales,
           SUM(net_sales) OVER () AS total_sales,
           ROW_NUMBER() OVER (ORDER BY net_sales DESC) AS rev_rank
    FROM prod_rev
)
SELECT rev_rank, product_id, product_name,
       ROUND(net_sales, 2) AS net_sales,
       ROUND(cum_sales / NULLIF(total_sales, 0) * 100, 2) AS cum_revenue_pct,
       CASE WHEN cum_sales / NULLIF(total_sales, 0) <= 0.80 THEN 'Top 80% Core' ELSE 'Long Tail 20%' END AS pareto_class
FROM pareto
ORDER BY rev_rank;

-- Q58: Pareto (80/20) summary count — how many customers drive 80% of valid revenue?
WITH cust_rev AS (
    SELECT customer_key, SUM(net_sales) AS net_sales
    FROM fact_sales
    WHERE is_valid_order = 1
    GROUP BY customer_key
),
pareto AS (
    SELECT customer_key, net_sales,
           SUM(net_sales) OVER (ORDER BY net_sales DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_sales,
           SUM(net_sales) OVER () AS total_sales
    FROM cust_rev
)
SELECT
    COUNT(*) AS total_active_customers,
    SUM(CASE WHEN cum_sales / NULLIF(total_sales, 0) <= 0.80 THEN 1 ELSE 0 END) AS customers_for_80pct_rev,
    ROUND(SUM(CASE WHEN cum_sales / NULLIF(total_sales, 0) <= 0.80 THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 2) AS pct_customers_for_80pct
FROM pareto;

-- Q59: RFM raw metrics per customer (reference snapshot = max order_date + 1 day).
WITH snapshot AS (
    SELECT DATE_ADD(MAX(d.full_date), INTERVAL 1 DAY) AS as_of_date
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1
),
rfm_base AS (
    SELECT f.customer_key,
           DATEDIFF((SELECT as_of_date FROM snapshot), MAX(d.full_date)) AS recency_days,
           COUNT(DISTINCT f.order_id) AS frequency,
           SUM(f.net_sales) AS monetary
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1
    GROUP BY f.customer_key
),
rfm_scored AS (
    SELECT customer_key, recency_days, frequency, monetary,
           NTILE(5) OVER (ORDER BY recency_days DESC) AS r_score,
           NTILE(5) OVER (ORDER BY frequency ASC)     AS f_score,
           NTILE(5) OVER (ORDER BY monetary ASC)      AS m_score
    FROM rfm_base
)
SELECT
    CASE
        WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Champions'
        WHEN r_score >= 3 AND f_score >= 4                  THEN 'Loyal Customers'
        WHEN r_score >= 4 AND f_score <= 2                  THEN 'Recent / New'
        WHEN r_score <= 2 AND f_score >= 3                  THEN 'At Risk'
        WHEN r_score = 1  AND f_score <= 2                  THEN 'Hibernating / Lost'
        ELSE 'Potential / Needs Attention'
    END AS rfm_segment,
    COUNT(*) AS customer_count,
    ROUND(AVG(recency_days), 1) AS avg_recency_days,
    ROUND(AVG(frequency), 2) AS avg_frequency,
    ROUND(AVG(monetary), 2) AS avg_monetary,
    ROUND(SUM(monetary), 2) AS total_revenue
FROM rfm_scored
GROUP BY rfm_segment
ORDER BY total_revenue DESC;

-- Q60: Monthly customer acquisition & cohort retention matrix (first 12 months).
WITH cust_months AS (
    SELECT DISTINCT f.customer_key,
           d.year_num * 12 + d.month_num AS abs_month,
           d.year_month_label
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1
),
cohort_def AS (
    SELECT customer_key, MIN(abs_month) AS cohort_abs_month, MIN(year_month_label) AS cohort_month
    FROM cust_months
    GROUP BY customer_key
),
activity AS (
    SELECT cd.cohort_month,
           cm.abs_month - cd.cohort_abs_month AS month_index,
           COUNT(DISTINCT cm.customer_key) AS active_customers
    FROM cust_months AS cm
    INNER JOIN cohort_def AS cd ON cm.customer_key = cd.customer_key
    WHERE cm.abs_month - cd.cohort_abs_month BETWEEN 0 AND 12
    GROUP BY cd.cohort_month, month_index
)
SELECT a.cohort_month,
       MAX(CASE WHEN a.month_index = 0 THEN a.active_customers END) AS m0_size,
       ROUND(MAX(CASE WHEN a.month_index = 1  THEN a.active_customers END) * 100.0
             / NULLIF(MAX(CASE WHEN a.month_index = 0 THEN a.active_customers END), 0), 1) AS m1_pct,
       ROUND(MAX(CASE WHEN a.month_index = 3  THEN a.active_customers END) * 100.0
             / NULLIF(MAX(CASE WHEN a.month_index = 0 THEN a.active_customers END), 0), 1) AS m3_pct,
       ROUND(MAX(CASE WHEN a.month_index = 6  THEN a.active_customers END) * 100.0
             / NULLIF(MAX(CASE WHEN a.month_index = 0 THEN a.active_customers END), 0), 1) AS m6_pct,
       ROUND(MAX(CASE WHEN a.month_index = 12 THEN a.active_customers END) * 100.0
             / NULLIF(MAX(CASE WHEN a.month_index = 0 THEN a.active_customers END), 0), 1) AS m12_pct
FROM activity AS a
WHERE a.cohort_month <= '2017-01'
GROUP BY a.cohort_month
ORDER BY a.cohort_month;

-- Q61: Repeat purchase distribution (how many orders do customers place?).
WITH cust_freq AS (
    SELECT customer_key, COUNT(DISTINCT order_id) AS order_count, SUM(net_sales) AS ltv
    FROM fact_sales
    WHERE is_valid_order = 1
    GROUP BY customer_key
)
SELECT
    CASE
        WHEN order_count = 1 THEN '1 (One-time)'
        WHEN order_count = 2 THEN '2 orders'
        WHEN order_count = 3 THEN '3 orders'
        WHEN order_count BETWEEN 4 AND 5 THEN '4-5 orders'
        WHEN order_count BETWEEN 6 AND 9 THEN '6-9 orders'
        ELSE '10+ orders'
    END AS frequency_bucket,
    COUNT(*) AS customers,
    ROUND(SUM(ltv), 2) AS total_revenue,
    ROUND(AVG(ltv), 2) AS avg_ltv
FROM cust_freq
GROUP BY frequency_bucket
ORDER BY MIN(order_count);

-- Q62: Market Basket Analysis — top 20 co-purchased product pairs (pre-Oct 2017 multi-item orders).
WITH basket AS (
    SELECT DISTINCT f.order_id, f.product_key, p.product_name
    FROM fact_sales AS f
    INNER JOIN dim_product AS p ON f.product_key = p.product_key
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1 AND d.full_date < '2017-10-01'
)
SELECT a.product_name AS product_a,
       b.product_name AS product_b,
       COUNT(*) AS co_occurrence_orders
FROM basket AS a
INNER JOIN basket AS b
    ON a.order_id = b.order_id AND a.product_key < b.product_key
GROUP BY a.product_name, b.product_name
ORDER BY co_occurrence_orders DESC
LIMIT 20;

-- Q63: Seasonality profile — average revenue & orders per calendar month (2015–2017 full years).
WITH ym AS (
    SELECT d.year_num, d.month_num, d.month_short,
           COUNT(DISTINCT f.order_id) AS orders,
           SUM(f.net_sales) AS net_sales,
           SUM(f.profit) AS profit
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1 AND d.is_full_calendar_year = 1
    GROUP BY d.year_num, d.month_num, d.month_short
)
SELECT month_num, month_short,
       ROUND(AVG(orders), 1) AS avg_monthly_orders,
       ROUND(AVG(net_sales), 2) AS avg_monthly_net_sales,
       ROUND(AVG(profit), 2) AS avg_monthly_profit
FROM ym
GROUP BY month_num, month_short
ORDER BY month_num;

-- Q64: Revenue at risk from suspected fraud and cancellations by global market.
SELECT l.market,
       ROUND(SUM(CASE WHEN s.order_status = 'CANCELED'        THEN f.net_sales ELSE 0 END), 2) AS canceled_sales,
       ROUND(SUM(CASE WHEN s.order_status = 'SUSPECTED_FRAUD' THEN f.net_sales ELSE 0 END), 2) AS fraud_sales,
       ROUND(SUM(CASE WHEN s.is_valid_order = 0               THEN f.net_sales ELSE 0 END), 2) AS total_excluded_sales,
       ROUND(SUM(CASE WHEN s.is_valid_order = 0               THEN f.net_sales ELSE 0 END) * 100.0
             / NULLIF(SUM(f.net_sales), 0), 2) AS excluded_share_pct
FROM fact_sales AS f
INNER JOIN dim_location AS l ON f.location_key = l.location_key
INNER JOIN dim_shipping AS s ON f.shipping_key = s.shipping_key
GROUP BY l.market
ORDER BY total_excluded_sales DESC;

-- Q65: Fraud concentration by order country (countries with >= 500 recorded orders).
SELECT l.order_country,
       COUNT(DISTINCT f.order_id) AS total_orders,
       COUNT(DISTINCT CASE WHEN s.order_status = 'SUSPECTED_FRAUD' THEN f.order_id END) AS fraud_orders,
       ROUND(COUNT(DISTINCT CASE WHEN s.order_status = 'SUSPECTED_FRAUD' THEN f.order_id END) * 100.0
             / NULLIF(COUNT(DISTINCT f.order_id), 0), 2) AS fraud_rate_pct
FROM fact_sales AS f
INNER JOIN dim_location AS l ON f.location_key = l.location_key
INNER JOIN dim_shipping AS s ON f.shipping_key = s.shipping_key
GROUP BY l.order_country
HAVING COUNT(DISTINCT f.order_id) >= 500
ORDER BY fraud_rate_pct DESC
LIMIT 15;

-- Q66: Profitability risk concentration — top 10 countries generating highest absolute loss dollars.
SELECT l.order_country, l.market,
       SUM(CASE WHEN f.profit < 0 THEN 1 ELSE 0 END) AS loss_line_items,
       ROUND(SUM(CASE WHEN f.profit < 0 THEN f.profit ELSE 0 END), 2) AS gross_loss_dollars,
       ROUND(SUM(f.profit), 2) AS net_country_profit
FROM fact_sales AS f
INNER JOIN dim_location AS l ON f.location_key = l.location_key
WHERE f.is_valid_order = 1
GROUP BY l.order_country, l.market
ORDER BY gross_loss_dollars ASC
LIMIT 10;

-- Q67: Unit economics comparison — list price vs realized average unit net price by department.
SELECT p.department_name,
       ROUND(AVG(p.list_unit_price), 2) AS avg_list_price,
       ROUND(SUM(f.net_sales) / NULLIF(SUM(f.quantity), 0), 2) AS realized_unit_net_price,
       ROUND(SUM(f.discount_amount) / NULLIF(SUM(f.gross_sales), 0) * 100, 2) AS weighted_discount_pct,
       ROUND(SUM(f.profit) / NULLIF(SUM(f.quantity), 0), 2) AS profit_per_unit
FROM fact_sales AS f
INNER JOIN dim_product AS p ON f.product_key = p.product_key
WHERE f.is_valid_order = 1
GROUP BY p.department_name
ORDER BY profit_per_unit DESC;

-- Q68: Day-of-week order volume and AOV pattern.
WITH day_ord AS (
    SELECT d.day_of_week_num, d.day_of_week_name, f.order_id, SUM(f.net_sales) AS rev
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1
    GROUP BY d.day_of_week_num, d.day_of_week_name, f.order_id
)
SELECT day_of_week_num, day_of_week_name,
       COUNT(*) AS valid_orders,
       ROUND(SUM(rev), 2) AS net_sales,
       ROUND(AVG(rev), 2) AS aov
FROM day_ord
GROUP BY day_of_week_num, day_of_week_name
ORDER BY day_of_week_num;

-- Q69: Annual customer retention (customers active in 2015 who returned in 2016 and/or 2017).
WITH cust_yr AS (
    SELECT DISTINCT f.customer_key, d.year_num
    FROM fact_sales AS f
    INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
    WHERE f.is_valid_order = 1 AND d.is_full_calendar_year = 1
)
SELECT
    SUM(CASE WHEN y2015 = 1 THEN 1 ELSE 0 END) AS customers_2015,
    SUM(CASE WHEN y2015 = 1 AND y2016 = 1 THEN 1 ELSE 0 END) AS retained_2015_to_2016,
    ROUND(SUM(CASE WHEN y2015 = 1 AND y2016 = 1 THEN 1 ELSE 0 END) * 100.0
          / NULLIF(SUM(CASE WHEN y2015 = 1 THEN 1 ELSE 0 END), 0), 2) AS retention_15_16_pct,
    SUM(CASE WHEN y2015 = 1 AND y2016 = 1 AND y2017 = 1 THEN 1 ELSE 0 END) AS retained_all_3_years
FROM (
    SELECT customer_key,
           MAX(CASE WHEN year_num = 2015 THEN 1 ELSE 0 END) AS y2015,
           MAX(CASE WHEN year_num = 2016 THEN 1 ELSE 0 END) AS y2016,
           MAX(CASE WHEN year_num = 2017 THEN 1 ELSE 0 END) AS y2017
    FROM cust_yr
    GROUP BY customer_key
) AS pivot_yr;

-- Q70: Cross-department basket breadth — share of multi-item orders spanning 2+ departments.
WITH ord_depts AS (
    SELECT f.order_id,
           COUNT(*) AS line_items,
           COUNT(DISTINCT p.department_id) AS distinct_departments,
           SUM(f.net_sales) AS order_rev
    FROM fact_sales AS f
    INNER JOIN dim_product AS p ON f.product_key = p.product_key
    WHERE f.is_valid_order = 1
    GROUP BY f.order_id
    HAVING COUNT(*) > 1
)
SELECT CASE WHEN distinct_departments >= 2 THEN 'Cross-Department' ELSE 'Single-Department' END AS basket_type,
       COUNT(*) AS multi_item_orders,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_pct,
       ROUND(AVG(order_rev), 2) AS avg_order_revenue
FROM ord_depts
GROUP BY basket_type;

-- Q71: Compare IQR-flagged outlier orders vs non-outlier line items (revenue & profit sensitivity).
SELECT CASE WHEN is_any_iqr_outlier = 1 THEN 'IQR Outlier Flagged' ELSE 'Within IQR Fences' END AS outlier_bucket,
       COUNT(*) AS line_items,
       ROUND(SUM(net_sales), 2) AS net_sales,
       ROUND(SUM(net_sales) * 100.0 / SUM(SUM(net_sales)) OVER (), 2) AS revenue_share_pct,
       ROUND(SUM(profit), 2) AS profit,
       ROUND(AVG(profit_margin_pct), 2) AS avg_line_margin_pct
FROM fact_sales
WHERE is_valid_order = 1
GROUP BY is_any_iqr_outlier;

-- Q72: Market x Quarter profitability trend matrix (2017 full year spotlight).
SELECT l.market,
       ROUND(SUM(CASE WHEN d.year_quarter = '2017-Q1' THEN f.profit ELSE 0 END), 2) AS profit_2017_q1,
       ROUND(SUM(CASE WHEN d.year_quarter = '2017-Q2' THEN f.profit ELSE 0 END), 2) AS profit_2017_q2,
       ROUND(SUM(CASE WHEN d.year_quarter = '2017-Q3' THEN f.profit ELSE 0 END), 2) AS profit_2017_q3,
       ROUND(SUM(CASE WHEN d.year_quarter = '2017-Q4' THEN f.profit ELSE 0 END), 2) AS profit_2017_q4,
       ROUND(SUM(f.profit), 2) AS profit_2017_total
FROM fact_sales AS f
INNER JOIN dim_location AS l ON f.location_key = l.location_key
INNER JOIN dim_date AS d ON f.order_date_key = d.date_key
WHERE f.is_valid_order = 1 AND d.year_num = 2017
GROUP BY l.market
ORDER BY profit_2017_total DESC;
