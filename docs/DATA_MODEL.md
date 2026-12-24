# Database Architecture & Data Model Documentation

This project implements **three progressive data layers** using MySQL 8.0+ DDL ([`sql/schema.sql`](../sql/schema.sql), [`sql/normalization.sql`](../sql/normalization.sql), [`sql/star_schema.sql`](../sql/star_schema.sql)) plus a matching SQLite verification engine inside [`scripts/etl.py`](../scripts/etl.py).

## 1. Layered ETL Architecture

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

## 2. Explicit Fact-Table Grain

- **`fact_sales` grain:** **1 row per `order_item_id`** (individual order line item).
- **`orders` grain:** **1 row per `order_id`** (65,752 distinct orders; 1–5 items per order pre-Oct 2017, 1 item/order post-Oct 2017).
- **Critical implication:** Never assume `order_id` is unique inside `fact_sales` or `stg_retail_sales`. True order counts require `COUNT(DISTINCT order_id)` and true AOV requires `SUM(net_sales) / COUNT(DISTINCT order_id)`.

## 3. Normalized 3NF Operational Schema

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

### Verified Functional Dependencies & Design Decisions

1. **Duplicate Category Name Disambiguation:** `category_id = 13` (`Footwear / Electronics`, 1,127 rows) and `category_id = 37` (`Outdoors / Electronics`, 2,029 rows) share the name `"Electronics"`. Uniqueness is enforced as `UNIQUE(department_id, category_name)` rather than on `category_name` alone.
2. **NULL-Safe Composite Unique Key in `locations`:** Because `order_zipcode` is NULL for 86.2% of records (non-US orders), MySQL `UNIQUE` indexes would treat multiple NULLs as distinct. A non-null helper column `order_zipcode_key` (`COALESCE(order_zipcode, '')`) prevents duplicate location rows during repeatable ETL loads.
3. **Exact Monetary Types:** MySQL DDL uses `DECIMAL(14, 4)` and `DECIMAL(12, 4)` for sales, discounts, prices, and profit — never binary `FLOAT`/`DOUBLE`.
4. **Verified 0-Conflict Master Attributes:** Each `customer_id` maps uniquely to one segment/city/state/country/name; each `product_id` maps uniquely to one category, department, and unit price.

## 4. Analytical Star Schema

```mermaid
erDiagram
    dim_date ||--o{ fact_sales : "order_date_key (active)"
    dim_date ||--o{ fact_sales : "ship_date_key (inactive)"
    dim_customer ||--o{ fact_sales : customer_key
    dim_product ||--o{ fact_sales : product_key
    dim_location ||--o{ fact_sales : location_key
    dim_shipping ||--o{ fact_sales : shipping_key
```

| Table | Role | Row Count (Reconciled) | Primary Key |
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
| `dim_shipping` | Junk/Conformed Dim | 64 | `shipping_key` |
| `fact_sales` | Fact | 180,519 | `order_item_id` |

### Analytical Views
- **`vw_valid_sales`:** Filters `fact_sales` to `is_valid_order = 1` (172,765 line items, 62,897 distinct valid orders).
- **`vw_order_summary`:** Pre-aggregates `fact_sales` to 1 row per `order_id` for safe order-level AOV and basket analysis.

## 5. MySQL 8.0+ Setup & Verification Commands

Copy `.env.example` to `.env` with your local credentials (never commit `.env`), then execute:

```bash
python -m scripts.download_data --ensure-raw
python -m scripts.cleaning
python -m scripts.transformation
python -m scripts.etl --target mysql --validate-sql
```

Or run manually in MySQL CLI:

```bash
mysql -u "$DB_USER" -p < sql/schema.sql
# Load stg_retail_sales via scripts/etl.py (preferred) or LOAD DATA LOCAL INFILE
mysql -u "$DB_USER" -p retail_sales_analytics < sql/normalization.sql
mysql -u "$DB_USER" -p retail_sales_analytics < sql/star_schema.sql
mysql -u "$DB_USER" -p retail_sales_analytics < sql/validation.sql
```
