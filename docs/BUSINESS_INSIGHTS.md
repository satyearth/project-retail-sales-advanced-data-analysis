# Detailed Business Insights & Evidence Log

Every quantitative claim below is verified from the executed pipeline, SQLite star schema (`vw_valid_sales`), Excel workbook (`excel/Retail_Sales_Analytics.xlsx`), and executed Jupyter notebooks (`01`–`07`).

## 1. Scope & Revenue Integrity

- **Total recorded dataset:** 180,519 line items | 65,752 distinct orders | 20,652 customers.
- **Excluded (non-realized) orders:** 7,754 line items | 2,855 orders | **$1,409,737.30** excluded net sales (**$741,492.32** `SUSPECTED_FRAUD` across 4,062 items + **$668,244.99** `CANCELED` across 3,692 items).
- **Valid realized scope:** 172,765 line items | 62,897 orders | 20,261 active customers | **$35,214,429.67** gross sales | **$3,569,808.33** discounts | **$31,644,665.09** net sales | **$3,806,420.63** profit (**12.03%** margin) | **$503.12** true AOV (vs. **$183.17** line-item mean).

## 2. Critical Structural Finding: October 2017 Regime Shift

- **Pre-Oct 2017 (`2015-01` – `2017-09`):** 54,854 valid orders, 164,572 line items (**3.00 items/order**), **$29.46M** net sales, **$537.13** AOV.
- **Post-Oct 2017 (`2017-10` – `2018-01`):** 8,043 valid orders, 8,193 line items (**1.02 items/order**), **$2.18M** net sales, **$271.16** AOV (`2018-01` standalone: 2,037 valid orders, **$284,672.01** net sales, **$139.75** AOV).
- **Business impact:** Full-year revenue looked flat from **2015 ($10.62M)** to **2016 ($10.60M)** and dipped **-4.3%** in **2017 ($10.14M)** — *even though valid order count rose from 19,955 to 20,910 (+4.8%)*! The revenue dip reflects the catalog/checkout shift to single-item orders starting Oct 2017, **not** declining customer order volume.

## 3. Product, Category & Pareto Concentration

- **Department revenue leaders:** `Fan Shop` (**$14.73M**, 46.55% share, 11.95% margin), `Apparel` (**$6.86M**, 21.67%, 12.33%), `Golf` (**$3.96M**, 12.52%, 12.02%), and `Footwear` (**$3.44M**, 10.88%, 11.29%) drive **91.6%** of valid net sales.
- **Highest-margin departments:** `Fitness` (**13.23%**), `Outdoors` (**13.10%**), and `Technology` (**12.49%**). Lowest margins: `Book Shop` (**7.84%**), `Pet Shop` (**9.78%**), `Health and Beauty` (**10.17%**, 23.41% loss-making rows!).
- **Electronics disambiguation:** Grouping by `category_name` would have erroneously merged `Footwear / Electronics` (ID 13, 4 SKUs, `$98,939.75`, `$11,086.44` profit) with `Outdoors / Electronics` (ID 37, 7 SKUs, `$221,607.34`, `$27,423.62` profit).
- **Extreme Product Pareto:** Just **8 of 118 products (6.8%)** generate **80%** of valid revenue. Top 5 alone generate **60.6%** (led by *Field & Stream Sportsman 16 Gun Fire Safe*: **$5.96M**, 18.85% share).

## 4. Profitability Risk & Discounting Paradox

- **32,295 valid line items (18.69%) lose money**, totaling **-$3,708,393.18** in gross losses before offsetting profitable items.
- **Discounting effect is statistically significant but practically modest:** Discounted items average **$21.77** profit (median `$31.32`) vs. **$26.42** (median `$35.20`) full-price (Welch's `t = -3.99, p = 6.58e-5`; Mann-Whitney `p = 1.12e-16`).
- **Counterintuitive finding:** Loss-making line-item share sits between **18.27% and 19.02% across ALL discount bands** (0% through 20.01%+). Weighted margin stays between **11.70% and 12.95%**.
- **Statistical honesty:** Line-item `net_sales` explains very little of line-item `profit` (**Pearson `r = 0.1353`**, HC3 OLS **`R² = 0.0183`**). *Unit cost (COGS) data is required* to diagnose root causes of negative-profit lines.

## 5. Severe Fulfillment SLA Failures

- **Overall valid late-delivery risk rate:** **57.29%** of line items.
- **Shipping mode breakdown (`χ² = 40,058.7, Cramér's V = 0.4815` — large effect size!):**
  - `First Class` (9,602 orders): **1.00 day** scheduled vs. **2.00 days** actual → **100.00% late!**
  - `Second Class` (12,256 orders): **2.00 days** scheduled vs. **3.99 days** actual → **79.83% late!**
  - `Same Day` (3,407 orders): **0.00 days** scheduled vs. **0.48 days** actual → **47.93% late!**
  - `Standard Class` (37,632 orders): **4.00 days** scheduled vs. **3.99 days** actual → **39.77% late!**
- This SLA breach pattern holds **uniformly across all 5 global markets** (`56.84%–57.69%`), proving it is a **promise-setting / carrier-tier structural issue**, not an isolated regional bottleneck.

## 6. Fraud Concentration in `TRANSFER` Payments

- **`SUSPECTED_FRAUD` occurs exclusively on `TRANSFER` payments:** **8.23%** of all `TRANSFER` orders are flagged as suspected fraud, vs. **0.00%** on `CASH`, `DEBIT`, and `PAYMENT`.
- **Excluded revenue at risk by market:** `Europe` (**$420.8K**), `LATAM` (**$405.9K**), `Pacific Asia` (**$297.0K**), `USCA` (**$206.5K**), `Africa` (**$79.5K**).
- **Highest fraud-rate countries (≥500 orders):** Nicaragua (**2.77%**), Cuba (**2.69%**), Francia (**2.61%**), Brasil (**2.53%**), Colombia (**2.47%**).

## 7. Customer Segments, Retention, RFM & Market Basket

- **Segments drive volume, not ticket size:** `Consumer` (**51.88%**, $16.42M, AOV `$503.39`), `Corporate` (**30.40%**, $9.62M, AOV `$505.92`), `Home Office` (**17.72%**, $5.61M, AOV `$497.61`). Differences in order value are **not statistically significant** (`ANOVA F = 2.39, p = 0.092`; `Kruskal-Wallis H = 5.34, p = 0.069`).
- **Retention:** **80.87%** of 2015 buyers returned in 2016 (`8,064/9,971`); **70.56%** of 2016 buyers returned in 2017 (`7,091/10,050`); **5,714** purchased in all 3 full years. Jan 2015 cohort monthly repeat hovers steadily around **11%–12%** (`M1: 11.0%`, `M3: 12.2%`, `M6: 11.2%`, `M12: 11.9%`).
- **Customer Pareto:** Revenue is broad-based — **8,353 of 20,261 customers (41.2%)** generate 80% of valid net sales.
- **RFM spotlight:** `At Risk` holds **7,512 customers (37.1%)** representing **$17.37M (54.9% of historical revenue!)**; `Loyal Customers` represent **3,258 (16.1%)** and **$10.28M (32.5%)**; `Recent / New` surged to **7,453 (36.8%)** following the late-2017 influx of single-order buyers.
- **Market Basket warning (Pre-Oct 2017, 54,854 valid orders):** Top pairs appear frequently (`Nike CJ Elite 2 Cleat + Perfect Rip Deck`: 5,910 orders, 10.77% support), yet **Lift = 0.93–0.94 (< 1.0)** — indicating co-occurrence is driven by baseline popularity rather than positive cross-sell affinity!

## 8. Time-Series & Forecasting Assessment

- **Stable holdout (`2017-01` – `2017-09`):** Simple **Naive baseline (`MAE $34,324.67`, `MAPE 3.67%`)** outperformed both Seasonal Naive (`MAPE 4.41%`) and Holt-Winters (`MAPE 4.62%`).
- **Across the Oct 2017 break (`2017-01` – `2018-01`):** Error jumped ~9× (`MAPE 32.62%–33.67%`, `RMSE ~$237K–$242K`).
- **Decision:** With only 4 post-shift months (`2017-10`–`2018-01`), issuing 12-month 2018 projections is statistically irresponsible. Re-fit separate post-shift models after collecting 12–18 months of new-regime data.
