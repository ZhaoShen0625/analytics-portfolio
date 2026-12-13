# Commodity Trade Data Quality Monitor

Simulated data (seed 13). Run: `python trade-data-quality-sql/analysis.py` (pandas, numpy, sqlite3).

The dataset has 5,175 crude-oil cargo records from three sources: AIS feed, port agents and customs. I injected six kinds of issue into it: missing fields, volumes above vessel capacity, arrival before departure (a time-zone error), records arriving more than 3 days late, duplicates and volume revisions. Six SQL rules then check the data. The duplicate and revision rules use the window functions ROW_NUMBER and LAG.

| Rule | Injected | Flagged | Recall |
|---|---|---|---|
| Missing field | 100 | 103 | 100% |
| Impossible volume | 50 | 52 | 100% |
| Arrival before departure | 50 | 51 | 100% |
| Late record | 150 | 237 | 100% |
| Duplicate | 100 | 100 | 100% |
| Revision | 75 | 75 | 100% |

- **All 525 injected issues were caught**, with overall precision of 85%.
- **No clean record was flagged.** Every extra flag traces back to a record that already carried another issue. For example, a corrupted arrival time also makes the record look late, and a duplicate of a bad row repeats that row's issue. The exception log keeps these links so analysts can fix the root record once.
- **The AIS feed accounts for about half of all issues**, so it is the first source to follow up with the vendor.
- 90% of records are clean.

**Limitations.** Simulated data; the late-record threshold (3 days) and vessel capacities are assumptions.
