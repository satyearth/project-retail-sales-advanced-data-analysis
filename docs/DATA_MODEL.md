# Database model

The [loader](../scripts/etl.py) reads the cleaned CSV into staging. Seven normalized tables store orders and their related records. The star schema joins each sales line to five dimensions for analysis. SQLite mirrors the model for local checks.

```mermaid
flowchart LR
    RAW["data/raw/DataCoSupplyChainDataset.csv (180,519 rows x 53 cols)"]
    CLN["scripts/cleaning.py -> retail_sales_cleaned.csv (180,519 x 60)"]
    STG["stg_retail_sales (Staging Layer)"]
    NF["3NF Operational Layer (7 tables)"]
    STAR["Analytical Star Schema (5 dims + 1 fact + 2 views)"]
    VAL["sql/validation.sql (PK/FK & KPI Reconciliation)"]

    RAW --> CLN --> STG --> NF --> STAR --> VAL
```

## Operational tables

The [normalized schema](../sql/normalization.sql) stores each order once in `orders`. An order has one to five lines in `order_items`. The diagram shows the keys and selected attributes.

```mermaid
erDiagram
    departments ||--o{ categories : contains
    categories ||--o{ products : classifies
    customers ||--o{ orders : places
    locations ||--o{ orders : destination
    orders ||--o{ order_items : includes
    products ||--o{ order_items : ordered_as

    departments {
        int department_id PK
        varchar department_name UK
    }
    categories {
        int category_id PK
        int department_id FK
        varchar category_name
    }
    products {
        int product_id PK
        int category_id FK
        varchar product_name
        decimal product_unit_price
    }
    customers {
        bigint customer_id PK
        varchar customer_segment
        varchar customer_city
        varchar customer_state
        varchar customer_country
    }
    locations {
        int location_id PK
        varchar market
        varchar order_region
        varchar order_country
        varchar order_state
        varchar order_city
        varchar order_zipcode_key
    }
    orders {
        bigint order_id PK
        bigint customer_id FK
        int location_id FK
        datetime order_date
        datetime ship_date
        varchar ship_mode
        varchar order_status
        tinyint is_valid_order
    }
    order_items {
        bigint order_item_id PK
        bigint order_id FK
        int product_id FK
        int quantity
        decimal gross_sales
        decimal discount_amount
        decimal net_sales
        decimal profit
    }
```

- `UNIQUE(department_id, category_name)` keeps the two Electronics categories separate. Footwear (13) has 1,127 source lines and Outdoors (37) has 2,029.
- `order_zipcode_key` uses `COALESCE(order_zipcode, '')` so missing ZIP codes cannot create duplicate locations during reloads.
- Checks found one segment and address profile per customer ID and one category, department and price per product ID. Customer records use `customer_code`.
- MySQL stores money as `DECIMAL(14,4)` or `DECIMAL(12,4)`. See the [rounding differences](VERIFICATION.md).

## Reporting tables

The [star schema](../sql/star_schema.sql) stores one row per `order_item_id`. Both dates reference the same calendar. Active and inactive describe the [Power BI relationships](POWER_BI_GUIDE.md).

```mermaid
erDiagram
    dim_date ||--o{ fact_sales : "order_date_key (active)"
    dim_date ||--o{ fact_sales : "ship_date_key (inactive)"
    dim_customer ||--o{ fact_sales : customer_key
    dim_product ||--o{ fact_sales : product_key
    dim_location ||--o{ fact_sales : location_key
    dim_shipping ||--o{ fact_sales : shipping_key
```

| Table | Role | Rows | Primary Key |
| --- | --- | ---: | --- |
| `stg_retail_sales` | Staging | 180,519 | `order_item_id` |
| `departments` | 3NF Master | 11 | `department_id` |
| `categories` | 3NF Master | 51 | `category_id` |
| `products` | 3NF Master | 118 | `product_id` |
| `customers` | 3NF Master | 20,652 | `customer_id` |
| `locations` | 3NF Master | 3,800 | `location_id` |
| `orders` | 3NF Header | 65,752 | `order_id` |
| `order_items` | 3NF Detail | 180,519 | `order_item_id` |
| `dim_date` | Dimension | 1,133 | `date_key` (`YYYYMMDD`) |
| `dim_customer` | Dimension | 20,652 | `customer_key` |
| `dim_product` | Dimension | 118 | `product_key` |
| `dim_location` | Dimension | 3,800 | `location_key` |
| `dim_shipping` | Shipping attributes | 64 | `shipping_key` |
| `fact_sales` | Fact | 180,519 | `order_item_id` |

`vw_valid_sales` keeps 172,765 lines with `is_valid_order = 1`. Count distinct `order_id` values to get 62,897 orders. `vw_order_summary` groups lines by order across all statuses. Apply the same validity filter before averaging `order_net_sales`.

## MySQL setup

Complete the [local setup](../README.md#local-setup) through cleaning. Copy [`.env.example`](../.env.example) to `.env`, set local credentials and keep `DB_NAME=retail_sales_analytics`. Keep `.env` private.

Run `python -m scripts.etl --target mysql --validate-sql` with MySQL 8.0 or later. The loader runs [schema.sql](../sql/schema.sql), which recreates staging, then loads the operational and reporting tables. The flag checks SQL files statically. Run [validation.sql](../sql/validation.sql) separately in MySQL before following the [SQL guide](SQL_GUIDE.md).
