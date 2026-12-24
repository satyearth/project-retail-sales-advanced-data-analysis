# Dataset Attribution & Licensing

## Selected Dataset

- **Name:** DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS (Version 5)
- **Authors:** Fabián Constante, Fernando Silva, António Pereira
- **Canonical Source (DOI):** [https://data.mendeley.com/datasets/8gx2fvg2k6/5](https://data.mendeley.com/datasets/8gx2fvg2k6/5) (`10.17632/8gx2fvg2k6.5`)
- **License:** [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/)
- **Permitted Use:** Free to share, copy, redistribute, adapt, transform, and build upon for any purpose (including portfolio, educational, and commercial analysis) with proper attribution.

## Why Not Sample - Superstore?

The reference concept repository (`dndn15/MySQL-Python-Data-Analytics-Mini-Project`) uses a 9,994-row retail store CSV matching Tableau's proprietary **Sample - Superstore** dataset. Because Tableau/Salesforce does not attach a formal open redistribution license (such as CC0, MIT, or CC BY 4.0) to standalone copies of Sample - Superstore, standalone redistribution rights are legally unclear. To satisfy open reuse and redistribution requirements cleanly, this project uses the **CC BY 4.0 DataCo Smart Supply Chain dataset**, which provides all required retail transactional fields plus richer global geography, order status, payment method, and actual-vs-scheduled shipping performance across 180,519 order line items.

## Files & Integrity

| File | Committed | Size (bytes) | SHA-256 | Notes |
| --- | :---: | ---: | --- | --- |
| `data/raw/DataCoSupplyChainDataset.csv.gz` | Yes | 18,106,580 | Compressed archive of raw CSV | Keeps repository well below GitHub file-size limits |
| `data/raw/DataCoSupplyChainDataset.csv` | No (gitignored) | 95,729,629 | `994b3c8d24049cc46bf20e8161fedece9a9b95376cc0dc929921d76cf6b9bc0d` | Regenerate via `python scripts/download_data.py --ensure-raw` |
| `data/raw/DescriptionDataCoSupplyChain.csv` | Yes | 3,391 | `1812b786861128b67c88dd979379b124915b43da099e0617a34c11d4daea03b7` | Official variable description file |

### Provenance Note on Line Endings

Mendeley Data's direct file endpoint is protected by an automated browser challenge, so the raw files were fetched from a public mirror (`ashishpatel26/DataCo-SMART-SUPPLY-CHAIN-FOR-BIG-DATA-ANALYSIS`) and verified against Mendeley Data's public API byte lengths:
- `DataCoSupplyChainDataset.csv`: `95,910,149` bytes (CRLF on Mendeley) minus `180,520` line endings (`180,519` rows + `1` header) = `95,729,629` bytes (LF).
- `DescriptionDataCoSupplyChain.csv`: `3,444` bytes (CRLF on Mendeley) minus `53` line endings = `3,391` bytes (LF).

## Summary Specifications

- **Rows (order line items):** 180,519
- **Columns (raw):** 53
- **Distinct Orders:** 65,752
- **Distinct Customers:** 20,652
- **Distinct Products:** 118 across 51 Category IDs (50 unique names; `Category Id` 13 and 37 are both named `Electronics`) and 11 Departments
- **Order Date Range:** 2015-01-01 00:00:00 to 2018-01-31 23:38:00
- **Source Encoding:** `latin-1` (ISO-8859-1) — decoded cleanly to UTF-8 during cleaning

## Known Limitations

- Contains **fictional/anonymized** customer names, masked `Customer Email` (`XXXXXXXXX`), and masked `Customer Password` (`XXXXXXXXX`).
- `Product Description` is 100% null; `Order Zipcode` is 86.2% null (mostly non-US destinations).
- **2017–2018 basket regime shift:** Starting in October 2017, average line items per order shift from ~3.0 to ~1.0 (new retail departments launch as single-item orders). Annual comparisons must therefore distinguish full calendar years (`2015`–`2017`) from partial year `2018` (`2018-01` only).
- `Order Country` and `Customer Country` contain Spanish labels (e.g., `EE. UU.`, `Estados Unidos`, `Francia`, `Alemania`) — standardized selectively where unambiguous while keeping raw traceability.
