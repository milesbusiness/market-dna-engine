# TradeStore — Data Coverage & Gap Analysis
**As of:** 2026-06-16  **Store:** `E:\TradeStore\`
**Purpose:** Map exactly what historical data exists (from→to per symbol) and what must be
downloaded from brokers to reach the current day. Per-symbol detail in
[`coverage_report.csv`](coverage_report.csv).

---

## 1. How Data Is Stored

```
E:\TradeStore\
  NSE\EQ\daily\SYMBOL\YEAR.parquet        ← stock spot, EOD
  NSE\EQ\minute\SYMBOL\YEAR.parquet       ← stock spot, 1-min
  NSE\INDEX\minute\SYMBOL\YEAR.parquet    ← index spot, 1-min
  NSE\NFO\FUTURES\minute\SYMBOL\YEAR.parquet
  NSE\NFO\FUTURES\daily\SYMBOL.parquet    ← FLAT (all years in one file)
  NSE\NFO\OPTIONS\daily\SYMBOL\YEAR.parquet
  NSE\NFO\OPTIONS\minute\SYMBOL\YEAR.parquet
  MCX\FUTURES\minute\SYMBOL\YEAR.parquet
  MCX\TICK\YYYY-MM-DD.parquet             ← date-partitioned
  NSE\TICK\YYYY-MM-DD.parquet
  REFERENCE\<scripmaster>.parquet
```
- Format: Snappy-compressed Parquet, year-partitioned (except NFO-fut-daily=flat, tick=per-day).
- Schemas: EQ (9 cols), FUT (13: +expiry/oi/oi_change/settle), OPT (15: +strike/option_type).
- `date` is IST, timezone-naive. `symbol` is clean (no -EQ suffix). `source` records provenance.
- Full schema reference: [`TRADESTORE_DATA_MODEL.md`](TRADESTORE_DATA_MODEL.md).

---

## 2. Coverage Summary (10,184 symbols scanned)

| Category | Symbols | Earliest | Latest | Gap to today | Status |
|----------|--------:|----------|--------|-------------:|--------|
| NSE Stocks (spot) — daily | 4,298 | 1997-05-02 | **2026-05-22** | ~25 d | 🟢 near-current |
| NSE Stocks (spot) — minute | 4,396 | 2011* | **2026-05-29** | ~18 d | 🟢 near-current |
| NSE Index (spot) — minute | 19 | 2015-01-02 | 2026-06-05 (NIFTY only) | mixed | 🟡 only NIFTY current |
| NSE Stock Futures — minute | 646 | 2008-01-01 | **2024-02-27** | ~840 d | 🔴 ~2.3 yr behind |
| NSE Stock Futures — daily | 439 | 2010-01-04 | **2026-05-22** | ~25 d | 🟢 near-current |
| NSE Options — daily | 349 | 2006-04-07 | **2023-04-13** | ~1,160 d | 🔴 ~3.2 yr behind |
| NSE Options — minute | 2 | 2021-01-01 | 2022-11-17 | ~1,307 d | 🔴 sparse (2 syms) |
| MCX Commodities Fut — minute | 24** | 2018-10-01 | **2023-11-12** | ~950–1,250 d | 🔴 ~2.7 yr behind |

\* EQ/minute has some bad-date contamination (filenames showing 1990/2027) — real range is ~2011→2026-05-29.
\** MCX shows 35 dirs but ~11 are an NSE-stock data leak (RELIANCE, SBIN, PVRINOX… dated 2023-06-14→16) — true commodities = 24.

---

## 3. What's Pending to Reach 2026-06-16 (download targets)

### 🟢 Nearly current — only need last ~3-4 weeks
- **NSE Stocks spot (daily + minute)** — last bar ~2026-05-22/29. Fetch **2026-05-23 → 2026-06-16**.
- **NSE Stock Futures daily** — last ~2026-05-22. Fetch **2026-05-23 → 2026-06-16**.

### 🟡 Partially current
- **NSE Index spot (minute)** — only **NIFTY** is current (→2026-06-05). All others are stale:
  - BANKNIFTY, FINNIFTY, INDIAVIX → stuck at **2023-01-12** (need 2023-01 → 2026-06)
  - Sectoral (NIFTYAUTO/IT/PHARMA/etc.) → stuck at **2022-11-24** (need 2022-11 → 2026-06)
  - Currency (USDINR-I/EURINR-I/GBPINR-I/JPYINR-I) → stuck at **2022-11** (need 2022-11 → 2026-06)

### 🔴 Major gaps — multi-year downloads needed
- **NSE Stock Futures minute** — ends **2024-02-27**. Fetch **2024-03 → 2026-06** (~2.3 yr) for all 646 symbols.
- **NSE Options daily** — ends **2023-04-13**. Fetch **2023-04 → 2026-06** (~3.2 yr) for all F&O underlyings.
- **NSE Options minute** — only 2 symbols exist. Effectively need to build the whole dataset from brokers.
- **MCX Commodities futures minute** — ends **~2023-05 to 2023-11** (varies). Fetch **2023 → 2026-06** (~2.7 yr).
  - Bullion (GOLD/GOLDM/SILVER…): end 2023-05/06
  - Base metals (COPPER/ZINC/LEAD/ALUMINIUM): end 2023-05 to 2023-10
  - Energy (CRUDEOIL/NATURALGAS): end 2022-12 to 2023-06

### Tick data (separate)
- MCX/TICK + NSE/TICK exist only for **2023-08 to 2023-09** (a special L2/L1 capture). Not continuous;
  treat as a one-off research dataset, not something to "catch up".

---

## 4. Data Quality Caveats (handle in download/merge code)

1. **EQ/minute bad dates — FIXED 2026-06-16.** pandas datetime64 bound-overflow garbage
   (years 1677-2007 and 2027-2262, tiny 1-9 row files) across ~50 symbols (MCX, EICHERMOT,
   BAJAJ-AUTO, MAHSCOOTER, ZYDUSWELL, …). Store-wide sweep deleted all stray-year files
   (kept 2008-2026). 0 remain — EQ/minute dates are now clean.
2. **MCX data leak — FIXED 2026-06-16.** 11 NSE-stock folders (RELIANCE, SBIN, SAIL, PVRINOX,
   RBLBANK, RECLTD, RAIN, RAMCOCEM, SBICARD, SBILIFE, "NIFTY FINANCIAL") removed from
   MCX/FUTURES/minute. Now exactly **24 real commodities**. Their legit data remains in NSE/EQ
   and NSE/NFO/FUTURES.
3. **NFO Futures daily is flat** — `SYMBOL.parquet` (no year subfolder). Read differently.
4. **Options symbol = underlying root** — contracts identified by (date, expiry, strike, option_type),
   not by a per-contract filename.
5. **`expiry` dtype varies** — coerce `pd.to_datetime(...).dt.date` before use.

---

## 5. Recommended Broker-Download Plan

To bring everything to 2026-06-16, prioritise by gap size:

| Priority | Dataset | Range to fetch | Notes |
|----------|---------|----------------|-------|
| 1 | NSE Options daily | 2023-04 → 2026-06 | Biggest analytical value; bhavcopy or broker chain API |
| 2 | NSE Stock Futures minute | 2024-03 → 2026-06 | 646 symbols, near-month + next-month contracts |
| 3 | MCX commodities minute | 2023 → 2026-06 | 24 commodities, all active contracts |
| 4 | NSE Index spot minute | 2022-11/2023-01 → 2026-06 | 18 indices (NIFTY already current) |
| 5 | NSE Stocks spot (daily+min) | 2026-05-23 → 2026-06-16 | Top-up only |
| 6 | NSE Stock Futures daily | 2026-05-23 → 2026-06-16 | Top-up only |

**Ingest pattern for new broker data:** match the existing schema (EQ/FUT/OPT), tag with the
broker's `source` label, and write via the same year-partitioned layout. The merge in
`market_db.py` (`_merge_and_save`) deduplicates on the natural key with `SOURCE_PRIORITY`, so
re-downloading overlapping ranges is safe — higher-priority sources win, gaps get filled.

**To know each symbol's exact resume point:** read `coverage_report.csv` column `end_date`,
add 1 trading day, and request from there to today. Regenerate the CSV anytime with
`python F:\Trade\coverage_report.py`.

---

*Generated 2026-06-16 from live store scan (parquet footer statistics). Per-symbol detail: coverage_report.csv*
