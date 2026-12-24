-- ============================================================================
-- Retail Sales — Advanced Data Analysis
-- File: sql/schema.sql
-- Target RDBMS: MySQL 8.0+
-- Purpose: Create database and staging table matching cleaned CSV output.
-- Notes:
--   - Credentials are NEVER hardcoded here; configure via .env and scripts/etl.py.
--   - Uses utf8mb4 so accented international city/state/country names load cleanly.
--   - Monetary values use DECIMAL (exact fixed-point), never FLOAT/DOUBLE.
-- ============================================================================

CREATE DATABASE IF NOT EXISTS retail_sales_analytics
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE retail_sales_analytics;

-- Drop & recreate staging cleanly before each full ETL batch load.
DROP TABLE IF EXISTS stg_retail_sales;

CREATE TABLE stg_retail_sales (
    order_item_id               BIGINT          NOT NULL,
    order_id                    BIGINT          NOT NULL,
    order_date                  DATETIME        NOT NULL,
    ship_date                   DATETIME        NOT NULL,
    shipping_days_actual        INT             NOT NULL,
    shipping_days_scheduled     INT             NOT NULL,
    ship_mode                   VARCHAR(40)     NOT NULL,
    delivery_status             VARCHAR(40)     NOT NULL,
    late_delivery_risk          TINYINT(1)      NOT NULL,
    order_status                VARCHAR(40)     NOT NULL,
    payment_type                VARCHAR(20)     NOT NULL,
    customer_id                 BIGINT          NOT NULL,
    customer_first_name         VARCHAR(100)    NOT NULL,
    customer_last_name          VARCHAR(100)    NOT NULL,
    customer_segment            VARCHAR(40)     NOT NULL,
    customer_city               VARCHAR(100)    NOT NULL,
    customer_state              VARCHAR(40)     NOT NULL,
    customer_street             VARCHAR(200)    NULL,
    customer_zipcode            VARCHAR(20)     NULL,
    customer_country            VARCHAR(80)     NOT NULL,
    store_latitude              DECIMAL(10, 6)  NULL,
    store_longitude             DECIMAL(10, 6)  NULL,
    market                      VARCHAR(40)     NOT NULL,
    order_region                VARCHAR(60)     NOT NULL,
    order_country               VARCHAR(100)    NOT NULL,
    order_state                 VARCHAR(100)    NOT NULL,
    order_city                  VARCHAR(120)    NOT NULL,
    order_zipcode               VARCHAR(20)     NULL,
    department_id               INT             NOT NULL,
    department_name             VARCHAR(80)     NOT NULL,
    category_id                 INT             NOT NULL,
    category_name               VARCHAR(100)    NOT NULL,
    product_id                  INT             NOT NULL,
    product_name                VARCHAR(200)    NOT NULL,
    product_unit_price          DECIMAL(12, 4)  NOT NULL,
    product_image_url           VARCHAR(500)    NULL,
    quantity                    INT             NOT NULL,
    gross_sales                 DECIMAL(14, 4)  NOT NULL,
    discount_amount             DECIMAL(14, 4)  NOT NULL,
    discount_rate_reported      DECIMAL(8, 6)   NOT NULL,
    net_sales                   DECIMAL(14, 4)  NOT NULL,
    profit                      DECIMAL(14, 4)  NOT NULL,
    profit_ratio_reported       DECIMAL(10, 6)  NULL,
    is_valid_order              TINYINT(1)      NOT NULL,
    is_order_zipcode_missing    TINYINT(1)      NOT NULL,
    customer_row_shifted_flag   TINYINT(1)      NOT NULL,
    is_any_iqr_outlier          TINYINT(1)      NOT NULL,
    is_any_z_outlier            TINYINT(1)      NOT NULL,
    PRIMARY KEY (order_item_id),
    KEY idx_stg_order_id (order_id),
    KEY idx_stg_order_date (order_date),
    KEY idx_stg_customer_id (customer_id),
    KEY idx_stg_product_id (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
