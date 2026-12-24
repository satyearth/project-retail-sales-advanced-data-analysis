"""Transactional ETL pipeline supporting MySQL 8.0+ and local SQLite verification."""

from __future__ import annotations

import argparse
import re
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

from scripts.config import (
    CLEANED_CSV_PATH,
    SQL_DIR,
    SQLITE_DB_PATH,
    get_db_config,
)

STAGING_COLUMNS = [
    "order_item_id", "order_id", "order_date", "ship_date",
    "shipping_days_actual", "shipping_days_scheduled", "ship_mode",
    "delivery_status", "late_delivery_risk", "order_status", "payment_type",
    "customer_id", "customer_code", "customer_segment",
    "customer_city", "customer_state", "customer_zipcode",
    "customer_country", "store_latitude", "store_longitude",
    "market", "order_region", "order_country", "order_state", "order_city",
    "order_zipcode", "department_id", "department_name", "category_id",
    "category_name", "product_id", "product_name", "product_unit_price",
    "product_image_url", "quantity", "gross_sales", "discount_amount",
    "discount_rate_reported", "net_sales", "profit", "profit_ratio_reported",
    "is_valid_order", "is_order_zipcode_missing", "customer_row_shifted_flag",
    "is_any_iqr_outlier", "is_any_z_outlier",
]


def prepare_staging_frame(cleaned_df: pd.DataFrame) -> pd.DataFrame:
    """Select and type-align columns matching sql/schema.sql staging table."""
    df = cleaned_df[STAGING_COLUMNS].copy()
    bool_cols = [
        "is_valid_order",
        "is_order_zipcode_missing",
        "customer_row_shifted_flag",
        "is_any_iqr_outlier",
        "is_any_z_outlier",
        "late_delivery_risk",
    ]
    for col in bool_cols:
        df[col] = df[col].astype(bool).astype(int)
    for col in ("order_date", "ship_date"):
        df[col] = pd.to_datetime(df[col]).dt.strftime("%Y-%m-%d %H:%M:%S")
    return df


def split_sql_statements(sql_text: str) -> list[str]:
    """Split a SQL script into statements while stripping full-line and inline -- comments."""
    cleaned_lines: list[str] = []
    for line in sql_text.splitlines():
        in_single = False
        cut = len(line)
        i = 0
        while i < len(line):
            ch = line[i]
            if ch == "'":
                if in_single and i + 1 < len(line) and line[i + 1] == "'":
                    i += 2
                    continue
                in_single = not in_single
            elif not in_single and ch == "-" and i + 1 < len(line) and line[i + 1] == "-":
                cut = i
                break
            i += 1
        trimmed = line[:cut].rstrip()
        if trimmed:
            cleaned_lines.append(trimmed)
    body = "\n".join(cleaned_lines)
    return [stmt.strip() for stmt in body.split(";") if stmt.strip()]


def validate_sql_files(sql_dir: Path = SQL_DIR) -> dict[str, Any]:
    """Run static validation across sql/*.sql scripts without needing a live MySQL server."""
    required_files = [
        "schema.sql",
        "normalization.sql",
        "star_schema.sql",
        "analytics.sql",
        "validation.sql",
    ]
    results: dict[str, Any] = {"files": {}, "errors": []}
    secret_pattern = re.compile(r"(password\s*=\s*['\"][^'\"]+['\"]|IDENTIFIED\s+BY\s+['\"][^'\"]+['\"])", re.I)

    for fname in required_files:
        path = sql_dir / fname
        if not path.exists():
            results["errors"].append(f"Missing required SQL file: {fname}")
            continue
        content = path.read_text(encoding="utf-8")
        stmts = split_sql_statements(content)
        # Check balanced parentheses outside single-quoted literals
        no_strings = re.sub(r"'(?:''|[^'])*'", "''", content)
        no_comments = "\n".join(
            ln.split("--")[0] for ln in no_strings.splitlines()
        )
        paren_diff = no_comments.count("(") - no_comments.count(")")
        has_secret = bool(secret_pattern.search(content))

        file_info: dict[str, Any] = {
            "statements": len(stmts),
            "bytes": path.stat().st_size,
            "balanced_parens": paren_diff == 0,
            "hardcoded_secret_detected": has_secret,
        }
        if paren_diff != 0:
            results["errors"].append(f"Unbalanced parentheses in {fname}: diff={paren_diff}")
        if has_secret:
            results["errors"].append(f"Potential hardcoded password detected in {fname}")

        if fname == "analytics.sql":
            q_ids = re.findall(r"^--\s*(Q\d{2}):", content, flags=re.M)
            file_info["query_count"] = len(q_ids)
            file_info["unique_query_ids"] = len(set(q_ids))
            if len(q_ids) != len(set(q_ids)):
                results["errors"].append("Duplicate query IDs found in analytics.sql")

        results["files"][fname] = file_info

    # Verify all fact/dim tables referenced in analytics.sql exist in star_schema.sql / normalization.sql
    ddl_text = (
        (sql_dir / "normalization.sql").read_text(encoding="utf-8")
        + "\n"
        + (sql_dir / "star_schema.sql").read_text(encoding="utf-8")
    )
    declared_tables = set(
        re.findall(r"CREATE\s+(?:OR\s+REPLACE\s+)?(?:TABLE|VIEW)\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)", ddl_text, flags=re.I)
    )
    analytics_text = (sql_dir / "analytics.sql").read_text(encoding="utf-8")
    analytics_no_comments = "\n".join(
        line.split("--")[0] for line in analytics_text.splitlines()
    )
    referenced = set(re.findall(r"\b(?:FROM|JOIN)\s+([a-z_][a-z0-9_]*)", analytics_no_comments, flags=re.I))
    # Exclude CTE names defined via `WITH name AS (` or `, name AS (`
    cte_names = set(re.findall(r"(?:\bWITH\s+(?:RECURSIVE\s+)?|,\s*)([a-z_][a-z0-9_]*)\s+AS\s*\(", analytics_no_comments, flags=re.I))
    # Exclude subquery aliases (`) AS alias`) and SQL keywords
    subq_keywords = {"select", "where", "dual"}
    unknown = sorted(t for t in referenced if t.lower() not in {x.lower() for x in (declared_tables | cte_names | subq_keywords)})
    results["declared_tables_and_views"] = sorted(declared_tables)
    results["unknown_table_references"] = unknown
    if unknown:
        results["errors"].append(f"Unknown table references in analytics.sql: {unknown}")

    results["valid"] = len(results["errors"]) == 0
    return results


def load_sqlite_warehouse(cleaned_df: pd.DataFrame, db_path: Path = SQLITE_DB_PATH) -> dict[str, Any]:
    """Build and verify the exact 3NF + Star Schema model in SQLite for local/CI verification."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    stg = prepare_staging_frame(cleaned_df)
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")

        # Staging load
        stg.to_sql("stg_retail_sales", conn, if_exists="replace", index=False)

        # 3NF operational tables
        conn.executescript(
            """
            CREATE TABLE departments (
                department_id   INTEGER PRIMARY KEY,
                department_name TEXT NOT NULL UNIQUE
            );
            CREATE TABLE categories (
                category_id   INTEGER PRIMARY KEY,
                department_id INTEGER NOT NULL,
                category_name TEXT NOT NULL,
                UNIQUE (department_id, category_name),
                FOREIGN KEY (department_id) REFERENCES departments (department_id)
            );
            CREATE TABLE products (
                product_id         INTEGER PRIMARY KEY,
                category_id        INTEGER NOT NULL,
                product_name       TEXT NOT NULL,
                product_unit_price REAL NOT NULL CHECK (product_unit_price >= 0),
                product_image_url  TEXT,
                FOREIGN KEY (category_id) REFERENCES categories (category_id)
            );
            CREATE TABLE customers (
                customer_id      INTEGER PRIMARY KEY,
                customer_code    TEXT NOT NULL UNIQUE,
                customer_segment TEXT NOT NULL,
                customer_city    TEXT NOT NULL,
                customer_state   TEXT NOT NULL,
                customer_country TEXT NOT NULL,
                customer_zipcode TEXT
            );
            CREATE TABLE locations (
                location_id       INTEGER PRIMARY KEY AUTOINCREMENT,
                market            TEXT NOT NULL,
                order_region      TEXT NOT NULL,
                order_country     TEXT NOT NULL,
                order_state       TEXT NOT NULL,
                order_city        TEXT NOT NULL,
                order_zipcode     TEXT,
                order_zipcode_key TEXT NOT NULL DEFAULT '',
                UNIQUE (market, order_region, order_country, order_state, order_city, order_zipcode_key)
            );
            CREATE TABLE orders (
                order_id                INTEGER PRIMARY KEY,
                customer_id             INTEGER NOT NULL,
                location_id             INTEGER NOT NULL,
                order_date              TEXT NOT NULL,
                ship_date               TEXT NOT NULL,
                ship_mode               TEXT NOT NULL,
                shipping_days_actual    INTEGER NOT NULL CHECK (shipping_days_actual >= 0),
                shipping_days_scheduled INTEGER NOT NULL CHECK (shipping_days_scheduled >= 0),
                delivery_status         TEXT NOT NULL,
                late_delivery_risk      INTEGER NOT NULL,
                order_status            TEXT NOT NULL,
                payment_type            TEXT NOT NULL,
                is_valid_order          INTEGER NOT NULL,
                store_latitude          REAL,
                store_longitude         REAL,
                FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
                FOREIGN KEY (location_id) REFERENCES locations (location_id)
            );
            CREATE TABLE order_items (
                order_item_id          INTEGER PRIMARY KEY,
                order_id               INTEGER NOT NULL,
                product_id             INTEGER NOT NULL,
                quantity               INTEGER NOT NULL CHECK (quantity > 0),
                gross_sales            REAL NOT NULL CHECK (gross_sales >= 0),
                discount_amount        REAL NOT NULL CHECK (discount_amount >= 0),
                discount_rate_reported REAL NOT NULL,
                net_sales              REAL NOT NULL CHECK (net_sales >= 0),
                profit                 REAL NOT NULL,
                profit_ratio_reported  REAL,
                is_loss_making         INTEGER NOT NULL,
                is_any_iqr_outlier     INTEGER NOT NULL,
                is_any_z_outlier       INTEGER NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders (order_id),
                FOREIGN KEY (product_id) REFERENCES products (product_id)
            );
            """
        )

        # Populate 3NF idempotently inside a transaction
        with conn:
            conn.execute(
                "INSERT OR IGNORE INTO departments SELECT DISTINCT department_id, department_name FROM stg_retail_sales"
            )
            conn.execute(
                "INSERT OR IGNORE INTO categories SELECT DISTINCT category_id, department_id, category_name FROM stg_retail_sales"
            )
            conn.execute(
                """INSERT OR IGNORE INTO products
                   SELECT DISTINCT product_id, category_id, product_name, product_unit_price, product_image_url
                   FROM stg_retail_sales"""
            )
            conn.execute(
                """INSERT OR IGNORE INTO customers
                   SELECT customer_id, MAX(customer_code), MAX(customer_segment),
                          MAX(customer_city), MAX(customer_state), MAX(customer_country), MAX(customer_zipcode)
                   FROM stg_retail_sales GROUP BY customer_id"""
            )
            conn.execute(
                """INSERT OR IGNORE INTO locations
                   (market, order_region, order_country, order_state, order_city, order_zipcode, order_zipcode_key)
                   SELECT DISTINCT market, order_region, order_country, order_state, order_city,
                          order_zipcode, COALESCE(order_zipcode, '')
                   FROM stg_retail_sales"""
            )
            conn.execute(
                """INSERT OR IGNORE INTO orders
                   SELECT s.order_id, MAX(s.customer_id), MAX(l.location_id), MIN(s.order_date), MIN(s.ship_date),
                          MAX(s.ship_mode), MAX(s.shipping_days_actual), MAX(s.shipping_days_scheduled),
                          MAX(s.delivery_status), MAX(s.late_delivery_risk), MAX(s.order_status),
                          MAX(s.payment_type), MAX(s.is_valid_order), MAX(s.store_latitude), MAX(s.store_longitude)
                   FROM stg_retail_sales AS s
                   INNER JOIN locations AS l
                       ON l.market = s.market AND l.order_region = s.order_region
                      AND l.order_country = s.order_country AND l.order_state = s.order_state
                      AND l.order_city = s.order_city AND l.order_zipcode_key = COALESCE(s.order_zipcode, '')
                   GROUP BY s.order_id"""
            )
            conn.execute(
                """INSERT OR IGNORE INTO order_items
                   SELECT order_item_id, order_id, product_id, quantity, gross_sales, discount_amount,
                          discount_rate_reported, net_sales, profit, profit_ratio_reported,
                          CASE WHEN profit < 0 THEN 1 ELSE 0 END, is_any_iqr_outlier, is_any_z_outlier
                   FROM stg_retail_sales"""
            )

        # Star schema tables
        conn.executescript(
            """
            CREATE TABLE dim_date (
                date_key              INTEGER PRIMARY KEY,
                full_date             TEXT NOT NULL UNIQUE,
                year_num              INTEGER NOT NULL,
                quarter_num           INTEGER NOT NULL,
                year_quarter          TEXT NOT NULL,
                month_num             INTEGER NOT NULL,
                month_name            TEXT NOT NULL,
                month_short           TEXT NOT NULL,
                year_month_label      TEXT NOT NULL,
                day_of_month          INTEGER NOT NULL,
                day_of_week_num       INTEGER NOT NULL,
                day_of_week_name      TEXT NOT NULL,
                is_weekend            INTEGER NOT NULL,
                is_full_calendar_year INTEGER NOT NULL
            );
            CREATE TABLE dim_customer (
                customer_key     INTEGER PRIMARY KEY,
                customer_id      INTEGER NOT NULL UNIQUE,
                customer_code    TEXT NOT NULL UNIQUE,
                customer_segment TEXT NOT NULL,
                customer_city    TEXT NOT NULL,
                customer_state   TEXT NOT NULL,
                customer_country TEXT NOT NULL,
                customer_zipcode TEXT
            );
            CREATE TABLE dim_product (
                product_key         INTEGER PRIMARY KEY,
                product_id          INTEGER NOT NULL UNIQUE,
                product_name        TEXT NOT NULL,
                category_id         INTEGER NOT NULL,
                category_name       TEXT NOT NULL,
                department_id       INTEGER NOT NULL,
                department_name     TEXT NOT NULL,
                category_full_label TEXT NOT NULL,
                list_unit_price     REAL NOT NULL
            );
            CREATE TABLE dim_location (
                location_key  INTEGER PRIMARY KEY,
                market        TEXT NOT NULL,
                order_region  TEXT NOT NULL,
                order_country TEXT NOT NULL,
                order_state   TEXT NOT NULL,
                order_city    TEXT NOT NULL,
                order_zipcode TEXT
            );
            CREATE TABLE dim_shipping (
                shipping_key    INTEGER PRIMARY KEY AUTOINCREMENT,
                ship_mode       TEXT NOT NULL,
                delivery_status TEXT NOT NULL,
                payment_type    TEXT NOT NULL,
                order_status    TEXT NOT NULL,
                is_valid_order  INTEGER NOT NULL,
                UNIQUE (ship_mode, delivery_status, payment_type, order_status, is_valid_order)
            );
            CREATE TABLE fact_sales (
                order_item_id           INTEGER PRIMARY KEY,
                order_id                INTEGER NOT NULL,
                order_date_key          INTEGER NOT NULL,
                ship_date_key           INTEGER NOT NULL,
                customer_key            INTEGER NOT NULL,
                product_key             INTEGER NOT NULL,
                location_key            INTEGER NOT NULL,
                shipping_key            INTEGER NOT NULL,
                quantity                INTEGER NOT NULL,
                gross_sales             REAL NOT NULL,
                discount_amount         REAL NOT NULL,
                discount_pct            REAL,
                net_sales               REAL NOT NULL,
                profit                  REAL NOT NULL,
                profit_margin_pct       REAL,
                shipping_days_actual    INTEGER NOT NULL,
                shipping_days_scheduled INTEGER NOT NULL,
                shipping_delay_days     INTEGER NOT NULL,
                late_delivery_risk      INTEGER NOT NULL,
                is_valid_order          INTEGER NOT NULL,
                is_loss_making          INTEGER NOT NULL,
                is_any_iqr_outlier      INTEGER NOT NULL,
                FOREIGN KEY (order_date_key) REFERENCES dim_date (date_key),
                FOREIGN KEY (ship_date_key)  REFERENCES dim_date (date_key),
                FOREIGN KEY (customer_key)   REFERENCES dim_customer (customer_key),
                FOREIGN KEY (product_key)    REFERENCES dim_product (product_key),
                FOREIGN KEY (location_key)   REFERENCES dim_location (location_key),
                FOREIGN KEY (shipping_key)   REFERENCES dim_shipping (shipping_key)
            );
            CREATE INDEX idx_fact_order_id ON fact_sales (order_id);
            CREATE INDEX idx_fact_valid_date ON fact_sales (is_valid_order, order_date_key);
            """
        )

        # Build dim_date in pandas for exact month/day labels
        min_dt = pd.to_datetime(stg["order_date"]).min().normalize()
        max_dt = max(pd.to_datetime(stg["order_date"]).max(), pd.to_datetime(stg["ship_date"]).max()).normalize()
        dts = pd.date_range(min_dt, max_dt, freq="D")
        dim_date_df = pd.DataFrame({
            "date_key": dts.strftime("%Y%m%d").astype(int),
            "full_date": dts.strftime("%Y-%m-%d"),
            "year_num": dts.year,
            "quarter_num": dts.quarter,
            "year_quarter": dts.year.astype(str) + "-Q" + dts.quarter.astype(str),
            "month_num": dts.month,
            "month_name": dts.strftime("%B"),
            "month_short": dts.strftime("%b"),
            "year_month_label": dts.strftime("%Y-%m"),
            "day_of_month": dts.day,
            "day_of_week_num": dts.day_of_week + 1,
            "day_of_week_name": dts.strftime("%A"),
            "is_weekend": dts.day_of_week.isin([5, 6]).astype(int),
            "is_full_calendar_year": dts.year.isin([2015, 2016, 2017]).astype(int),
        })
        dim_date_df.to_sql("dim_date", conn, if_exists="append", index=False)

        with conn:
            conn.execute(
                """INSERT OR IGNORE INTO dim_customer
                   SELECT customer_id, customer_id, customer_code,
                          customer_segment, customer_city, customer_state, customer_country, customer_zipcode
                   FROM customers"""
            )
            conn.execute(
                """INSERT OR IGNORE INTO dim_product
                   SELECT p.product_id, p.product_id, p.product_name, c.category_id, c.category_name,
                          d.department_id, d.department_name, d.department_name || ' / ' || c.category_name,
                          p.product_unit_price
                   FROM products p
                   INNER JOIN categories c ON p.category_id = c.category_id
                   INNER JOIN departments d ON c.department_id = d.department_id"""
            )
            conn.execute(
                """INSERT OR IGNORE INTO dim_location
                   SELECT location_id, market, order_region, order_country, order_state, order_city, order_zipcode
                   FROM locations"""
            )
            conn.execute(
                """INSERT OR IGNORE INTO dim_shipping
                   (ship_mode, delivery_status, payment_type, order_status, is_valid_order)
                   SELECT DISTINCT ship_mode, delivery_status, payment_type, order_status, is_valid_order
                   FROM orders"""
            )
            conn.execute(
                """INSERT OR IGNORE INTO fact_sales
                   SELECT oi.order_item_id, oi.order_id,
                          CAST(REPLACE(SUBSTR(o.order_date, 1, 10), '-', '') AS INTEGER),
                          CAST(REPLACE(SUBSTR(o.ship_date, 1, 10), '-', '') AS INTEGER),
                          o.customer_id, oi.product_id, o.location_id, ds.shipping_key,
                          oi.quantity, oi.gross_sales, oi.discount_amount,
                          CASE WHEN oi.gross_sales > 0 THEN ROUND(oi.discount_amount / oi.gross_sales * 100.0, 2) ELSE NULL END,
                          oi.net_sales, oi.profit,
                          CASE WHEN oi.net_sales > 0 THEN ROUND(oi.profit / oi.net_sales * 100.0, 2) ELSE NULL END,
                          o.shipping_days_actual, o.shipping_days_scheduled,
                          o.shipping_days_actual - o.shipping_days_scheduled,
                          o.late_delivery_risk, o.is_valid_order, oi.is_loss_making, oi.is_any_iqr_outlier
                   FROM order_items oi
                   INNER JOIN orders o ON oi.order_id = o.order_id
                   INNER JOIN dim_shipping ds
                       ON ds.ship_mode = o.ship_mode
                      AND ds.delivery_status = o.delivery_status
                      AND ds.payment_type = o.payment_type
                      AND ds.order_status = o.order_status
                      AND ds.is_valid_order = o.is_valid_order"""
            )
            conn.execute("CREATE VIEW vw_valid_sales AS SELECT * FROM fact_sales WHERE is_valid_order = 1")
            conn.execute(
                """CREATE VIEW vw_order_summary AS
                   SELECT order_id, order_date_key, ship_date_key, customer_key, location_key,
                          shipping_key, is_valid_order, COUNT(*) AS line_item_count,
                          SUM(quantity) AS order_total_quantity, SUM(gross_sales) AS order_gross_sales,
                          SUM(discount_amount) AS order_discount_amount, SUM(net_sales) AS order_net_sales,
                          SUM(profit) AS order_profit, MAX(late_delivery_risk) AS order_late_delivery_risk
                   FROM fact_sales
                   GROUP BY order_id, order_date_key, ship_date_key, customer_key, location_key,
                            shipping_key, is_valid_order"""
            )

        # Reconcile counts & KPIs using explicit literal SQL (no string interpolation)
        count_queries = {
            "stg_retail_sales": "SELECT COUNT(*) FROM stg_retail_sales",
            "departments": "SELECT COUNT(*) FROM departments",
            "categories": "SELECT COUNT(*) FROM categories",
            "products": "SELECT COUNT(*) FROM products",
            "customers": "SELECT COUNT(*) FROM customers",
            "locations": "SELECT COUNT(*) FROM locations",
            "orders": "SELECT COUNT(*) FROM orders",
            "order_items": "SELECT COUNT(*) FROM order_items",
            "dim_date": "SELECT COUNT(*) FROM dim_date",
            "dim_customer": "SELECT COUNT(*) FROM dim_customer",
            "dim_product": "SELECT COUNT(*) FROM dim_product",
            "dim_location": "SELECT COUNT(*) FROM dim_location",
            "dim_shipping": "SELECT COUNT(*) FROM dim_shipping",
            "fact_sales": "SELECT COUNT(*) FROM fact_sales",
        }
        counts = {t: conn.execute(q).fetchone()[0] for t, q in count_queries.items()}
        fk_violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        kpi_sql = conn.execute(
            """SELECT COUNT(*), COUNT(DISTINCT order_id), COUNT(DISTINCT customer_key),
                      ROUND(SUM(gross_sales), 2), ROUND(SUM(discount_amount), 2),
                      ROUND(SUM(net_sales), 2), ROUND(SUM(profit), 2),
                      ROUND(SUM(net_sales) / COUNT(DISTINCT order_id), 2)
               FROM vw_valid_sales"""
        ).fetchone()
        kpi_stg = conn.execute(
            """SELECT COUNT(*), COUNT(DISTINCT order_id), COUNT(DISTINCT customer_id),
                      ROUND(SUM(gross_sales), 2), ROUND(SUM(discount_amount), 2),
                      ROUND(SUM(net_sales), 2), ROUND(SUM(profit), 2),
                      ROUND(SUM(net_sales) / COUNT(DISTINCT order_id), 2)
               FROM stg_retail_sales WHERE is_valid_order = 1"""
        ).fetchone()

        return {
            "target": "sqlite",
            "db_path": str(db_path),
            "table_counts": counts,
            "fk_violations": len(fk_violations),
            "reconciled": (counts["stg_retail_sales"] == counts["order_items"] == counts["fact_sales"]) and (kpi_sql == kpi_stg),
            "valid_kpis": {
                "line_items": kpi_sql[0],
                "valid_orders": kpi_sql[1],
                "active_customers": kpi_sql[2],
                "gross_sales": kpi_sql[3],
                "discount_amount": kpi_sql[4],
                "net_sales": kpi_sql[5],
                "profit": kpi_sql[6],
                "aov": kpi_sql[7],
            },
        }
    finally:
        conn.close()


def load_mysql_warehouse(cleaned_df: pd.DataFrame, sql_dir: Path = SQL_DIR) -> dict[str, Any]:
    """Load staging, 3NF operational tables, and star schema into a live MySQL 8.0+ server."""
    cfg = get_db_config()
    if not cfg["password"]:
        raise RuntimeError(
            "DB_PASSWORD is empty. Configure .env from .env.example before running --target mysql."
        )

    base_url = URL.create(
        "mysql+pymysql",
        username=str(cfg["user"]),
        password=str(cfg["password"]),
        host=str(cfg["host"]),
        port=int(cfg["port"]),
        query={"charset": str(cfg["charset"])},
    )
    server_engine = create_engine(base_url, future=True)
    with server_engine.begin() as conn:
        for stmt in split_sql_statements((sql_dir / "schema.sql").read_text(encoding="utf-8")):
            conn.execute(text(stmt))
    server_engine.dispose()

    db_url = base_url.set(database=str(cfg["database"]))
    engine = create_engine(db_url, future=True)
    stg = prepare_staging_frame(cleaned_df)
    stg.to_sql("stg_retail_sales", engine, if_exists="append", index=False, chunksize=5000)

    with engine.begin() as conn:
        for fname in ("normalization.sql", "star_schema.sql"):
            for stmt in split_sql_statements((sql_dir / fname).read_text(encoding="utf-8")):
                if stmt.upper().startswith("USE "):
                    continue
                conn.execute(text(stmt))

        counts = {
            "stg_retail_sales": conn.execute(text("SELECT COUNT(*) FROM stg_retail_sales")).scalar_one(),
            "orders": conn.execute(text("SELECT COUNT(*) FROM orders")).scalar_one(),
            "order_items": conn.execute(text("SELECT COUNT(*) FROM order_items")).scalar_one(),
            "fact_sales": conn.execute(text("SELECT COUNT(*) FROM fact_sales")).scalar_one(),
        }
    engine.dispose()
    return {
        "target": "mysql",
        "database": cfg["database"],
        "table_counts": counts,
        "reconciled": counts["stg_retail_sales"] == counts["order_items"] == counts["fact_sales"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run ETL pipeline and SQL static checks.")
    parser.add_argument("--target", choices=["sqlite", "mysql", "none"], default="sqlite")
    parser.add_argument("--validate-sql", action="store_true", help="Run static checks on sql/*.sql.")
    parser.add_argument("--input", type=Path, default=CLEANED_CSV_PATH)
    args = parser.parse_args()

    if args.validate_sql:
        check = validate_sql_files(SQL_DIR)
        print("SQL STATIC VALIDATION:", check)
        if not check["valid"]:
            raise SystemExit(1)

    if args.target != "none":
        cleaned_df = pd.read_csv(args.input, low_memory=False)
        if args.target == "sqlite":
            result = load_sqlite_warehouse(cleaned_df)
        else:
            result = load_mysql_warehouse(cleaned_df)
        print("ETL RESULT:", result)
        if not result["reconciled"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
