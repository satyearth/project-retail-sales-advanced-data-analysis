# Retail Sales — Advanced Data Analysis

Retail orders rose 4.8% in 2017, yet net sales fell 4.3%. This project examines how basket size, product mix, discounts and shipping varied across five markets.

[Executive summary](reports/EXECUTIVE_SUMMARY.md) · [Business findings](docs/BUSINESS_INSIGHTS.md) · [Excel workbook](excel/Retail_Sales_Analytics.xlsx)

## Dataset

Fabián Constante, Fernando Silva and António Pereira published [DataCo Smart Supply Chain, version 5](https://data.mendeley.com/datasets/8gx2fvg2k6/5) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It covers 180,519 line items across 65,752 orders from January 2015 through January 2018.

## Tools & Technologies

Python 3.12, pandas, NumPy, SciPy, statsmodels, MySQL 8, SQLite, Matplotlib, Seaborn, Plotly, Excel and Jupyter.

## Analysis

- Data profiling, cleaning, transformation and database modeling.
- Exploratory analysis and 72 SQL queries covering sales, products, customers and shipping.
- Statistical analysis of profitability and discount patterns.
- RFM segmentation, retention, product pairs and forecast evaluation.
- Excel dashboard and 52 unexecuted DAX reference measures.

## Key Findings

Excluding canceled orders and those flagged for suspected fraud leaves 62,897 orders from 20,261 customers. The excluded orders total $1,409,737.30 in recorded sales.

| Metric | Result |
| --- | ---: |
| Net sales | $31,644,665.09 |
| Profit | $3,806,420.63 |
| Profit margin | 12.03% |
| Average order value | $503.12 |
| Line items flagged for late delivery | 57.29% |

- Average basket size fell from 3.00 lines per order before October 2017 to 1.02 afterward. Only four months follow the change, too few for a reliable annual forecast.
- Eight of 118 products accounted for 84.73% of net sales.
- Loss rates ranged from 18.27% to 19.02% across discount bands. The data lacks unit and freight costs, so it cannot explain why these items lost money.

## Visualizations

![Monthly net sales and profit from January 2015 to January 2018](visuals/01_monthly_sales_profit_trend.png)

| Lines per order | Shipping times and late delivery risk |
| --- | --- |
| ![Change in basket size in October 2017](visuals/16_basket_regime_shift.png) | ![Scheduled and actual shipping days by service](visuals/07_shipping_sla_late_delivery.png) |

## Project Structure

| Folder | Contents |
| --- | --- |
| [data](data/) | Source archive, field descriptions and quality report |
| [scripts](scripts/) | Cleaning, transformation, database loading and reporting |
| [sql](sql/) | Schemas, validation and 72 MySQL queries |
| [notebooks](notebooks/) | Seven executed notebooks, from data checks to forecasting |
| [excel](excel/) and [visuals](visuals/) | Workbook, 16 charts and three interactive HTML files |
| [docs](docs/) and [reports](reports/) | Technical guides, findings and recommendations |

## Getting Started

Use Python 3.12. The local checks use SQLite and need no database server.

```bash
git clone https://github.com/satyearth/project-retail-sales-advanced-data-analysis.git
cd project-retail-sales-advanced-data-analysis
python -m venv .venv
```

Activate the environment with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` in Bash on macOS or Linux. Then run these commands from the project root.

```bash
python -m pip install -r requirements.txt
python -m scripts.download_data --ensure-raw
python -m scripts.cleaning
python -m scripts.transformation
python -m scripts.etl --target sqlite --validate-sql
```

## Documentation

- [Dataset and license](data/README.md) · [Data dictionary](docs/DATA_DICTIONARY.md) · [Verification and limitations](docs/VERIFICATION.md)
- [Learning guide](docs/LEARNING_GUIDE.md) · [Database model and MySQL setup](docs/DATA_MODEL.md) · [SQL guide](docs/SQL_GUIDE.md)
- [Power BI model guide](docs/POWER_BI_GUIDE.md) · [52 unexecuted DAX reference measures](docs/DAX_MEASURES.md)
