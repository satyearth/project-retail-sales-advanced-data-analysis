-- ============================================================================
-- Retail Sales — Advanced Data Analysis
-- File: sql/star_schema.sql
-- Target RDBMS: MySQL 8.0+
-- Purpose: Dimensional Star Schema for BI / SQL / Excel / Power BI DAX reference.
--
-- EXPLICIT FACT TABLE GRAIN:
--   fact_sales has EXACTLY ONE ROW PER order_item_id (individual order line item).
--   Multiple rows may share the same order_id (1 to 5 items per order in 2015–2017;
--   1 item per order from Oct 2017–Jan 2018).
--   Therefore:
--     - Total Orders = COUNT(DISTINCT order_id)
--     - AOV          = SUM(net_sales) / COUNT(DISTINCT order_id)  (NOT AVG(net_sales)!)
-- ============================================================================

USE retail_sales_analytics;

-- 1. Date Dimension (role-playing for order_date_key & ship_date_key)
CREATE TABLE IF NOT EXISTS dim_date (
    date_key                INT             NOT NULL,   -- YYYYMMDD
    full_date               DATE            NOT NULL,
    year_num                INT             NOT NULL,
    quarter_num             INT             NOT NULL,
    year_quarter            VARCHAR(10)     NOT NULL,
    month_num               INT             NOT NULL,
    month_name              VARCHAR(15)     NOT NULL,
    month_short             CHAR(3)         NOT NULL,
    year_month_label        CHAR(7)         NOT NULL,
    day_of_month            INT             NOT NULL,
    day_of_week_num         INT             NOT NULL,   -- 1=Mon .. 7=Sun (ISO-style)
    day_of_week_name        VARCHAR(15)     NOT NULL,
    is_weekend              TINYINT(1)      NOT NULL,
    is_full_calendar_year   TINYINT(1)      NOT NULL,   -- 1 for 2015-2017, 0 for partial 2018
    PRIMARY KEY (date_key),
    UNIQUE KEY uq_dim_date_full (full_date),
    KEY idx_dim_date_ym (year_month_label),
    KEY idx_dim_date_yq (year_quarter)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Customer Dimension
CREATE TABLE IF NOT EXISTS dim_customer (
    customer_key        BIGINT          NOT NULL,
    customer_id         BIGINT          NOT NULL,
    customer_code       VARCHAR(24)     NOT NULL,
    customer_segment    VARCHAR(40)     NOT NULL,
    customer_city       VARCHAR(100)    NOT NULL,
    customer_state      VARCHAR(40)     NOT NULL,
    customer_country    VARCHAR(80)     NOT NULL,
    customer_zipcode    VARCHAR(20)     NULL,
    PRIMARY KEY (customer_key),
    UNIQUE KEY uq_dim_customer_id (customer_id),
    UNIQUE KEY uq_dim_customer_code (customer_code),
    KEY idx_dim_customer_segment (customer_segment)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Product Dimension (denormalized snowflake -> star for fast BI slicing)
CREATE TABLE IF NOT EXISTS dim_product (
    product_key         INT             NOT NULL,
    product_id          INT             NOT NULL,
    product_name        VARCHAR(200)    NOT NULL,
    category_id         INT             NOT NULL,
    category_name       VARCHAR(100)    NOT NULL,
    department_id       INT             NOT NULL,
    department_name     VARCHAR(80)     NOT NULL,
    category_full_label VARCHAR(190)    NOT NULL,   -- Disambiguates Footwear/Electronics vs Outdoors/Electronics
    list_unit_price     DECIMAL(12, 4)  NOT NULL,
    PRIMARY KEY (product_key),
    UNIQUE KEY uq_dim_product_id (product_id),
    KEY idx_dim_product_dept_cat (department_id, category_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Location Dimension
CREATE TABLE IF NOT EXISTS dim_location (
    location_key        INT             NOT NULL,
    market              VARCHAR(40)     NOT NULL,
    order_region        VARCHAR(60)     NOT NULL,
    order_country       VARCHAR(100)    NOT NULL,
    order_state         VARCHAR(100)    NOT NULL,
    order_city          VARCHAR(120)    NOT NULL,
    order_zipcode       VARCHAR(20)     NULL,
    PRIMARY KEY (location_key),
    KEY idx_dim_location_market_region (market, order_region),
    KEY idx_dim_location_country (order_country)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Shipping & Order-Attribute Conformed/Junk Dimension
CREATE TABLE IF NOT EXISTS dim_shipping (
    shipping_key        INT             NOT NULL AUTO_INCREMENT,
    ship_mode           VARCHAR(40)     NOT NULL,
    delivery_status     VARCHAR(40)     NOT NULL,
    payment_type        VARCHAR(20)     NOT NULL,
    order_status        VARCHAR(40)     NOT NULL,
    is_valid_order      TINYINT(1)      NOT NULL,
    PRIMARY KEY (shipping_key),
    UNIQUE KEY uq_dim_shipping_combo (
        ship_mode, delivery_status, payment_type, order_status, is_valid_order
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Fact Sales (grain: 1 row per order_item_id)
CREATE TABLE IF NOT EXISTS fact_sales (
    order_item_id           BIGINT          NOT NULL,
    order_id                BIGINT          NOT NULL,   -- Degenerate order identifier
    order_date_key          INT             NOT NULL,
    ship_date_key           INT             NOT NULL,
    customer_key            BIGINT          NOT NULL,
    product_key             INT             NOT NULL,
    location_key            INT             NOT NULL,
    shipping_key            INT             NOT NULL,
    quantity                INT             NOT NULL,
    gross_sales             DECIMAL(14, 4)  NOT NULL,
    discount_amount         DECIMAL(14, 4)  NOT NULL,
    discount_pct            DECIMAL(7, 2)   NULL,
    net_sales               DECIMAL(14, 4)  NOT NULL,
    profit                  DECIMAL(14, 4)  NOT NULL,
    profit_margin_pct       DECIMAL(8, 2)   NULL,
    shipping_days_actual    INT             NOT NULL,
    shipping_days_scheduled INT             NOT NULL,
    shipping_delay_days     INT             NOT NULL,
    late_delivery_risk      TINYINT(1)      NOT NULL,
    is_valid_order          TINYINT(1)      NOT NULL,
    is_loss_making          TINYINT(1)      NOT NULL,
    is_any_iqr_outlier      TINYINT(1)      NOT NULL,
    PRIMARY KEY (order_item_id),
    KEY idx_fact_order_id (order_id),
    KEY idx_fact_order_date (order_date_key),
    KEY idx_fact_ship_date (ship_date_key),
    KEY idx_fact_customer (customer_key),
    KEY idx_fact_product (product_key),
    KEY idx_fact_location (location_key),
    KEY idx_fact_shipping (shipping_key),
    KEY idx_fact_valid_date (is_valid_order, order_date_key),
    CONSTRAINT fk_fact_order_date  FOREIGN KEY (order_date_key) REFERENCES dim_date (date_key),
    CONSTRAINT fk_fact_ship_date   FOREIGN KEY (ship_date_key)  REFERENCES dim_date (date_key),
    CONSTRAINT fk_fact_customer    FOREIGN KEY (customer_key)   REFERENCES dim_customer (customer_key),
    CONSTRAINT fk_fact_product     FOREIGN KEY (product_key)    REFERENCES dim_product (product_key),
    CONSTRAINT fk_fact_location    FOREIGN KEY (location_key)   REFERENCES dim_location (location_key),
    CONSTRAINT fk_fact_shipping    FOREIGN KEY (shipping_key)   REFERENCES dim_shipping (shipping_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- Populate Star Schema from 3NF Operational Tables (idempotent)
-- ============================================================================

-- Populate dim_date across min(order_date)..max(ship_date) using MySQL 8 recursive CTE
SET @@cte_max_recursion_depth = 5000;

INSERT IGNORE INTO dim_date (
    date_key, full_date, year_num, quarter_num, year_quarter,
    month_num, month_name, month_short, year_month_label, day_of_month,
    day_of_week_num, day_of_week_name, is_weekend, is_full_calendar_year
)
WITH RECURSIVE bounds AS (
    SELECT
        DATE(MIN(order_date)) AS start_date,
        DATE(GREATEST(MAX(order_date), MAX(ship_date))) AS end_date
    FROM orders
),
calendar AS (
    SELECT start_date AS dt FROM bounds
    UNION ALL
    SELECT DATE_ADD(dt, INTERVAL 1 DAY)
    FROM calendar
    CROSS JOIN bounds
    WHERE dt < end_date
)
SELECT
    CAST(DATE_FORMAT(dt, '%Y%m%d') AS UNSIGNED) AS date_key,
    dt AS full_date,
    YEAR(dt) AS year_num,
    QUARTER(dt) AS quarter_num,
    CONCAT(YEAR(dt), '-Q', QUARTER(dt)) AS year_quarter,
    MONTH(dt) AS month_num,
    MONTHNAME(dt) AS month_name,
    DATE_FORMAT(dt, '%b') AS month_short,
    DATE_FORMAT(dt, '%Y-%m') AS year_month_label,
    DAY(dt) AS day_of_month,
    WEEKDAY(dt) + 1 AS day_of_week_num,
    DAYNAME(dt) AS day_of_week_name,
    CASE WHEN WEEKDAY(dt) IN (5, 6) THEN 1 ELSE 0 END AS is_weekend,
    CASE WHEN YEAR(dt) IN (2015, 2016, 2017) THEN 1 ELSE 0 END AS is_full_calendar_year
FROM calendar;

INSERT INTO dim_customer (
    customer_key, customer_id, customer_code, customer_segment,
    customer_city, customer_state, customer_country, customer_zipcode
)
SELECT
    customer_id,
    customer_id,
    customer_code,
    customer_segment,
    customer_city,
    customer_state,
    customer_country,
    customer_zipcode
FROM customers
ON DUPLICATE KEY UPDATE
    customer_code    = VALUES(customer_code),
    customer_segment = VALUES(customer_segment),
    customer_city    = VALUES(customer_city),
    customer_state   = VALUES(customer_state),
    customer_country = VALUES(customer_country),
    customer_zipcode = VALUES(customer_zipcode);

INSERT INTO dim_product (
    product_key, product_id, product_name, category_id, category_name,
    department_id, department_name, category_full_label, list_unit_price
)
SELECT
    p.product_id,
    p.product_id,
    p.product_name,
    c.category_id,
    c.category_name,
    d.department_id,
    d.department_name,
    CONCAT(d.department_name, ' / ', c.category_name),
    p.product_unit_price
FROM products AS p
INNER JOIN categories AS c ON p.category_id = c.category_id
INNER JOIN departments AS d ON c.department_id = d.department_id
ON DUPLICATE KEY UPDATE
    product_name        = VALUES(product_name),
    category_id         = VALUES(category_id),
    category_name       = VALUES(category_name),
    department_id       = VALUES(department_id),
    department_name     = VALUES(department_name),
    category_full_label = VALUES(category_full_label),
    list_unit_price     = VALUES(list_unit_price);

INSERT INTO dim_location (
    location_key, market, order_region, order_country, order_state, order_city, order_zipcode
)
SELECT
    location_id, market, order_region, order_country, order_state, order_city, order_zipcode
FROM locations
ON DUPLICATE KEY UPDATE
    market        = VALUES(market),
    order_region  = VALUES(order_region),
    order_country = VALUES(order_country),
    order_state   = VALUES(order_state),
    order_city    = VALUES(order_city),
    order_zipcode = VALUES(order_zipcode);

INSERT IGNORE INTO dim_shipping (
    ship_mode, delivery_status, payment_type, order_status, is_valid_order
)
SELECT DISTINCT
    ship_mode, delivery_status, payment_type, order_status, is_valid_order
FROM orders;

INSERT INTO fact_sales (
    order_item_id, order_id, order_date_key, ship_date_key,
    customer_key, product_key, location_key, shipping_key,
    quantity, gross_sales, discount_amount, discount_pct,
    net_sales, profit, profit_margin_pct,
    shipping_days_actual, shipping_days_scheduled, shipping_delay_days,
    late_delivery_risk, is_valid_order, is_loss_making, is_any_iqr_outlier
)
SELECT
    oi.order_item_id,
    oi.order_id,
    CAST(DATE_FORMAT(o.order_date, '%Y%m%d') AS UNSIGNED) AS order_date_key,
    CAST(DATE_FORMAT(o.ship_date,  '%Y%m%d') AS UNSIGNED) AS ship_date_key,
    o.customer_id AS customer_key,
    oi.product_id AS product_key,
    o.location_id AS location_key,
    ds.shipping_key,
    oi.quantity,
    oi.gross_sales,
    oi.discount_amount,
    CASE WHEN oi.gross_sales > 0 THEN ROUND(oi.discount_amount / oi.gross_sales * 100, 2) ELSE NULL END,
    oi.net_sales,
    oi.profit,
    CASE WHEN oi.net_sales > 0 THEN ROUND(oi.profit / oi.net_sales * 100, 2) ELSE NULL END,
    o.shipping_days_actual,
    o.shipping_days_scheduled,
    o.shipping_days_actual - o.shipping_days_scheduled AS shipping_delay_days,
    o.late_delivery_risk,
    o.is_valid_order,
    oi.is_loss_making,
    oi.is_any_iqr_outlier
FROM order_items AS oi
INNER JOIN orders AS o ON oi.order_id = o.order_id
INNER JOIN dim_shipping AS ds
    ON  ds.ship_mode       = o.ship_mode
    AND ds.delivery_status = o.delivery_status
    AND ds.payment_type    = o.payment_type
    AND ds.order_status    = o.order_status
    AND ds.is_valid_order  = o.is_valid_order
ON DUPLICATE KEY UPDATE
    net_sales         = VALUES(net_sales),
    profit            = VALUES(profit),
    shipping_key      = VALUES(shipping_key),
    is_valid_order    = VALUES(is_valid_order),
    profit_margin_pct = VALUES(profit_margin_pct);

-- Analytical Views
CREATE OR REPLACE VIEW vw_valid_sales AS
SELECT *
FROM fact_sales
WHERE is_valid_order = 1;

CREATE OR REPLACE VIEW vw_order_summary AS
SELECT
    f.order_id,
    f.order_date_key,
    f.ship_date_key,
    f.customer_key,
    f.location_key,
    f.shipping_key,
    f.is_valid_order,
    COUNT(*)                AS line_item_count,
    SUM(f.quantity)         AS order_total_quantity,
    SUM(f.gross_sales)      AS order_gross_sales,
    SUM(f.discount_amount)  AS order_discount_amount,
    SUM(f.net_sales)        AS order_net_sales,
    SUM(f.profit)           AS order_profit,
    MAX(f.late_delivery_risk) AS order_late_delivery_risk
FROM fact_sales AS f
GROUP BY
    f.order_id, f.order_date_key, f.ship_date_key,
    f.customer_key, f.location_key, f.shipping_key, f.is_valid_order;
