# Dataset and license

Fabián Constante, Fernando Silva and António Pereira (2019). [DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS, version 5](https://data.mendeley.com/datasets/8gx2fvg2k6/5). Mendeley Data, DOI `10.17632/8gx2fvg2k6.5`.

[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) allows sharing and adaptation, including commercial use. Credit the authors, link to the license and identify changes. This project converts Latin-1 to UTF-8, cleans fields and adds metrics. See the [data dictionary](../docs/DATA_DICTIONARY.md).

## Source and integrity

The original download required a browser check, so the project used a [public mirror](https://github.com/ashishpatel26/DataCo-SMART-SUPPLY-CHAIN-FOR-BIG-DATA-ANALYSIS). Its LF line endings account for the byte differences from Mendeley's CRLF files. The checksums below apply to the local files.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| [Compressed source](raw/DataCoSupplyChainDataset.csv.gz) | 18,106,580 | `af63d3e1ffe97decbdbcaf27b0e2875561d730858372e783c6c39ce7d9fe33ab` |
| `DataCoSupplyChainDataset.csv` (local only) | 95,729,629 | `994b3c8d24049cc46bf20e8161fedece9a9b95376cc0dc929921d76cf6b9bc0d` |
| [Field descriptions](raw/DescriptionDataCoSupplyChain.csv) | 3,391 | `1812b786861128b67c88dd979379b124915b43da099e0617a34c11d4daea03b7` |

Mendeley lists 95,910,149 and 3,444 bytes for the two CSVs. The differences match 180,520 and 53 line endings. From the repository root, `python -m scripts.download_data --ensure-raw` extracts the archive if needed and checks both CSVs.

## Coverage

The 53 source fields describe 180,519 lines, 65,752 orders, 20,652 customers and 118 products across 51 category IDs and 11 departments. Orders span 1 January 2015 through 31 January 2018. Compare full years only through 2017.

The archive retains masked credentials and synthetic customer details. Cleaning removes those fields. Destination labels remain in Spanish, and 86.24% of destination ZIP codes are missing. See the [privacy review](../docs/VERIFICATION.md).
