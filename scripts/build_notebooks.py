"""Generate all 7 executable Jupyter notebooks using nbformat v4."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import nbformat as nbf

NOTEBOOKS_DIR = Path(__file__).resolve().parent.parent / "notebooks"


def md(text: str) -> Any:
    return nbf.v4.new_markdown_cell(text.strip() + "\n")


def code(src: str) -> Any:
    return nbf.v4.new_code_cell(src.strip() + "\n")


ROOT_BOOTSTRAP = """
from pathlib import Path
import sys
import warnings
warnings.filterwarnings("ignore")

PROJECT_ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
""".strip()


def nb_01() -> Any:
    nb = nbf.v4.new_notebook()
    nb.metadata = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"},
    }
    nb.cells = [
        md("""
# 01 — Data Understanding & Initial Profiling

**Project:** Retail Sales — Advanced Data Analysis  
**Dataset:** DataCo Smart Supply Chain for Big Data Analysis (v5, DOI: `10.17632/8gx2fvg2k6.5`, **CC BY 4.0**)

## Objectives
1. Inspect dataset shape, schema, data types, and sample records.
2. Profile missing values, duplicates, cardinalities, and numerical summaries.
3. Audit categorical distributions, date coverage, and grain relationships.
4. Surface real-world data quality defects before designing cleaning rules.
"""),
        code(ROOT_BOOTSTRAP + """
import pandas as pd
import numpy as np
from scripts.config import RAW_CSV_PATH, RAW_DESC_PATH
from scripts.download_data import ensure_raw_data

ensure_raw_data(verify_hash=True)
df = pd.read_csv(RAW_CSV_PATH, encoding="latin-1", low_memory=False)
desc_df = pd.read_csv(RAW_DESC_PATH, encoding="latin-1")
print(f"Dataset shape: {df.shape[0]:,} rows x {df.shape[1]} columns")
print(f"Memory usage: {df.memory_usage(deep=True).sum() / 1e6:.2f} MB")
"""),
        md("## 1. Sample Records & Schema Overview"),
        code("""
pd.set_option("display.max_columns", 25)
df.drop(columns=["Customer Fname", "Customer Lname", "Customer Street"], errors="ignore").head(5)
"""),
        code("""
schema_summary = pd.DataFrame({
    "column": df.columns,
    "dtype": df.dtypes.astype(str).values,
    "non_null": df.notna().sum().values,
    "missing": df.isna().sum().values,
    "missing_pct": (df.isna().mean() * 100).round(2).values,
    "nunique": df.nunique(dropna=True).values,
})
schema_summary
"""),
        md("## 2. Missing-Value & Duplicate Profiling"),
        code("""
missing = schema_summary[schema_summary["missing"] > 0].sort_values("missing", ascending=False)
print("Columns with missing values:")
display(missing)
print(f"Exact duplicate rows: {df.duplicated().sum():,}")
print(f"Duplicate Order Item Id: {df['Order Item Id'].duplicated().sum():,}")
print(f"Unique Order Id: {df['Order Id'].nunique():,} (items per order range: "
      f"{df.groupby('Order Id')['Order Item Id'].count().min()}–{df.groupby('Order Id')['Order Item Id'].count().max()})")
print(f"Unique Customer Id: {df['Customer Id'].nunique():,}")
print(f"Unique Product Card Id: {df['Product Card Id'].nunique():,}")
"""),
        md("## 3. Descriptive Statistics (Key Numeric Fields)"),
        code("""
num_cols = [
    "Sales", "Order Item Quantity", "Order Item Discount", "Order Item Discount Rate",
    "Order Item Total", "Order Profit Per Order", "Product Price",
    "Days for shipping (real)", "Days for shipment (scheduled)",
]
df[num_cols].describe(percentiles=[0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99]).T.round(3)
"""),
        md("## 4. Categorical Distributions & Date Coverage"),
        code("""
for col in ["Market", "Customer Segment", "Shipping Mode", "Order Status", "Delivery Status", "Type", "Department Name"]:
    print(f"\\n--- {col} ({df[col].nunique()} unique) ---")
    print(df[col].value_counts().head(12))
"""),
        code("""
od = pd.to_datetime(df["order date (DateOrders)"])
sd = pd.to_datetime(df["shipping date (DateOrders)"])
print(f"Order date range: {od.min()}  -->  {od.max()}")
print(f"Ship  date range: {sd.min()}  -->  {sd.max()}")
print(f"Rows with ship_date < order_date: {(sd < od).sum()}")
print("\\nOrders per year:")
print(df.assign(year=od.dt.year).groupby("year").agg(
    line_items=("Order Item Id", "count"),
    distinct_orders=("Order Id", "nunique"),
    avg_items_per_order=("Order Item Id", lambda s: len(s) / df.loc[s.index, "Order Id"].nunique()),
).round(2))
"""),
        md("## 5. Key Data Quality Observations & Anomalies"),
        code("""
# 1) Category ID vs Name conflict (51 IDs vs 50 names)
cat_map = df[["Category Id", "Category Name", "Department Name"]].drop_duplicates()
print("Duplicate Category Names across different Category IDs:")
display(cat_map[cat_map.duplicated("Category Name", keep=False)].sort_values("Category Id"))

# 2) Customer State anomalies (ZIP codes shifted into State)
weird_states = df[df["Customer State"].astype(str).str.match(r"^\\d+$")][
    ["Customer Id", "Customer City", "Customer State", "Customer Zipcode", "Customer Country"]
].drop_duplicates()
print("\\nColumn-shifted Customer State records:")
display(weird_states)

# 3) Masked / constant columns
print("\\nConstant / masked columns:")
for c in ["Customer Email", "Customer Password", "Product Status"]:
    print(f"  {c}: nunique={df[c].nunique()}, sample={df[c].unique()[:3].tolist()}")

# 4) Non-ASCII characters in geographic fields
print("\\nRows containing non-ASCII characters (latin-1 decoded properly):")
for c in ["Order City", "Order State", "Order Country", "Customer City"]:
    cnt = df[c].dropna().astype(str).apply(lambda s: any(ord(ch) > 127 for ch in s)).sum()
    print(f"  {c}: {cnt:,} rows")
"""),
        md("""
### Summary of Key Profiling Findings
- **Grain:** `Order Item Id` is a unique primary key across all **180,519 rows** covering **65,752 orders** (1–5 line items per order).
- **Redundant columns:** 6 duplicate ID/measure column pairs exist (`Order Customer Id`, `Order Item Cardprod Id`, `Product Category Id`, `Benefit per order`, `Sales per customer`, `Order Item Product Price`).
- **Missing & masked fields:** `Product Description` is 100% null; `Order Zipcode` is 86.2% null (mostly non-US addresses); `Customer Lname` (8) and `Customer Zipcode` (3) have minor gaps; `Customer Email`/`Password` are masked (`XXXXXXXXX`).
- **Critical semantic defects:**
  1. `Category Id` 13 (`Footwear / Electronics`) and `Category Id` 37 (`Outdoors / Electronics`) share the same display name.
  2. Three US customer records have `Customer City='CA'`, numeric ZIP in `Customer State`, and null `Customer Zipcode` (column-shift defect).
  3. **Structural shift in Oct 2017:** Orders drop from ~3.0 items/order to **1.0 item/order** (`2018-01` has 2,123 orders and 2,123 line items).
  4. **Order validity:** `CANCELED` (3,692 rows) and `SUSPECTED_FRAUD` (4,062 rows) sum to 7,754 `Shipping canceled` line items and must be excluded from realized-revenue KPIs.
"""),
    ]
    return nb


def nb_02() -> Any:
    nb = nbf.v4.new_notebook()
    nb.metadata = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"},
    }
    nb.cells = [
        md("""
# 02 — Data Cleaning & Quality Audit

Executes the deterministic cleaning pipeline (`scripts/cleaning.py`), verifies every modification rule, flags statistical outliers using **IQR** and **Z-score** *without deleting legitimate business transactions*, and compares data quality **before vs. after**.
"""),
        code(ROOT_BOOTSTRAP + """
import json
import pandas as pd
import numpy as np
from scripts.config import RAW_CSV_PATH, CLEANED_CSV_PATH, QUALITY_REPORT_JSON
from scripts.cleaning import load_raw_data, clean_retail_data, run_cleaning

cleaned_df, audit = run_cleaning(RAW_CSV_PATH, CLEANED_CSV_PATH, QUALITY_REPORT_JSON)
print(json.dumps({"before": audit["before"], "after": audit["after"]}, indent=2))
"""),
        md("## 1. Redundant Column Verification & Drop Log"),
        code("""
pd.Series(audit["redundant_column_checks"], name="all_rows_equal").to_frame()
"""),
        code("""
print("Dropped columns:", audit["modifications"]["dropped_columns"])
print("Modifications summary:")
for k, v in audit["modifications"].items():
    if k != "dropped_columns":
        print(f"  {k}: {v}")
"""),
        md("## 2. Before vs. After Quality Comparison"),
        code("""
comparison = pd.DataFrame({
    "Metric": ["Row Count", "Column Count", "Exact Duplicate Rows", "Total Missing Cells", "Columns with Missing"],
    "Before Cleaning": [
        audit["before"]["row_count"], audit["before"]["column_count"],
        audit["before"]["exact_duplicate_rows"], audit["before"]["total_missing_cells"],
        audit["before"]["columns_with_missing"],
    ],
    "After Cleaning": [
        audit["after"]["row_count"], audit["after"]["column_count"],
        audit["after"]["exact_duplicate_rows"], audit["after"]["total_missing_cells"],
        audit["after"]["columns_with_missing"],
    ],
})
comparison["Delta"] = comparison["After Cleaning"] - comparison["Before Cleaning"]
comparison
"""),
        md("## 3. Business-Rule Validation & Primary-Key Integrity"),
        code("""
pd.Series(audit["business_rules"], name="value").to_frame()
"""),
        code("""
print("Repaired column-shifted customer rows:")
display(cleaned_df[cleaned_df["customer_row_shifted_flag"]][
    ["order_item_id", "customer_id", "customer_city", "customer_state", "customer_zipcode", "customer_country"]
])
print("Check remaining numeric customer_state values:",
      cleaned_df["customer_state"].astype(str).str.match(r"^\\d+$").sum())
print("Check order_item_id unique:", cleaned_df["order_item_id"].is_unique)
"""),
        md("## 4. Statistical Outlier Profiling (IQR & Z-Score — Flagged, Not Deleted)"),
        code("""
outlier_tbl = pd.DataFrame(audit["outliers"]).T
outlier_tbl
"""),
        code("""
print(f"Rows flagged by ANY IQR fence: {cleaned_df['is_any_iqr_outlier'].sum():,} "
      f"({cleaned_df['is_any_iqr_outlier'].mean()*100:.2f}%)")
print(f"Rows flagged by ANY |Z| > 3:   {cleaned_df['is_any_z_outlier'].sum():,} "
      f"({cleaned_df['is_any_z_outlier'].mean()*100:.2f}%)")
print("Rationale: High-value gear/technology orders and steep promotional losses represent genuine "
      "commercial transactions, so outliers are flagged for sensitivity checks rather than dropped.")
"""),
        md("""
### Cleaning Outcome
- **100% row retention** (`180,519` rows preserved for full financial auditability).
- Missing cells reduced from **336,209** (4 columns) to **155,679** (`order_zipcode` only — predominantly non-US addresses left honestly nullable).
- **25,526+** whitespace cells trimmed; **3** column-shifted US customer records repaired; **5** masked/synthetic PII-like columns (`Customer Email`, `Customer Password`, `Customer Fname`, `Customer Lname`, `Customer Street`) removed in favor of pseudonymized `customer_code` (`CUST-XXXXX`).
- Zero invalid dates, zero negative quantities, zero `ship_date < order_date` violations, zero `net_sales - (gross_sales - discount_amount) > $0.02` errors.
"""),
    ]
    return nb


def nb_03() -> Any:
    nb = nbf.v4.new_notebook()
    nb.metadata = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"},
    }
    nb.cells = [
        md("""
# 03 — Feature Engineering & Data Transformation

Runs `scripts/transformation.py` to derive temporal attributes, shipping SLA delays, zero-denominator-safe financial ratios, order-level aggregations, customer lifetime metrics, product summaries, and regional rollups — explicitly contrasting **True Order-Level AOV** against **Line-Item Average**.
"""),
        code(ROOT_BOOTSTRAP + """
import pandas as pd
from scripts.config import CLEANED_CSV_PATH, TRANSFORMED_CSV_PATH, ORDERS_CSV_PATH
from scripts.transformation import (
    run_transformation, compute_aov, build_product_metrics, build_region_metrics
)

summary = run_transformation(CLEANED_CSV_PATH, TRANSFORMED_CSV_PATH, ORDERS_CSV_PATH)
df = pd.read_csv(TRANSFORMED_CSV_PATH, low_memory=False)
orders = pd.read_csv(ORDERS_CSV_PATH, low_memory=False)
print("Transformation summary:", summary)
"""),
        md("## 1. Engineered Columns Sample"),
        code("""
feature_cols = [
    "order_item_id", "order_id", "order_year", "order_quarter", "order_year_month",
    "order_day_of_week", "shipping_days_computed", "shipping_delay_days",
    "discount_pct", "discount_band", "profit_margin_pct",
    "line_item_count", "order_net_sales", "customer_order_frequency",
    "customer_lifetime_net_sales", "category_full_label",
]
df[feature_cols].head(8)
"""),
        md("## 2. Critical Metric Distinction: True AOV vs. Line-Item Average"),
        code("""
valid = df[df["is_valid_order"].astype(bool)]
metric_check = pd.DataFrame([
    ("All Recorded Orders", compute_aov(df, valid_only=False), df["net_sales"].mean(), df["order_id"].nunique(), len(df)),
    ("Valid Orders (excl. Canceled/Fraud)", compute_aov(df, valid_only=True), valid["net_sales"].mean(), valid["order_id"].nunique(), len(valid)),
], columns=["Scope", "True AOV ($/Order)", "Line-Item Mean ($/Row)", "Distinct Orders", "Line Items"])
metric_check["Avg Items / Order"] = (metric_check["Line Items"] / metric_check["Distinct Orders"]).round(2)
metric_check.round(2)
"""),
        md("""
> **Metric Integrity Rule:** Because orders contain 1–5 line items (avg 2.75 overall), averaging `net_sales` directly yields **$183.17** instead of the true order-level AOV of **$503.12**!
"""),
        md("## 3. Top Products & Regional Aggregations"),
        code("""
prod_metrics = build_product_metrics(df, valid_only=True)
print(f"Active valid products: {len(prod_metrics)}")
prod_metrics.head(10).round(2)
"""),
        code("""
region_metrics = build_region_metrics(df, valid_only=True)
region_metrics.head(12).round(2)
"""),
        md("## 4. Customer Lifetime & Repeat Behavior Check"),
        code("""
cust_unique = df[["customer_id", "customer_segment", "customer_order_frequency",
                  "customer_lifetime_net_sales", "customer_lifetime_profit", "customer_is_repeat"]].drop_duplicates()
cust_unique.groupby("customer_segment").agg(
    customers=("customer_id", "count"),
    repeat_rate_pct=("customer_is_repeat", lambda s: s.mean() * 100),
    avg_orders=("customer_order_frequency", "mean"),
    avg_ltv=("customer_lifetime_net_sales", "mean"),
    median_ltv=("customer_lifetime_net_sales", "median"),
).round(2)
"""),
    ]
    return nb


def nb_04() -> Any:
    nb = nbf.v4.new_notebook()
    nb.metadata = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"},
    }
    nb.cells = [
        md("""
# 04 — Exploratory Data Analysis (EDA)

Systematic **univariate, bivariate, and multivariate** exploration across revenue, profit, discounts, shipping SLAs, customer segments, global markets, correlations, covariances, and temporal anomalies.
"""),
        code(ROOT_BOOTSTRAP + """
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from scripts.config import TRANSFORMED_CSV_PATH
from scripts.viz_theme import apply_chart_theme, PALETTE, format_currency_axis

apply_chart_theme()
plt.rcParams["figure.dpi"] = 100
df = pd.read_csv(TRANSFORMED_CSV_PATH, low_memory=False)
df["order_date"] = pd.to_datetime(df["order_date"])
valid = df[df["is_valid_order"].astype(bool)].copy()
orders_v = valid.groupby("order_id", as_index=False).agg(
    order_date=("order_date", "first"), ym=("order_year_month", "first"),
    net_sales=("net_sales", "sum"), profit=("profit", "sum"),
    items=("order_item_id", "count"), market=("market", "first"),
    ship_mode=("ship_mode", "first"), segment=("customer_segment", "first"),
)
print(f"Valid scope: {len(valid):,} line items | {len(orders_v):,} orders | ${valid['net_sales'].sum():,.2f} net sales")
"""),
        md("## 1. Univariate Numerical Distributions"),
        code("""
fig, axes = plt.subplots(2, 2, figsize=(12, 7.5))
sns.histplot(valid["net_sales"], bins=45, color=PALETTE["primary"], ax=axes[0, 0])
axes[0, 0].set_title("Line-Item Net Sales Distribution"); format_currency_axis(axes[0, 0], "x")

sns.histplot(valid["profit"], bins=55, color=PALETTE["secondary"], ax=axes[0, 1])
axes[0, 1].axvline(0, color=PALETTE["negative"], linestyle="--")
axes[0, 1].set_title("Line-Item Profit Distribution (Red = Break-even)"); format_currency_axis(axes[0, 1], "x")

sns.histplot(valid["discount_pct"], bins=26, color=PALETTE["accent"], ax=axes[1, 0])
axes[1, 0].set_title("Discount Percentage Distribution")

sns.countplot(x="shipping_days_actual", data=valid, color=PALETTE["primary"], ax=axes[1, 1])
axes[1, 1].set_title("Actual Shipping Days Frequency")
fig.tight_layout(); plt.show()
"""),
        md("**Business Interpretation:** Net sales are strongly right-skewed (a few high-ticket items drive tail revenue), profit exhibits a substantial **left loss tail** (18.7% of line items lose money), discounts cluster evenly across discrete promo tiers (0%–25%), and actual shipping takes 2–6 days for the vast majority of orders."),
        md("## 2. Categorical Distributions (Markets, Departments, Segments, Order Status)"),
        code("""
fig, axes = plt.subplots(1, 3, figsize=(14, 4.5))
df["order_status"].value_counts().sort_values().plot(kind="barh", color=PALETTE["primary"], ax=axes[0])
axes[0].set_title("All Recorded Line Items by Order Status")
valid["department_name"].value_counts().sort_values().plot(kind="barh", color=PALETTE["secondary"], ax=axes[1])
axes[1].set_title("Valid Line Items by Department")
valid["market"].value_counts().sort_values().plot(kind="barh", color=PALETTE["accent"], ax=axes[2])
axes[2].set_title("Valid Line Items by Market")
fig.tight_layout(); plt.show()
"""),
        md("## 3. Bivariate Analysis — Profit by Department & Discount Impact"),
        code("""
dept_summary = valid.groupby("department_name").agg(
    net_sales=("net_sales", "sum"), profit=("profit", "sum"),
    loss_rate=("is_loss_making", lambda s: s.mean() * 100),
    avg_discount=("discount_pct", "mean"),
)
dept_summary["margin_pct"] = dept_summary["profit"] / dept_summary["net_sales"] * 100
display(dept_summary.sort_values("net_sales", ascending=False).round(2))

fig, ax = plt.subplots(figsize=(10.5, 4.8))
top_depts = valid["department_name"].value_counts().head(6).index
sns.boxplot(data=valid[valid["department_name"].isin(top_depts)], x="department_name", y="profit", color=PALETTE["secondary"], showfliers=False, ax=ax)
ax.axhline(0, color=PALETTE["negative"], linestyle="--")
ax.set_title("Line-Item Profit Spread (Top 6 Departments, Fliers Hidden for Scale)")
ax.tick_params(axis="x", rotation=15)
plt.tight_layout(); plt.show()
"""),
        md("## 4. Correlation & Covariance Matrices"),
        code("""
c_cols = ["quantity", "product_unit_price", "gross_sales", "discount_amount",
          "discount_pct", "net_sales", "profit", "shipping_days_actual",
          "shipping_days_scheduled", "late_delivery_risk"]
corr = valid[c_cols].corr()
cov = valid[["gross_sales", "discount_amount", "net_sales", "profit", "quantity"]].cov()
print("Covariance Matrix (USD units):")
display(cov.round(2))

fig, ax = plt.subplots(figsize=(9.5, 7))
mask = np.triu(np.ones_like(corr, dtype=bool))
sns.heatmap(corr, mask=mask, annot=True, fmt=".2f", cmap="coolwarm", vmin=-1, vmax=1, ax=ax)
ax.set_title("Pearson Correlation Matrix (Valid Line Items)")
plt.tight_layout(); plt.show()
"""),
        md("**Key Takeaway:** `net_sales` and `profit` have a **weak positive correlation (`r = 0.1353`)** — NOT near 1.0! Why? Wide unmodeled profit variance (32,295 loss-making valid line items totaling -$3.71M) dominates transaction-level profitability. Meanwhile `shipping_days_actual` correlates positively with `late_delivery_risk` (`r = 0.4214`) while `shipping_days_scheduled` correlates negatively (`r = -0.3896`) — tighter promised SLAs breach far more often."),
        md("## 5. Multivariate Regime Shift Discovery (Oct 2017 Onward)"),
        code("""
m_reg = orders_v.groupby("ym", as_index=False).agg(
    orders=("order_id", "count"), avg_items=("items", "mean"),
    aov=("net_sales", "mean"), net_sales=("net_sales", "sum")
).sort_values("ym")
display(m_reg.tail(8).round(2))

fig, ax1 = plt.subplots(figsize=(11.5, 4.4))
dt = pd.to_datetime(m_reg["ym"] + "-01")
ax1.plot(dt, m_reg["avg_items"], marker="o", color=PALETTE["primary"], label="Avg Items / Order")
ax1.axvline(pd.Timestamp("2017-10-01"), color=PALETTE["negative"], linestyle="--")
ax1.set_ylabel("Items / Order")
ax2 = ax1.twinx()
ax2.plot(dt, m_reg["aov"], marker="s", color=PALETTE["accent"], linestyle="--", label="AOV ($)")
ax2.set_ylabel("AOV ($)")
ax1.set_title("Oct 2017 Structural Shift: Orders Move from ~3.0 to 1.0 Line Item/Order")
fig.tight_layout(); plt.show()
"""),
    ]
    return nb


def nb_05() -> Any:
    nb = nbf.v4.new_notebook()
    nb.metadata = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"},
    }
    nb.cells = [
        md("""
# 05 — Statistical Analysis & Hypothesis Testing

Formal statistical investigation grounded in assumption checking. We compute central tendency, dispersion, percentiles/IQR, Z-scores, 95% confidence intervals, parametric & non-parametric hypothesis tests, chi-square independence tests, and OLS multiple regression — **explicitly avoiding causal claims from observational data**.
"""),
        code(ROOT_BOOTSTRAP + """
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
from scripts.config import TRANSFORMED_CSV_PATH

df = pd.read_csv(TRANSFORMED_CSV_PATH, low_memory=False)
valid = df[df["is_valid_order"].astype(bool)].copy()
orders_v = valid.groupby("order_id", as_index=False).agg(
    order_net_sales=("net_sales", "sum"),
    order_profit=("profit", "sum"),
    segment=("customer_segment", "first"),
    market=("market", "first"),
    ship_mode=("ship_mode", "first"),
    late_risk=("late_delivery_risk", "max"),
    avg_disc_pct=("discount_pct", "mean"),
    items=("order_item_id", "count"),
)
"""),
        md("## 1. Comprehensive Descriptive Statistics (Line-Item & Order-Level)"),
        code("""
def full_stats(s: pd.Series, name: str) -> dict:
    q1, med, q3 = s.quantile([0.25, 0.5, 0.75])
    mode_val = s.mode().iloc[0] if not s.mode().empty else np.nan
    return {
        "metric": name, "n": len(s), "mean": s.mean(), "median": med, "mode": mode_val,
        "variance": s.var(ddof=1), "std": s.std(ddof=1), "p05": s.quantile(0.05),
        "q1": q1, "q3": q3, "iqr": q3 - q1, "p95": s.quantile(0.95),
        "skewness": s.skew(), "kurtosis": s.kurt(),
    }

stats_df = pd.DataFrame([
    full_stats(valid["net_sales"], "Line Net Sales ($)"),
    full_stats(valid["profit"], "Line Profit ($)"),
    full_stats(valid["discount_pct"], "Discount (%)"),
    full_stats(valid["shipping_days_actual"], "Actual Shipping Days"),
    full_stats(orders_v["order_net_sales"], "Order Net Sales ($)"),
]).round(3)
stats_df
"""),
        md("## 2. 95% Confidence Intervals for Key KPIs (Large-Sample Normal / t-Interval)"),
        code("""
def ci_95(s: pd.Series, label: str) -> dict:
    n = s.notna().sum()
    m = s.mean()
    se = s.std(ddof=1) / np.sqrt(n)
    lo, hi = stats.t.interval(0.95, df=n - 1, loc=m, scale=se)
    return {"Metric": label, "n": n, "Mean": m, "SE": se, "CI_95_Low": lo, "CI_95_High": hi}

pd.DataFrame([
    ci_95(orders_v["order_net_sales"], "Order-Level AOV ($)"),
    ci_95(orders_v["order_profit"], "Order-Level Profit ($)"),
    ci_95(valid["profit_margin_pct"].dropna(), "Line-Item Profit Margin (%)"),
    ci_95(valid["shipping_days_actual"], "Actual Shipping Days"),
    ci_95(valid["late_delivery_risk"], "Late Delivery Risk Rate (proportion)"),
]).round(4)
"""),
        md("""
## 3. Hypothesis Test 1 — Discounted vs. Non-Discounted Line-Item Profit
- **Business Question:** Do discounted line items have different average profitability than full-price items?
- **Method:** Because line-item profit is heavily skewed (high kurtosis), we run **both Welch's t-test** (robust to unequal variance & large *n*) and **Mann-Whitney U test** (distribution-free rank test).
"""),
        code("""
disc = valid.loc[valid["discount_amount"] > 0, "profit"]
nodisc = valid.loc[valid["discount_amount"] == 0, "profit"]
t_stat, t_p = stats.ttest_ind(disc, nodisc, equal_var=False)
u_stat, u_p = stats.mannwhitneyu(disc, nodisc, alternative="two-sided")
print(f"Discounted     (n={len(disc):,}): mean=${disc.mean():.2f}, median=${disc.median():.2f}")
print(f"No Discount    (n={len(nodisc):,}): mean=${nodisc.mean():.2f}, median=${nodisc.median():.2f}")
print(f"Welch's t={t_stat:.4f}, p={t_p:.4g}")
print(f"Mann-Whitney U={u_stat:.1f}, p={u_p:.4g}")
"""),
        md("""
## 4. Hypothesis Test 2 — Shipping Mode vs. Late Delivery Independence (Chi-Square)
- **Business Question:** Is late-delivery risk independent of the chosen shipping mode?
- **Assumptions:** Independent observations, all expected cell counts >= 5.
"""),
        code("""
ct = pd.crosstab(valid["ship_mode"], valid["late_delivery_risk"])
chi2, p_val, dof, expected = stats.chi2_contingency(ct)
n_tot = ct.to_numpy().sum()
cramers_v = np.sqrt(chi2 / (n_tot * (min(ct.shape) - 1)))
print("Contingency Table (Late Risk 0 vs 1):")
display(ct)
print(f"Min expected cell count: {expected.min():.1f}")
print(f"Chi2={chi2:,.2f}, dof={dof}, p={p_val:.4g}, Cramér's V={cramers_v:.4f}")
"""),
        md("""
## 5. Hypothesis Test 3 — Order Value Across Customer Segments (Kruskal-Wallis + ANOVA)
- **Business Question:** Does order-level net sales differ across Consumer, Corporate, and Home Office segments?
"""),
        code("""
groups = [g["order_net_sales"].values for _, g in orders_v.groupby("segment")]
f_stat, f_p = stats.f_oneway(*groups)
kw_stat, kw_p = stats.kruskal(*groups)
print(orders_v.groupby("segment")["order_net_sales"].agg(["count", "mean", "median", "std"]).round(2))
print(f"One-way ANOVA:   F={f_stat:.4f}, p={f_p:.4g}")
print(f"Kruskal-Wallis:  H={kw_stat:.4f}, p={kw_p:.4g}")
"""),
        md("""
## 6. Correlation Significance & Multiple Linear Regression (OLS)
- **Business Question:** What is the linear association between line-item profit and net sales, discount rate, quantity, and late delivery?
- **Method:** OLS with **HC3 heteroscedasticity-robust standard errors** (important because profit variance grows with sales!).
- **Limitation:** Observational regression measures *association*, **not causation** (omitted variables such as unit cost, supplier rebates, and promotional timing are unavailable).
"""),
        code("""
r_p, p_p = stats.pearsonr(valid["net_sales"], valid["profit"])
rho_s, p_s = stats.spearmanr(valid["net_sales"], valid["profit"])
print(f"Net Sales vs Profit -> Pearson r={r_p:.4f} (p={p_p:.4g}) | Spearman rho={rho_s:.4f} (p={p_s:.4g})")

reg_sample = valid[["profit", "net_sales", "discount_pct", "quantity", "late_delivery_risk"]].dropna()
X = sm.add_constant(reg_sample[["net_sales", "discount_pct", "quantity", "late_delivery_risk"]])
y = reg_sample["profit"]
model = sm.OLS(y, X).fit(cov_type="HC3")
print(model.summary())
"""),
        md("""
### Key Statistical Takeaways
- **Discounting & Profit:** Evaluate p-values alongside **effect size** — with *n* > 170,000, tiny differences can appear statistically significant even when practically small. Compare mean/median dollar gaps, not p-values alone.
- **Shipping SLA Dependence:** Shipping mode shows a **massive, practically meaningful** association with late delivery risk (large Cramér's V).
- **Customer Segments:** Consumer, Corporate, and Home Office order values show **nearly identical** averages — segment differences lie in **total volume**, not ticket size.
- **OLS Diagnostics:** `net_sales` is positively associated with profit, `discount_pct` is negatively associated with profit, and modest R² reminds us that **product-level cost structures** (absent from the dataset) drive substantial unexplained profit variance.
"""),
    ]
    return nb


def nb_06() -> Any:
    nb = nbf.v4.new_notebook()
    nb.metadata = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"},
    }
    nb.cells = [
        md("""
# 06 — Advanced Business Analytics (16 Frameworks)

Covers all 16 business analytics pillars supported by the DataCo dataset:
1. Executive KPIs · 2. Sales · 3. Profitability · 4. Product Performance · 5. Category Performance · 6. Customer Segmentation · 7. RFM Segmentation · 8. Customer Retention · 9. Cohort Analysis · 10. Geographic Analysis · 11. Discount Analysis · 12. Shipping Analysis · 13. Monthly/Quarterly/Yearly Growth · 14. Pareto 80/20 · 15. Market Basket Analysis (pre-Oct 2017 multi-item orders) · 16. Seasonal Patterns.
"""),
        code(ROOT_BOOTSTRAP + """
from itertools import combinations
from collections import Counter
import numpy as np
import pandas as pd
from scripts.config import TRANSFORMED_CSV_PATH

df = pd.read_csv(TRANSFORMED_CSV_PATH, low_memory=False)
df["order_date"] = pd.to_datetime(df["order_date"])
valid = df[df["is_valid_order"].astype(bool)].copy()
excl = df[~df["is_valid_order"].astype(bool)].copy()
"""),
        md("## 1–3. Executive KPIs, Sales & Profitability Scope"),
        code("""
kpis = {
    "Total Recorded Line Items": f"{len(df):,}",
    "Valid Line Items": f"{len(valid):,}",
    "Excluded (Canceled/Fraud) Items": f"{len(excl):,} (${excl['net_sales'].sum():,.2f})",
    "Valid Distinct Orders": f"{valid['order_id'].nunique():,}",
    "Active Valid Customers": f"{valid['customer_id'].nunique():,}",
    "Valid Gross Sales": f"${valid['gross_sales'].sum():,.2f}",
    "Valid Discounts": f"${valid['discount_amount'].sum():,.2f}",
    "Valid Net Sales": f"${valid['net_sales'].sum():,.2f}",
    "Valid Profit": f"${valid['profit'].sum():,.2f}",
    "Valid Profit Margin": f"{valid['profit'].sum() / valid['net_sales'].sum() * 100:.2f}%",
    "True Order-Level AOV": f"${valid['net_sales'].sum() / valid['order_id'].nunique():,.2f}",
    "Loss-Making Valid Line Items": f"{valid['is_loss_making'].sum():,} ({valid['is_loss_making'].mean()*100:.2f}%)",
    "Late Delivery Risk Rate": f"{valid['late_delivery_risk'].mean()*100:.2f}%",
}
pd.Series(kpis, name="Value").to_frame()
"""),
        md("## 4–5. Product & Category Performance (incl. Electronics Disambiguation)"),
        code("""
print("Top 10 Products by Net Sales:")
prod = valid.groupby(["product_id", "product_name", "category_full_label"], as_index=False).agg(
    orders=("order_id", "nunique"), net_sales=("net_sales", "sum"), profit=("profit", "sum"),
    loss_rate=("is_loss_making", lambda s: s.mean() * 100)
)
prod["margin_pct"] = prod["profit"] / prod["net_sales"] * 100
display(prod.sort_values("net_sales", ascending=False).head(10).round(2))

print("\\nDisambiguated Electronics Categories (ID 13 vs ID 37):")
display(valid[valid["category_name"] == "Electronics"].groupby(
    ["category_id", "department_name", "category_name"], as_index=False
).agg(skus=("product_id", "nunique"), line_items=("order_item_id", "count"),
      net_sales=("net_sales", "sum"), profit=("profit", "sum")).round(2))
"""),
        md("## 6–7. Customer Segment & RFM Behavioral Segmentation"),
        code("""
seg = valid.groupby("customer_segment", as_index=False).agg(
    customers=("customer_id", "nunique"), orders=("order_id", "nunique"),
    net_sales=("net_sales", "sum"), profit=("profit", "sum"),
)
seg["margin_pct"] = seg["profit"] / seg["net_sales"] * 100
seg["aov"] = seg["net_sales"] / seg["orders"]
seg["share_pct"] = seg["net_sales"] / seg["net_sales"].sum() * 100
display(seg.round(2))

snapshot = valid["order_date"].max() + pd.Timedelta(days=1)
rfm = valid.groupby("customer_id", as_index=False).agg(
    recency=("order_date", lambda s: (snapshot - s.max()).days),
    frequency=("order_id", "nunique"),
    monetary=("net_sales", "sum"),
)
rfm["R"] = pd.qcut(rfm["recency"].rank(method="first", ascending=False), 5, labels=[1,2,3,4,5]).astype(int)
rfm["F"] = pd.qcut(rfm["frequency"].rank(method="first", ascending=True), 5, labels=[1,2,3,4,5]).astype(int)
rfm["M"] = pd.qcut(rfm["monetary"].rank(method="first", ascending=True), 5, labels=[1,2,3,4,5]).astype(int)
def rfm_label(r):
    if r["R"] >= 4 and r["F"] >= 4 and r["M"] >= 4: return "Champions"
    if r["R"] >= 3 and r["F"] >= 4: return "Loyal Customers"
    if r["R"] >= 4 and r["F"] <= 2: return "Recent / New"
    if r["R"] <= 2 and r["F"] >= 3: return "At Risk"
    if r["R"] == 1 and r["F"] <= 2: return "Hibernating / Lost"
    return "Potential / Needs Attention"
rfm["segment"] = rfm.apply(rfm_label, axis=1)
rfm_tbl = rfm.groupby("segment", as_index=False).agg(
    customers=("customer_id", "count"), avg_recency=("recency", "mean"),
    avg_freq=("frequency", "mean"), revenue=("monetary", "sum")
).sort_values("revenue", ascending=False)
rfm_tbl["rev_share_pct"] = rfm_tbl["revenue"] / rfm_tbl["revenue"].sum() * 100
display(rfm_tbl.round(2))
"""),
        md("## 8–9. Customer Retention & Cohort Retention Summary"),
        code("""
yr_sets = valid[valid["is_full_calendar_year"].astype(bool)].groupby("order_year")["customer_id"].apply(set)
c15, c16, c17 = yr_sets[2015], yr_sets[2016], yr_sets[2017]
print(f"2015 active customers: {len(c15):,}")
print(f"Retained 2015 -> 2016: {len(c15 & c16):,} ({len(c15 & c16)/len(c15)*100:.2f}%)")
print(f"Retained 2016 -> 2017: {len(c16 & c17):,} ({len(c16 & c17)/len(c16)*100:.2f}%)")
print(f"Active in all 3 full years (2015-2017): {len(c15 & c16 & c17):,} ({len(c15 & c16 & c17)/len(c15)*100:.2f}%)")

valid["ym_p"] = valid["order_date"].dt.to_period("M")
first_p = valid.groupby("customer_id")["ym_p"].min().rename("cohort")
coh = valid[["customer_id", "ym_p"]].drop_duplicates().merge(first_p, on="customer_id")
coh["m_idx"] = (coh["ym_p"] - coh["cohort"]).apply(lambda p: p.n)
coh_tbl = coh[(coh["cohort"] <= "2016-06") & (coh["m_idx"].isin([0, 1, 3, 6, 12]))].pivot_table(
    index="cohort", columns="m_idx", values="customer_id", aggfunc="nunique"
)
coh_pct = coh_tbl.div(coh_tbl[0], axis=0).mul(100).round(1)
coh_pct[0] = coh_tbl[0]
coh_pct.columns = ["M0 Size", "M1 %", "M3 %", "M6 %", "M12 %"]
display(coh_pct.head(12))
"""),
        md("## 10–12. Geographic, Discount Band & Shipping Mode Analysis"),
        code("""
mkt = valid.groupby("market", as_index=False).agg(
    orders=("order_id", "nunique"), net_sales=("net_sales", "sum"),
    profit=("profit", "sum"), late_risk_pct=("late_delivery_risk", lambda s: s.mean()*100)
).sort_values("net_sales", ascending=False)
mkt["margin_pct"] = mkt["profit"] / mkt["net_sales"] * 100
display(mkt.round(2))

band_order = ["0% (No Discount)", "0.01–5%", "5.01–10%", "10.01–15%", "15.01–20%", "20.01%+"]
disc = valid.groupby("discount_band", as_index=False).agg(
    items=("order_item_id", "count"), net_sales=("net_sales", "sum"),
    profit=("profit", "sum"), loss_rate_pct=("is_loss_making", lambda s: s.mean()*100)
)
disc["margin_pct"] = disc["profit"] / disc["net_sales"] * 100
disc["idx"] = disc["discount_band"].map({b: i for i, b in enumerate(band_order)})
display(disc.sort_values("idx").drop(columns=["idx"]).round(2))

ship = valid.groupby("ship_mode", as_index=False).agg(
    orders=("order_id", "nunique"), sched_days=("shipping_days_scheduled", "mean"),
    actual_days=("shipping_days_actual", "mean"), late_risk_pct=("late_delivery_risk", lambda s: s.mean()*100)
).sort_values("late_risk_pct", ascending=False)
display(ship.round(2))
"""),
        md("## 13–14. Annual Growth & Pareto (80/20) Concentration"),
        code("""
fy = valid[valid["is_full_calendar_year"].astype(bool)].groupby("order_year", as_index=False).agg(
    orders=("order_id", "nunique"), net_sales=("net_sales", "sum"), profit=("profit", "sum")
).sort_values("order_year")
fy["yoy_sales_pct"] = fy["net_sales"].pct_change() * 100
fy["aov"] = fy["net_sales"] / fy["orders"]
display(fy.round(2))

# Product Pareto
p_par = prod.sort_values("net_sales", ascending=False).reset_index(drop=True)
p_par["cum_pct"] = p_par["net_sales"].cumsum() / p_par["net_sales"].sum() * 100
n_p80 = int((p_par["cum_pct"] <= 80).sum()) + 1
print(f"Product Pareto: {n_p80} of {len(p_par)} SKUs ({n_p80/len(p_par)*100:.1f}%) generate 80% of valid net sales.")

# Customer Pareto
c_par = valid.groupby("customer_id")["net_sales"].sum().sort_values(ascending=False).reset_index(drop=True)
n_c80 = int((c_par.cumsum() / c_par.sum() * 100 <= 80).sum()) + 1
print(f"Customer Pareto: {n_c80:,} of {len(c_par):,} customers ({n_c80/len(c_par)*100:.1f}%) generate 80% of valid net sales.")
"""),
        md("""
## 15. Market Basket Analysis (Pre-Oct 2017 Multi-Item Orders Only)
> **Scope Guard:** Starting October 2017, orders shifted to single-item orders (0 co-purchases). Computing Market Basket metrics across 2015–2018 blindly would artificially dilute Support. We scope strictly to valid orders placed before `2017-10-01`.
"""),
        code("""
mb_df = valid[valid["order_date"] < "2017-10-01"][["order_id", "product_name"]].drop_duplicates()
n_orders_mb = mb_df["order_id"].nunique()
baskets = mb_df.groupby("order_id")["product_name"].apply(lambda s: sorted(set(s)))
item_counts = Counter()
pair_counts = Counter()
for items in baskets:
    for a in items:
        item_counts[a] += 1
    for a, b in combinations(items, 2):
        pair_counts[(a, b)] += 1

rows = []
for (a, b), cnt in pair_counts.most_common(12):
    sup = cnt / n_orders_mb
    conf_ab = cnt / item_counts[a]
    lift = sup / ((item_counts[a] / n_orders_mb) * (item_counts[b] / n_orders_mb))
    rows.append({"Product A": a, "Product B": b, "Orders": cnt,
                 "Support %": sup * 100, "Conf(A->B) %": conf_ab * 100, "Lift": lift})
print(f"Pre-Oct 2017 valid orders analyzed: {n_orders_mb:,}")
pd.DataFrame(rows).round(2)
"""),
        md("## 16. Seasonal Patterns (Full Years 2015–2017)"),
        code("""
seas = valid[valid["is_full_calendar_year"].astype(bool)].groupby(
    ["order_year", "order_month"], as_index=False
).agg(orders=("order_id", "nunique"), net_sales=("net_sales", "sum")).groupby("order_month", as_index=False).agg(
    avg_orders=("orders", "mean"), avg_net_sales=("net_sales", "mean"), std_net_sales=("net_sales", "std")
)
seas.round(2)
"""),
    ]
    return nb


def nb_07() -> Any:
    nb = nbf.v4.new_notebook()
    nb.metadata = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python", "version": "3.12"},
    }
    nb.cells = [
        md("""
# 07 — Time Series Analysis, Anomaly Detection & Transparent Forecasting

Analyses monthly valid revenue (`2015-01` – `2018-01`), rolling averages, running totals, MoM/QoQ/YoY growth, additive seasonal decomposition, statistical anomaly detection, and a transparent **chronological train/test forecast benchmark** comparing Naive, Seasonal Naive, and Holt-Winters / Linear-trend baselines.
"""),
        code(ROOT_BOOTSTRAP + """
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from statsmodels.tsa.seasonal import seasonal_decompose
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from scripts.config import TRANSFORMED_CSV_PATH
from scripts.viz_theme import apply_chart_theme, PALETTE, format_currency_axis

apply_chart_theme()
plt.rcParams["figure.dpi"] = 100
df = pd.read_csv(TRANSFORMED_CSV_PATH, low_memory=False)
valid = df[df["is_valid_order"].astype(bool)].copy()
valid["order_date"] = pd.to_datetime(valid["order_date"])

monthly = valid.groupby("order_year_month", as_index=False).agg(
    orders=("order_id", "nunique"),
    line_items=("order_item_id", "count"),
    net_sales=("net_sales", "sum"),
    profit=("profit", "sum"),
).sort_values("order_year_month").reset_index(drop=True)
monthly["dt"] = pd.to_datetime(monthly["order_year_month"] + "-01")
monthly["running_total"] = monthly["net_sales"].cumsum()
monthly["ma_3m"] = monthly["net_sales"].rolling(3).mean()
monthly["ma_6m"] = monthly["net_sales"].rolling(6).mean()
monthly["mom_pct"] = monthly["net_sales"].pct_change() * 100
monthly["yoy_pct"] = monthly["net_sales"].pct_change(12) * 100
ts = monthly.set_index("dt")["net_sales"].asfreq("MS")
monthly.tail(10).round(2)
"""),
        md("## 1. Quarter-over-Quarter Growth (Full Quarters 2015-Q1 – 2017-Q4)"),
        code("""
qtr = valid[valid["is_full_calendar_year"].astype(bool)].groupby("order_year_quarter", as_index=False).agg(
    orders=("order_id", "nunique"), net_sales=("net_sales", "sum"), profit=("profit", "sum")
).sort_values("order_year_quarter")
qtr["qoq_pct"] = qtr["net_sales"].pct_change() * 100
qtr["aov"] = qtr["net_sales"] / qtr["orders"]
display(qtr.round(2))
"""),
        md("## 2. Classical Additive Seasonal Decomposition (Pre-Shift Stable Window vs. Full Series)"),
        code("""
decomp = seasonal_decompose(ts.loc[: "2017-12-01"], model="additive", period=12)
fig = decomp.plot()
fig.set_size_inches(11.5, 7.5)
fig.suptitle("Additive Seasonal Decomposition (Jan 2015 – Dec 2017)", y=1.01)
plt.tight_layout(); plt.show()
"""),
        md("## 3. Time-Based Anomaly Detection (Rolling Z-Score & Regime Shift Identification)"),
        code("""
monthly["roll_mean_prev6"] = monthly["net_sales"].shift(1).rolling(6).mean()
monthly["roll_std_prev6"] = monthly["net_sales"].shift(1).rolling(6).std()
monthly["z_score_ts"] = (monthly["net_sales"] - monthly["roll_mean_prev6"]) / monthly["roll_std_prev6"]
anomalies = monthly[monthly["z_score_ts"].abs() > 2.5][["order_year_month", "orders", "line_items", "net_sales", "roll_mean_prev6", "z_score_ts"]]
print("Flagged monthly revenue anomalies (|rolling Z| > 2.5):")
display(anomalies.round(2))
"""),
        md("""
## 4. Transparent Forecasting Benchmark (Strict Chronological Train/Test Split)

Because **October 2017** triggered a structural regime shift (orders dropped from ~3.0 items/order to 1.0 item/order, cutting monthly net sales sharply), we evaluate forecasting **honestly across the stable pre-shift period** first:
- **Train:** `2015-01` – `2016-12` (24 months)
- **Test (pre-shift holdout):** `2017-01` – `2017-09` (9 months)
- **Models compared:**
  1. Naive Baseline (last observed training month)
  2. Seasonal Naive Baseline (same calendar month previous year)
  3. Additive Holt-Winters Exponential Smoothing (trend + seasonal, `period=12`)

We then show what happens if evaluated *through* the Oct 2017–Jan 2018 regime shift — explaining why **extrapolative forecasts fail across structural breaks**!
"""),
        code("""
def eval_metrics(y_true: np.ndarray, y_pred: np.ndarray, name: str) -> dict:
    err = y_true - y_pred
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    mape = float(np.mean(np.abs(err / y_true)) * 100)
    return {"Model": name, "MAE ($)": round(mae, 2), "RMSE ($)": round(rmse, 2), "MAPE (%)": round(mape, 2)}

train = ts.loc["2015-01-01":"2016-12-01"]
test_stable = ts.loc["2017-01-01":"2017-09-01"]
test_full = ts.loc["2017-01-01":"2018-01-01"]

pred_naive_s = np.repeat(train.iloc[-1], len(test_stable))
pred_snaive_s = ts.loc["2016-01-01":"2016-09-01"].values
hw = ExponentialSmoothing(train, trend="add", seasonal="add", seasonal_periods=12).fit(optimized=True)
pred_hw_s = hw.forecast(len(test_stable)).values

res_stable = pd.DataFrame([
    eval_metrics(test_stable.values, pred_naive_s, "Naive (Last Value)"),
    eval_metrics(test_stable.values, pred_snaive_s, "Seasonal Naive (t-12)"),
    eval_metrics(test_stable.values, pred_hw_s, "Holt-Winters (Add/Add)"),
])
print("Pre-Shift Stable Holdout (2017-01 to 2017-09):")
display(res_stable)

# Evaluate same models through the structural shift (2017-01 to 2018-01)
pred_naive_f = np.repeat(train.iloc[-1], len(test_full))
pred_snaive_f = np.concatenate([ts.loc["2016-01-01":"2016-12-01"].values, [ts.loc["2017-01-01"]]])
pred_hw_f = hw.forecast(len(test_full)).values
res_shift = pd.DataFrame([
    eval_metrics(test_full.values, pred_naive_f, "Naive (Last Value)"),
    eval_metrics(test_full.values, pred_snaive_f, "Seasonal Naive (t-12)"),
    eval_metrics(test_full.values, pred_hw_f, "Holt-Winters (Add/Add)"),
])
print("\\nIncluding Structural Break (2017-01 to 2018-01) — Error Spikes Post-Oct 2017:")
display(res_shift)

fig, ax = plt.subplots(figsize=(12, 5))
ax.plot(train.index, train.values, label="Train (2015–2016)", color=PALETTE["primary"], linewidth=2)
ax.plot(test_full.index, test_full.values, label="Actual (2017–Jan 2018)", color=PALETTE["dark"], linewidth=2.2, marker="o", markersize=4)
ax.plot(test_full.index, pred_snaive_f, label="Seasonal Naive", color=PALETTE["secondary"], linestyle="--", linewidth=1.8)
ax.plot(test_full.index, pred_hw_f, label="Holt-Winters Forecast", color=PALETTE["accent"], linestyle=":", linewidth=2.2)
ax.axvline(pd.Timestamp("2017-10-01"), color=PALETTE["negative"], linestyle="--", linewidth=1.4, label="Oct 2017 Regime Shift")
format_currency_axis(ax, "y")
ax.set_title("Chronological Forecast Benchmark — Stable Regime vs. Oct 2017 Break")
ax.set_ylabel("Valid Net Sales (USD)")
ax.legend()
plt.tight_layout(); plt.show()
"""),
        md("""
### Forecasting Conclusion & Limitations
- **Do NOT blindly extrapolate pre-Oct 2017 history into 2018!** Only 4 months exist under the new post-Oct 2017 single-item operating regime (`2017-10` to `2018-01`), which is **insufficient** to reliably fit a new seasonal model.
- Therefore, rather than publishing untrustworthy 12-month 2018 projections, we recommend accumulating **at least 12–18 months of post-shift observations** (or modeling pre-shift legacy departments separately from newly launched Oct 2017 departments).
"""),
    ]
    return nb


def main() -> None:
    NOTEBOOKS_DIR.mkdir(parents=True, exist_ok=True)
    builders = {
        "01_data_understanding.ipynb": nb_01,
        "02_data_cleaning.ipynb": nb_02,
        "03_data_transformation.ipynb": nb_03,
        "04_exploratory_analysis.ipynb": nb_04,
        "05_statistical_analysis.ipynb": nb_05,
        "06_business_analytics.ipynb": nb_06,
        "07_advanced_analytics.ipynb": nb_07,
    }
    for name, fn in builders.items():
        path = NOTEBOOKS_DIR / name
        nb = fn()
        nbf.validate(nb)
        nbf.write(nb, path)
        print(f"Wrote {path.name} ({len(nb.cells)} cells)")


if __name__ == "__main__":
    main()
