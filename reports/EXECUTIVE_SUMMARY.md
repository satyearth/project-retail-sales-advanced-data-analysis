# Executive Summary — Retail Sales Advanced Data Analysis

**Scope:** 180,519 order line items | 65,752 orders | 20,652 customers | 5 global markets | Jan 2015 – Jan 2018  
**Source:** DataCo Smart Supply Chain Dataset (DOI: `10.17632/8gx2fvg2k6.5`, **CC BY 4.0**)

---

## Key Headline KPIs (Valid Realized Orders)

| KPI | Value | Analytical Context |
| --- | ---: | --- |
| **Valid Net Sales** | **$31,644,665.09** | Excludes $1.41M in Canceled ($668.2K) & Suspected Fraud ($741.5K) orders |
| **Valid Profit** | **$3,806,420.63** | Net of -$3.71M gross losses across 32,295 loss-making line items |
| **Profit Margin %** | **12.03%** | Weighted (`SUM(profit) / SUM(net_sales)`) |
| **Valid Distinct Orders** | **62,897** | 172,765 valid line items (2.75 avg lines/order) |
| **True Order-Level AOV** | **$503.12** | **2.75× higher** than line-item mean ($183.17) — grain matters |
| **Active Valid Customers** | **20,261** | 80.87% retention (2015→2016); 70.56% (2016→2017) |
| **Late Delivery Risk Rate** | **57.29%** | Driven systematically by expedited shipping SLA gaps |

---

## Five Most Important Findings

1. **Fulfillment SLA Crisis on Expedited Tiers:** `First Class` shipping breaches its 1-day promise on **100.0% of orders** (actual avg: 2.00 days), and `Second Class` misses its 2-day promise on **79.8% of orders** (actual avg: 3.99 days) — a large, system-wide effect (`χ² = 40,058.7, Cramér's V = 0.4815`).
2. **100% of Suspected Fraud Concentrates in `TRANSFER` Payments:** **8.23%** of `TRANSFER` orders are flagged as suspected fraud ($741.5K excluded), versus **0.00%** on `CASH`, `DEBIT`, and `PAYMENT`.
3. **Oct 2017 Structural Regime Shift Reshaped Revenue & Forecasting:** Orders moved from **3.00 items/order ($537.13 AOV)** before Oct 2017 to **1.02 items/order ($271.16 AOV; $139.75 in Jan 2018)** afterward. Consequently, extrapolative forecasts jumped from **3.67% MAPE** (pre-shift Naive baseline) to **32.6%–33.7% MAPE** across the break.
4. **Extreme SKU Concentration vs. Unexplained Profit Variance:** Only **8 of 118 products (6.8%)** generate **80%** of valid revenue (top 5 = 60.6%). Meanwhile, 18.7% of line items lose money across *every* discount band (0% to 20%+), and `net_sales` explains only **1.83%** of profit variance (`R² = 0.0183`).
5. **High-Value Retention Risk:** **7,512 `At Risk` RFM customers (37.1%)** account for **$17.37M (54.9%)** of historical revenue, while segment-level AOV is virtually identical across Consumer (`$503.39`), Corporate (`$505.92`), and Home Office (`$497.61`, `p = 0.092`).

---

## Prioritized Actionable Recommendations

| Priority | Action | Target Impact | Evidence Basis |
| :---: | --- | --- | --- |
| **P1** | **Reset or re-route First & Second Class SLAs** (align promise to realistic 2-day / 4-day transit or upgrade carrier capacity). | Cut customer dissatisfaction & SLA breaches affecting 21,858+ expedited orders. | `First Class` 100% late; `Second Class` 79.8% late (`V = 0.4815`). |
| **P1** | **Add step-up fraud verification exclusively on `TRANSFER` checkout**, prioritizing Europe, LATAM, and top-rate markets (Nicaragua, Cuba, France, Brazil, Colombia). | Protect up to **$741.5K** in suspected-fraud revenue at minimal friction to Debit/Cash/Payment buyers. | 100% of suspected fraud occurs in `TRANSFER` (8.23% rate vs 0.00%). |
| **P2** | **Launch targeted win-back campaigns for the 7,512 `At Risk` multi-order buyers** rather than blanket segment discounts. | Re-activate cohort representing **$17.37M (54.9%)** historical revenue. | Segment AOV is flat (`p = 0.092`); RFM shows concentration in lapsed buyers. |
| **P2** | **Protect supply & availability of the top 8 core SKUs** while capturing unit-cost (COGS) & freight-cost fields upstream. | Safeguard 80% of top-line revenue and uncover true root cause of -$3.71M gross line losses. | 8/118 SKUs = 80% rev; OLS `R² = 0.0183` proves missing cost drivers. |
| **P3** | **Do not bundle top-sellers blindly; test true affinity pairs** and separate reporting pre- vs. post-Oct 2017. | Prevent distorted YoY KPIs, poor bundle lifts, and unreliable 2018 forecasts. | Top pairs have **Lift = 0.93–0.94**; Naive MAPE hits 32.6% post-break. |

---

## Key Limitations

- **Unit-cost (COGS) and actual freight expenses** are absent from the source dataset; correlation/regression results do not establish causation.
- **2018 contains January only** and reflects a single-item-per-order regime; annual forecasts should be deferred until 12–18 months of post-shift history accumulate.
- **Customer records are synthetic/anonymized** and destination country labels preserve UTF-8 Spanish strings from the original source.
