"""Centralized path and environment configuration for the retail analytics pipeline."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env", override=False)

DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = Path(
    os.getenv("PROCESSED_DATA_DIR", str(DATA_DIR / "processed"))
)
if not PROCESSED_DATA_DIR.is_absolute():
    PROCESSED_DATA_DIR = PROJECT_ROOT / PROCESSED_DATA_DIR

RAW_CSV_PATH = Path(
    os.getenv("RAW_DATA_PATH", str(RAW_DATA_DIR / "DataCoSupplyChainDataset.csv"))
)
if not RAW_CSV_PATH.is_absolute():
    RAW_CSV_PATH = PROJECT_ROOT / RAW_CSV_PATH

RAW_GZ_PATH = RAW_DATA_DIR / "DataCoSupplyChainDataset.csv.gz"
RAW_DESC_PATH = RAW_DATA_DIR / "DescriptionDataCoSupplyChain.csv"

CLEANED_CSV_PATH = PROCESSED_DATA_DIR / "retail_sales_cleaned.csv"
TRANSFORMED_CSV_PATH = PROCESSED_DATA_DIR / "retail_sales_transformed.csv"
ORDERS_CSV_PATH = PROCESSED_DATA_DIR / "orders_summary.csv"
QUALITY_REPORT_JSON = PROCESSED_DATA_DIR / "data_quality_report.json"
SQLITE_DB_PATH = PROCESSED_DATA_DIR / "retail_sales_analytics.db"

SQL_DIR = PROJECT_ROOT / "sql"
VISUALS_DIR = PROJECT_ROOT / "visuals"
DOCS_DIR = PROJECT_ROOT / "docs"
REPORTS_DIR = PROJECT_ROOT / "reports"
EXCEL_OUTPUT_PATH = Path(
    os.getenv("EXCEL_OUTPUT_PATH", str(PROJECT_ROOT / "excel" / "Retail_Sales_Analytics.xlsx"))
)
if not EXCEL_OUTPUT_PATH.is_absolute():
    EXCEL_OUTPUT_PATH = PROJECT_ROOT / EXCEL_OUTPUT_PATH

DATASET_METADATA = {
    "name": "DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS",
    "authors": "Fabián Constante, Fernando Silva, António Pereira",
    "doi": "10.17632/8gx2fvg2k6.5",
    "version": "5",
    "canonical_url": "https://data.mendeley.com/datasets/8gx2fvg2k6/5",
    "mirror_csv_url": (
        "https://raw.githubusercontent.com/ashishpatel26/"
        "DataCo-SMART-SUPPLY-CHAIN-FOR-BIG-DATA-ANALYSIS/main/DataCoSupplyChainDataset.csv"
    ),
    "mirror_desc_url": (
        "https://raw.githubusercontent.com/ashishpatel26/"
        "DataCo-SMART-SUPPLY-CHAIN-FOR-BIG-DATA-ANALYSIS/main/DescriptionDataCoSupplyChain.csv"
    ),
    "license": "CC BY 4.0",
    "license_url": "https://creativecommons.org/licenses/by/4.0/",
}


def get_db_config() -> dict[str, str | int]:
    """Read MySQL connection parameters from environment variables."""
    return {
        "host": os.getenv("DB_HOST", "127.0.0.1"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "database": os.getenv("DB_NAME", "retail_sales_analytics"),
        "user": os.getenv("DB_USER", "retail_analyst"),
        "password": os.getenv("DB_PASSWORD", ""),
        "charset": os.getenv("DB_CHARSET", "utf8mb4"),
    }
