# Verification record

These results come from the project audit on Windows with Python 3.12.16, MySQL Community Server 8.0.44 and Excel 16.0.19127.21032. The temporary MySQL instance ran at `127.0.0.1:3307` with `ONLY_FULL_GROUP_BY`, `STRICT_TRANS_TABLES`, `NO_ZERO_IN_DATE`, `NO_ZERO_DATE`, `ERROR_FOR_DIVISION_BY_ZERO` and `NO_ENGINE_SUBSTITUTION`. It was removed after testing.

## Reconciliation

Totals exclude canceled orders and those flagged for suspected fraud. SQLite and pandas agree at the precision shown. Excel reports active customers by segment only.

| Metric | MySQL | SQLite and pandas | Excel |
| --- | ---: | ---: | ---: |
| Lines | 172,765 | 172,765 | 172,765 |
| Orders | 62,897 | 62,897 | 62,897 |
| Active customers | 20,261 | 20,261 | By segment |
| Gross sales | $35,214,428.98 | $35,214,429.67 | $35,214,429.67 |
| Net sales | $31,644,664.75 | $31,644,665.09 | $31,644,665.08 |
| Profit | $3,806,420.63 | $3,806,420.63 | $3,806,420.63 |
| Profit margin | 12.03% | 12.03% | 12.03% |
| Average order value | $503.12 | $503.12 | $503.12 |
| Late delivery risk | 57.29% | 57.29% | 57.30% |

- MySQL rounds each amount to four decimals. Compared with six-decimal inputs, gross sales differ by $0.69 and net sales by $0.34.
- Excel sums 37 rounded monthly sales totals, a $0.01 difference. Its unweighted average of monthly late rates is 0.01 percentage points above the line-weighted rate.
- Q58 counts 8,352 buyers at or below 80% cumulative sales. Python includes the buyer who crosses the threshold (8,353).
- Q59 and Python agree on At Risk (7,512 buyers, $17,373,878). SQL `NTILE(5)` and pandas `rank(method="first")` resolve frequency ties differently, yielding 3,236 and 3,258 Loyal Customers respectively.

## Recorded checks

| Check | Result |
| --- | --- |
| [Source integrity](../data/README.md) and [cleaning](../data/processed/data_quality_report.json) | CSV hashes matched. All 180,519 lines remained. |
| [MySQL load](DATA_MODEL.md#mysql-setup) | Staging, order items and facts each held 180,519 lines for 65,752 orders. Reloading normalization and the star schema preserved valid counts, sales and profit. |
| [SQL validation](../sql/validation.sql) | No duplicates, orphan keys, negative quantities or sales, reversed dates or net discrepancies over $0.02. Electronics IDs 13 and 37 remained separate. |
| [MySQL analytics](../sql/analytics.sql) | 72/72 passed in 35.81 seconds. Q48 took 2.22 seconds, Q62 took 2.01 and all others took under two. |
| SQLite mirror | 14 tables, two views, matching totals and no foreign key violations |
| [Tests](../tests/) | 13/13 passed in 5.40 seconds, including eight unit or boundary tests and five integration tests |
| Dependencies and security | `python -m pip check` passed. `bandit -r scripts/ tests/ -ll -q` returned 0 with no high or medium findings. |
| [Notebooks](../notebooks/) and [charts](../visuals/) | All 49 code cells ran across seven notebooks without errors. Review covered 16 PNGs and confirmed three interactive HTML files. |
| [Excel workbook](../excel/Retail_Sales_Analytics.xlsx) | Nine sheets, four charts and 833 formulas. Excel COM recalculated all formulas with zero errors. The year selector is `Dashboard!C4`. |
| [DAX](DAX_MEASURES.md) | The audit checked 23 distinct column references across 52 measures against the schema. All matched. The formulas remain unexecuted in Power BI. |

## Fixes from the audit

- Renaming `year_month` to `year_month_label` resolved MySQL error 1064. The SQL parser now ignores semicolons in inline comments outside quoted strings.
- Q13 now uses a left join and a null check. It returned 391 customers without valid orders in 0.281 seconds, down from over 250 seconds.
- After CI run 51571321363 failed to import `scripts`, [pytest.ini](../pytest.ini) set the project path and [CI](../.github/workflows/ci.yml) switched to `python -m pytest`.
- HTTPS validation and fixed count queries addressed Bandit B310 and B608. Charts 02, 11, 12 and 14 received spacing, ranking, annotation and currency fixes.

## Privacy and limits

The audit found no evidence of real personal data or secrets. Email and phone scans across data, the workbook, code, notebooks, reports and documentation returned zero matches. Raw email and password fields each contained only `XXXXXXXXX`. The four commits reviewed contained public Git author metadata, including author email, but no committed `.env`, API keys, tokens or passwords.

The published archive retains synthetic names and streets. Mary appeared on 65,150 lines and Smith on 64,104. Cleaning drops names, streets, emails and passwords and adds `customer_code` (`CUST-XXXXX`). Processed data and customer tables omit these personal fields. Notebook previews omit names, streets and the local user path. The Excel sample excludes names and streets.

The [business findings](BUSINESS_INSIGHTS.md) describe associations. Unit costs and actual freight expenses are missing. Only four months follow the October 2017 basket change, including January as the only month of 2018. No full-year forecast was issued.
