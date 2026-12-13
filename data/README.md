# Data

| File | Source | In repo? |
|---|---|---|
| `raw/fred_SP500.csv`, `raw/fred_NASDAQCOM.csv`, `raw/fred_DCOILWTICO.csv`, `raw/fred_DEXUSUK.csv` | FRED, Federal Reserve Bank of St. Louis | Yes (small) |
| `raw/uci_credit_default.xls` | UCI *Default of Credit Card Clients* | No, run `download_data.py` |
| `raw/uci_online_retail.xlsx` | UCI *Online Retail* | No, run `download_data.py` |

The market-risk projects use a fixed window (2018-01-01 to 2026-12-03), so results are reproducible even if the FRED files are refreshed.
