-- ============================================================================
-- Retail Sales — Advanced Data Analysis
-- File: sql/normalization.sql
-- Target RDBMS: MySQL 8.0+
-- Purpose: Normalized 3NF operational-style schema populated from stg_retail_sales.
-- Key Design Decisions:
--   - category_name is NOT globally unique (category_id 13 = Footwear/Electronics,
--     category_id 37 = Outdoors/Electronics); uniqueness is (department_id, category_name).
--   - order_id is NOT unique per line item (1..5 items per order); order_items uses
--     order_item_id as PK and (order_id, product_id) is indexed for basket queries.
--   - locations uses order_zipcode_key ('' for NULL) so composite UNIQUE prevents duplicates.
--   - Load statements are idempotent via INSERT ... ON DUPLICATE KEY UPDATE / IGNORE.
-- ============================================================================

USE retail_sales_analytics;

-- 1. Departments
CREATE TABLE IF NOT EXISTS departments (
    department_id       INT             NOT NULL,
    department_name     VARCHAR(80)     NOT NULL,
    PRIMARY KEY (department_id),
    UNIQUE KEY uq_departments_name (department_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Categories (belongs to one Department)
CREATE TABLE IF NOT EXISTS categories (
    category_id         INT             NOT NULL,
    department_id       INT             NOT NULL,
    category_name       VARCHAR(100)    NOT NULL,
    PRIMARY KEY (category_id),
    UNIQUE KEY uq_categories_dept_name (department_id, category_name),
    CONSTRAINT fk_categories_department
        FOREIGN KEY (department_id) REFERENCES departments (department_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Products (belongs to one Category)
CREATE TABLE IF NOT EXISTS products (
    product_id          INT             NOT NULL,
    category_id         INT             NOT NULL,
    product_name        VARCHAR(200)    NOT NULL,
    product_unit_price  DECIMAL(12, 4)  NOT NULL CHECK (product_unit_price >= 0),
    product_image_url   VARCHAR(500)    NULL,
    PRIMARY KEY (product_id),
    KEY idx_products_category (category_id),
    CONSTRAINT fk_products_category
        FOREIGN KEY (category_id) REFERENCES categories (category_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Customers (functional dependency verified: 0 conflicts per customer_id)
CREATE TABLE IF NOT EXISTS customers (
    customer_id         BIGINT          NOT NULL,
    customer_first_name VARCHAR(100)    NOT NULL,
    customer_last_name  VARCHAR(100)    NOT NULL,
    customer_segment    VARCHAR(40)     NOT NULL,
    customer_city       VARCHAR(100)    NOT NULL,
    customer_state      VARCHAR(40)     NOT NULL,
    customer_country    VARCHAR(80)     NOT NULL,
    customer_zipcode    VARCHAR(20)     NULL,
    customer_street     VARCHAR(200)    NULL,
    PRIMARY KEY (customer_id),
    KEY idx_customers_segment (customer_segment),
    KEY idx_customers_state (customer_state)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Destination Locations (unique global shipping destination hierarchy)
CREATE TABLE IF NOT EXISTS locations (
    location_id         INT             NOT NULL AUTO_INCREMENT,
    market              VARCHAR(40)     NOT NULL,
    order_region        VARCHAR(60)     NOT NULL,
    order_country       VARCHAR(100)    NOT NULL,
    order_state         VARCHAR(100)    NOT NULL,
    order_city          VARCHAR(120)    NOT NULL,
    order_zipcode       VARCHAR(20)     NULL,
    order_zipcode_key   VARCHAR(20)     NOT NULL DEFAULT '',
    PRIMARY KEY (location_id),
    UNIQUE KEY uq_locations_natural (
        market, order_region, order_country, order_state, order_city, order_zipcode_key
    ),
    KEY idx_locations_market_region (market, order_region),
    KEY idx_locations_country (order_country)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Orders Header (grain: 1 row per order_id)
CREATE TABLE IF NOT EXISTS orders (
    order_id                BIGINT          NOT NULL,
    customer_id             BIGINT          NOT NULL,
    location_id             INT             NOT NULL,
    order_date              DATETIME        NOT NULL,
    ship_date               DATETIME        NOT NULL,
    ship_mode               VARCHAR(40)     NOT NULL,
    shipping_days_actual    INT             NOT NULL CHECK (shipping_days_actual >= 0),
    shipping_days_scheduled INT             NOT NULL CHECK (shipping_days_scheduled >= 0),
    delivery_status         VARCHAR(40)     NOT NULL,
    late_delivery_risk      TINYINT(1)      NOT NULL,
    order_status            VARCHAR(40)     NOT NULL,
    payment_type            VARCHAR(20)     NOT NULL,
    is_valid_order          TINYINT(1)      NOT NULL,
    store_latitude          DECIMAL(10, 6)  NULL,
    store_longitude         DECIMAL(10, 6)  NULL,
    PRIMARY KEY (order_id),
    KEY idx_orders_customer (customer_id),
    KEY idx_orders_location (location_id),
    KEY idx_orders_date (order_date),
    KEY idx_orders_status_valid (order_status, is_valid_order),
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_orders_location
        FOREIGN KEY (location_id) REFERENCES locations (location_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Order Items (grain: 1 row per order_item_id)
CREATE TABLE IF NOT EXISTS order_items (
    order_item_id           BIGINT          NOT NULL,
    order_id                BIGINT          NOT NULL,
    product_id              INT             NOT NULL,
    quantity                INT             NOT NULL CHECK (quantity > 0),
    gross_sales             DECIMAL(14, 4)  NOT NULL CHECK (gross_sales >= 0),
    discount_amount         DECIMAL(14, 4)  NOT NULL CHECK (discount_amount >= 0),
    discount_rate_reported  DECIMAL(8, 6)   NOT NULL,
    net_sales               DECIMAL(14, 4)  NOT NULL CHECK (net_sales >= 0),
    profit                  DECIMAL(14, 4)  NOT NULL,
    profit_ratio_reported   DECIMAL(10, 6)  NULL,
    is_loss_making          TINYINT(1)      NOT NULL,
    is_any_iqr_outlier      TINYINT(1)      NOT NULL,
    is_any_z_outlier        TINYINT(1)      NOT NULL,
    PRIMARY KEY (order_item_id),
    KEY idx_items_order_product (order_id, product_id),
    KEY idx_items_product (product_id),
    CONSTRAINT fk_order_items_order
        FOREIGN KEY (order_id) REFERENCES orders (order_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_order_items_product
        FOREIGN KEY (product_id) REFERENCES products (product_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- Idempotent ETL Load from stg_retail_sales -> 3NF Operational Tables
-- Wrap execution in a transaction inside scripts/etl.py or MySQL client.
-- ============================================================================

INSERT INTO departments (department_id, department_name)
SELECT DISTINCT department_id, department_name
FROM stg_retail_sales
ON DUPLICATE KEY UPDATE
    department_name = VALUES(department_name);

INSERT INTO categories (category_id, department_id, category_name)
SELECT DISTINCT category_id, department_id, category_name
FROM stg_retail_sales
ON DUPLICATE KEY UPDATE
    department_id = VALUES(department_id),
    category_name = VALUES(category_name);

INSERT INTO products (product_id, category_id, product_name, product_unit_price, product_image_url)
SELECT DISTINCT product_id, category_id, product_name, product_unit_price, product_image_url
FROM stg_retail_sales
ON DUPLICATE KEY UPDATE
    category_id = VALUES(category_id),
    product_name = VALUES(product_name),
    product_unit_price = VALUES(product_unit_price),
    product_image_url = VALUES(product_image_url);

INSERT INTO customers (
    customer_id, customer_first_name, customer_last_name, customer_segment,
    customer_city, customer_state, customer_country, customer_zipcode, customer_street
)
SELECT
    customer_id,
    MAX(customer_first_name),
    MAX(customer_last_name),
    MAX(customer_segment),
    MAX(customer_city),
    MAX(customer_state),
    MAX(customer_country),
    MAX(customer_zipcode),
    MAX(customer_street)
FROM stg_retail_sales
GROUP BY customer_id
ON DUPLICATE KEY UPDATE
    customer_first_name = VALUES(customer_first_name),
    customer_last_name  = VALUES(customer_last_name),
    customer_segment    = VALUES(customer_segment),
    customer_city       = VALUES(customer_city),
    customer_state      = VALUES(customer_state),
    customer_country    = VALUES(customer_country),
    customer_zipcode    = VALUES(customer_zipcode),
    customer_street     = VALUES(customer_street);

INSERT IGNORE INTO locations (
    market, order_region, order_country, order_state, order_city, order_zipcode, order_zipcode_key
)
SELECT DISTINCT
    market, order_region, order_country, order_state, order_city,
    order_zipcode, COALESCE(order_zipcode, '')
FROM stg_retail_sales;

INSERT INTO orders (
    order_id, customer_id, location_id, order_date, ship_date,
    ship_mode, shipping_days_actual, shipping_days_scheduled,
    delivery_status, late_delivery_risk, order_status, payment_type,
    is_valid_order, store_latitude, store_longitude
)
SELECT
    s.order_id,
    MAX(s.customer_id),
    MAX(l.location_id),
    MIN(s.order_date),
    MIN(s.ship_date),
    MAX(s.ship_mode),
    MAX(s.shipping_days_actual),
    MAX(s.shipping_days_scheduled),
    MAX(s.delivery_status),
    MAX(s.late_delivery_risk),
    MAX(s.order_status),
    MAX(s.payment_type),
    MAX(s.is_valid_order),
    MAX(s.store_latitude),
    MAX(s.store_longitude)
FROM stg_retail_sales AS s
INNER JOIN locations AS l
    ON  l.market            = s.market
    AND l.order_region      = s.order_region
    AND l.order_country     = s.order_country
    AND l.order_state       = s.order_state
    AND l.order_city        = s.order_city
    AND l.order_zipcode_key = COALESCE(s.order_zipcode, '')
GROUP BY s.order_id
ON DUPLICATE KEY UPDATE
    order_status       = VALUES(order_status),
    delivery_status    = VALUES(delivery_status),
    late_delivery_risk = VALUES(late_delivery_risk),
    is_valid_order     = VALUES(is_valid_order);

INSERT INTO order_items (
    order_item_id, order_id, product_id, quantity,
    gross_sales, discount_amount, discount_rate_reported,
    net_sales, profit, profit_ratio_reported,
    is_loss_making, is_any_iqr_outlier, is_any_z_outlier
)
SELECT
    order_item_id,
    order_id,
    product_id,
    quantity,
    gross_sales,
    discount_amount,
    discount_rate_reported,
    net_sales,
    profit,
    profit_ratio_reported,
    CASE WHEN profit < 0 THEN 1 ELSE 0 END,
    is_any_iqr_outlier,
    is_any_z_outlier
FROM stg_retail_sales
ON DUPLICATE KEY UPDATE
    quantity         = VALUES(quantity),
    gross_sales      = VALUES(gross_sales),
    discount_amount  = VALUES(discount_amount),
    net_sales        = VALUES(net_sales),
    profit           = VALUES(profit),
    is_loss_making   = VALUES(is_loss_making);
