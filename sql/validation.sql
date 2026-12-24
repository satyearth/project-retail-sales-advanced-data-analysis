-- ============================================================================
-- Retail Sales — Advanced Data Analysis
-- File: sql/validation.sql
-- Purpose: Post-ETL row-count reconciliation, referential integrity checks,
--          null/key audits, arithmetic validation, and KPI reconciliation.
-- Expected result: Every orphan/mismatch check returns 0; all layer totals match.
-- ============================================================================

USE retail_sales_analytics;

-- 1. Row-count reconciliation across Staging, 3NF, and Star Schema
SELECT 'stg_retail_sales' AS table_name, COUNT(*) AS row_count FROM stg_retail_sales
UNION ALL SELECT 'departments',   COUNT(*) FROM departments
UNION ALL SELECT 'categories',    COUNT(*) FROM categories
UNION ALL SELECT 'products',      COUNT(*) FROM products
UNION ALL SELECT 'customers',     COUNT(*) FROM customers
UNION ALL SELECT 'locations',     COUNT(*) FROM locations
UNION ALL SELECT 'orders',        COUNT(*) FROM orders
UNION ALL SELECT 'order_items',   COUNT(*) FROM order_items
UNION ALL SELECT 'dim_date',      COUNT(*) FROM dim_date
UNION ALL SELECT 'dim_customer',  COUNT(*) FROM dim_customer
UNION ALL SELECT 'dim_product',   COUNT(*) FROM dim_product
UNION ALL SELECT 'dim_location',  COUNT(*) FROM dim_location
UNION ALL SELECT 'dim_shipping',  COUNT(*) FROM dim_shipping
UNION ALL SELECT 'fact_sales',    COUNT(*) FROM fact_sales;

-- 2. Primary-key uniqueness checks (expected: 0 duplicates each)
SELECT 'dup_order_item_id_fact' AS check_name, COUNT(*) - COUNT(DISTINCT order_item_id) AS failed_rows FROM fact_sales
UNION ALL SELECT 'dup_order_id_orders',        COUNT(*) - COUNT(DISTINCT order_id)      FROM orders
UNION ALL SELECT 'dup_customer_id_dim',        COUNT(*) - COUNT(DISTINCT customer_id)   FROM dim_customer
UNION ALL SELECT 'dup_product_id_dim',         COUNT(*) - COUNT(DISTINCT product_id)    FROM dim_product
UNION ALL SELECT 'dup_date_key_dim',           COUNT(*) - COUNT(DISTINCT date_key)      FROM dim_date;

-- 3. Referential integrity orphan checks (expected: 0 orphan rows each)
SELECT 'orphan_order_date' AS check_name, COUNT(*) AS orphan_rows
FROM fact_sales f LEFT JOIN dim_date d ON f.order_date_key = d.date_key WHERE d.date_key IS NULL
UNION ALL
SELECT 'orphan_ship_date', COUNT(*)
FROM fact_sales f LEFT JOIN dim_date d ON f.ship_date_key = d.date_key WHERE d.date_key IS NULL
UNION ALL
SELECT 'orphan_customer', COUNT(*)
FROM fact_sales f LEFT JOIN dim_customer c ON f.customer_key = c.customer_key WHERE c.customer_key IS NULL
UNION ALL
SELECT 'orphan_product', COUNT(*)
FROM fact_sales f LEFT JOIN dim_product p ON f.product_key = p.product_key WHERE p.product_key IS NULL
UNION ALL
SELECT 'orphan_location', COUNT(*)
FROM fact_sales f LEFT JOIN dim_location l ON f.location_key = l.location_key WHERE l.location_key IS NULL
UNION ALL
SELECT 'orphan_shipping', COUNT(*)
FROM fact_sales f LEFT JOIN dim_shipping s ON f.shipping_key = s.shipping_key WHERE s.shipping_key IS NULL;

-- 4. Business rule & arithmetic checks (expected: 0 invalid rows unless noted)
SELECT 'negative_or_zero_quantity' AS check_name, COUNT(*) AS rows_flagged FROM fact_sales WHERE quantity <= 0
UNION ALL SELECT 'negative_or_zero_net_sales', COUNT(*) FROM fact_sales WHERE net_sales <= 0
UNION ALL SELECT 'ship_date_before_order_date', COUNT(*) FROM orders WHERE ship_date < order_date
UNION ALL SELECT 'net_sales_diff_gt_2_cents',   COUNT(*) FROM fact_sales WHERE ABS(net_sales - (gross_sales - discount_amount)) > 0.02
UNION ALL SELECT 'loss_making_items_info',      COUNT(*) FROM fact_sales WHERE profit < 0;

-- 5. Verify duplicate category names are preserved under distinct category_ids
SELECT category_name, COUNT(DISTINCT category_id) AS id_count, GROUP_CONCAT(DISTINCT department_name ORDER BY department_name) AS departments
FROM dim_product
GROUP BY category_name
HAVING COUNT(DISTINCT category_id) > 1;

-- 6. KPI reconciliation: Staging vs 3NF order_items vs Star Schema fact_sales
SELECT
    'stg_retail_sales' AS layer,
    COUNT(*) AS line_items,
    COUNT(DISTINCT order_id) AS distinct_orders,
    COUNT(DISTINCT customer_id) AS distinct_customers,
    ROUND(SUM(gross_sales), 2) AS total_gross_sales,
    ROUND(SUM(discount_amount), 2) AS total_discount,
    ROUND(SUM(net_sales), 2) AS total_net_sales,
    ROUND(SUM(profit), 2) AS total_profit,
    ROUND(SUM(net_sales) / NULLIF(COUNT(DISTINCT order_id), 0), 2) AS aov_all_orders
FROM stg_retail_sales
UNION ALL
SELECT
    '3nf_order_items',
    COUNT(*),
    COUNT(DISTINCT oi.order_id),
    COUNT(DISTINCT o.customer_id),
    ROUND(SUM(oi.gross_sales), 2),
    ROUND(SUM(oi.discount_amount), 2),
    ROUND(SUM(oi.net_sales), 2),
    ROUND(SUM(oi.profit), 2),
    ROUND(SUM(oi.net_sales) / NULLIF(COUNT(DISTINCT oi.order_id), 0), 2)
FROM order_items oi
INNER JOIN orders o ON oi.order_id = o.order_id
UNION ALL
SELECT
    'star_fact_sales',
    COUNT(*),
    COUNT(DISTINCT order_id),
    COUNT(DISTINCT customer_key),
    ROUND(SUM(gross_sales), 2),
    ROUND(SUM(discount_amount), 2),
    ROUND(SUM(net_sales), 2),
    ROUND(SUM(profit), 2),
    ROUND(SUM(net_sales) / NULLIF(COUNT(DISTINCT order_id), 0), 2)
FROM fact_sales;

-- 7. Valid-order KPI snapshot (excluding CANCELED & SUSPECTED_FRAUD)
SELECT
    'valid_orders_only' AS scope,
    COUNT(*) AS line_items,
    COUNT(DISTINCT order_id) AS valid_orders,
    COUNT(DISTINCT customer_key) AS active_customers,
    ROUND(SUM(net_sales), 2) AS valid_net_sales,
    ROUND(SUM(profit), 2) AS valid_profit,
    ROUND(SUM(profit) / NULLIF(SUM(net_sales), 0) * 100, 2) AS profit_margin_pct,
    ROUND(SUM(net_sales) / NULLIF(COUNT(DISTINCT order_id), 0), 2) AS valid_aov
FROM vw_valid_sales;
