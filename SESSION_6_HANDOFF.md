# TradeStore — Session 6 Handoff & Full Project History
**Date:** 2026-06-17  **Store:** `E:\TradeStore\`  **Pipeline:** `F:\Trade\market_db.py`
**Read this first at the start of Session 6.** It combines Sessions 1–5.

---

## 0. TL;DR — Where things stand
- **TradeStore is COMPLETE and CLEANED.** ~3 billion rows across all in-scope asset classes.
- All **30 configured sources** + **all extra data folders** on E:\python and F:\Trade are ingested and verified.
- Data-quality issues (bad dates, MCX leak) are **fixed**.
- **Only remaining work = broker downloads to reach the current day** (data largely ends 2023–2024; today is 2026).
- Reference docs already written: `TRADESTORE_DATA_MODEL.md`, `TRADESTORE_COVERAGE.md`, `TRADESTORE_ARCHITECTURE.md`, `coverage_report.csv`.

---

## 1. What the project is
A consolidated historical market-data store for **backtesting + live trading**, built from 30+ raw broker/exchange data dumps (Fyers, ICICI, AngelOne, Shoonya, 5Paisa, Dhan, NSE bhavcopies, MCX) unified into one clean, year-partitioned Parquet store.

**Scope:** NSE (stocks spot, index spot, stock/index futures, options) + MCX (commodity futures). Plus tick data and instrument-master reference.

---

## 2. Store layout (how data is stored)
```
E:\TradeStore\
  NSE\EQ\daily\SYMBOL\YEAR.parquet        stock spot EOD          (9-col EQ schema)
  NSE\EQ\minute\SYMBOL\YEAR.parquet       stock spot 1-min        (9-col)
  NSE\INDEX\minute\SYMBOL\YEAR.parquet    index spot 1-min        (9-col)
  NSE\NFO\FUTURES\minute\SYMBOL\YEAR.parquet   stock/idx fut 1-min (13-col FUT)
  NSE\NFO\FUTURES\daily\SYMBOL.parquet    FUTURES daily — FLAT (no year subdir!) (13-col)
  NSE\NFO\OPTIONS\daily\SYMBOL\YEAR.parquet    options EOD        (15-col OPT)
  NSE\NFO\OPTIONS\minute\SYMBOL\YEAR.parquet   options 1-min      (13-col)
  MCX\FUTURES\minute\SYMBOL\YEAR.parquet  commodity fut 1-min     (13-col)
  MCX\TICK\YYYY-MM-DD.parquet             L2 order book (35-col)  — per-day
  NSE\TICK\YYYY-MM-DD.parquet             L1 quotes (17-col)      — per-day
  REFERENCE\<scripmaster>.parquet         instrument masters
```
- Snappy Parquet, year-partitioned (except NFO-fut-daily=flat SYMBOL.parquet, tick=per-day).
- `date` = IST, tz-naive. `symbol` clean (no -EQ suffix). `source` column = provenance.
- **Full schemas + read patterns:** see `F:\Trade\TRADESTORE_DATA_MODEL.md`.

---

## 3. The 30 sources (source → destination)
Full table in `TRADESTORE_DATA_MODEL.md` §Appendix. Roots: `E_ROOT=E:\python`, `F_ROOT=F:\Trade`.
Sources merge into shared destinations and dedup by natural key with **SOURCE_PRIORITY**
(NSE=1, ICICI=1, FYERS=2, MCX=2, ANGELONE=3, SHOONYA=4, 5PAISA=5). Lower number wins on overlap.

---

## 4. Session-by-session history

### Session 1 — Initial build
- Built `market_db.py` v3: 30 sources, unified readers, 5 schemas, dedup/validate pipeline.
- Ingested sources 1–21, 24. Bugs fixed: `as_completed` drain bug; WORKERS 120→32 (OOM).

### Session 2 — Verification + bug hunt
- Verified sources 1–23 (AngelOne 22/23 via depth-limited scan `verify_angelone_22_23.py`).
- Found & fixed 2 silent failures in `market_db.py`:
  1. **REFERENCE writer** — `_read_csv` returned None for scripmaster (no date col); switched to direct `pd.read_csv`.
  2. **Tick CSV parser** — variable column counts; added `on_bad_lines="skip"`.

### Session 3 — Pipeline completion (the long grind)
- Source 25 (NSE-iEOD-Futures, 297K extracted files) + 26 (NSE bhavcopies options) ran for many hours.
- Repeated crashes diagnosed & fixed in `market_db.py`:
  - WORKERS 32→8 (OOM under 32 parallel)
  - **Checkpoint I/O death** — was rewriting the full 240K-entry JSON *per file*; changed to flush every 100 files; in-memory set not list.
  - **0-row files used `f.name` not `f.stem`** → never checkpointed → reprocessed every run. Fixed.
  - `PYTHONIOENCODING=utf-8` to stop `→` cp1252 log crash.
- `watchdog_ingest.py` auto-restarts on crash; it finished sources 26/29/30 overnight.
- **All 30 sources COMPLETE.** Tick data (MCX L2, NSE L1) landed. 3 scripmasters in REFERENCE.

### Session 4 — Data model doc + gap fill + audit
- Wrote `TRADESTORE_DATA_MODEL.md` (schemas, layout, read patterns for app-building).
- **Full audit** (`full_audit.py`, parquet-metadata row counts): **2,893,014,701 rows / 119,914 parquets / 0 errors**.
- Found + fixed **1 corrupt file** (`INDUSINDBK/2018.parquet`, 4-byte stub) → rebuilt to 93,807 rows (`recover_v2.py`).
- Found + fixed **9-column iEOD bug** in `_read_ieod` (2018+ files have OI col; old reader mis-parsed 9-col files).
- **OPTIONS/daily 2020–2023 gap fill** (`fill_options_gap.py`): sources 15/16 were marked done but empty; filled NIFTY+BANKNIFTY (447,904 rows).
- Verified extra paths: AdditionalHistoricalData (ingested via own `add_ingest.py`), E:\NIFTY (=source 15), F:\ICICI-Minute-EQ (redundant). Ingested **E:\NewHistoricalData** (`new_ingest.py`) — +53 symbols + 2026 minute coverage.

### Session 5 (this session) — Cleanup + exhaustive sweep + bhavcopy ingest
- **Data-quality fixes:**
  - EQ/minute bad dates (pandas datetime64 overflow, years 1677–2262) across ~50 symbols (MCX, EICHERMOT, BAJAJ-AUTO…). Swept stray-year files + row-level cleaned 46 symbols (`fix_baddates_all.py`, `fix_rowdates.py`). 0 remain.
  - **MCX data leak** — 11 NSE-stock folders removed from MCX/FUTURES/minute → now exactly **24 real commodities**.
- **Delete-readiness verification** (`verify_before_delete.py`): all 30 sources + extras confirmed present.
- **Exhaustive sweep** of E:\python + F:\Trade (`scan_all_data.py`) — found ~45 GB outside the 30 sources:
  - Ingested **F:\Trade\Old\1minute** (10.66 GB AngelOne token-keyed minute 2016–2021) via `old1min_ingest.py` (token→symbol from OpenAPIScripMaster.json; ~87% redundant, dedup-dropped).
  - Ingested **1,788 NSE F&O bhavcopies** (`nse\Derivatives` 2016–2023) + equity bhavcopies (`nse\EquityMarketReport` 2016–2022) via `bhavcopy_ingest.py` (month-batched to avoid OOM). **+44M option rows, OPTIONS/daily 349→408 underlyings, FUTURES/daily 440→471 symbols.**
  - Identified duplicates/garbage: `Old\500`/`Old\Day` (empty AngelOne dumps), `DailyHistoricalData\Data.zip` (=dup of Sttocks-Data.zip), `App\*` (code), `nse\DebtMarketReport` (out of scope).

---

## 5. Current coverage (as of 2026-06-17)
| Category | Symbols | Latest data | Gap to today |
|----------|--------:|-------------|-------------:|
| NSE Stocks spot — daily | 4,298 | 2026-05-22 | ~26 d (near-current) |
| NSE Stocks spot — minute | 4,396 | 2026-05-29 | ~19 d (near-current) |
| NSE Index spot — minute | 19 | NIFTY 2026-06; rest 2022–2023 | only NIFTY current |
| NSE Stock Futures — minute | 646 | 2024-02-27 | ~840 d |
| NSE Stock Futures — daily | 471 | 2026-05-22 | ~26 d |
| NSE Options — daily | 408 | 2023-04 | ~3 yr (breadth full 2006–2023) |
| NSE Options — minute | 2 | 2022-11 | sparse |
| MCX commodities — minute | 24 | 2023-05…11 | ~2.7 yr |

Per-symbol from→to detail: **`F:\Trade\coverage_report.csv`** (10,950 symbols). Regenerate anytime: `python F:\Trade\coverage_report.py`.

---

## 6. THE remaining task for Session 6 — broker downloads to reach current day
The store has great historical **breadth**; the gap is **recency** (data ends 2023–2024). Priorities:
1. **NSE Options daily 2023 → 2026** (biggest gap, all underlyings)
2. **NSE Stock Futures minute 2024 → 2026** (646 symbols)
3. **MCX commodities 2023 → 2026** (24 commodities)
4. **NSE Index spot 2022 → 2026** (18 indices; NIFTY current)
5. **Stocks spot + Futures daily** — top-up last ~3 weeks only

**How to build the downloader:** per symbol, read `coverage_report.csv` `end_date`, fetch from `end_date + 1 trading day` to today, write in the existing schema with the broker's `source` tag, route to the matching dest path. The pipeline's `_merge_and_save` dedups safely — re-fetching overlaps is harmless.

---

## 7. Key invariants & quirks (don't get bitten)
- **NFO FUTURES daily is flat** — `SYMBOL.parquet`, no year subdir. Read differently.
- **Options symbol = underlying root** (NIFTY), not full contract; identify via (date, expiry, strike, option_type).
- **`expiry` dtype varies** — always `pd.to_datetime(...).dt.date` before use.
- **`_read_ieod` handles 8-col (2009–2017) AND 9-col w/OI (2018+)** — fixed Session 4.
- **Checkpoint flushes every 100 files**, WORKERS=8 — do not crank back up (OOM/IO death).
- **Always set `PYTHONIOENCODING=utf-8`** before running market_db (cp1252 `→` crash).
- **Year-batch high-volume ingests by MONTH** for 2021+ F&O (weekly options = 13M+ rows/yr → OOM).
- F&O daily currently **ends ~2023-03** (bhavcopy limit), not 2026.

---

## 8. Important file map
| File | Purpose |
|------|---------|
| `F:\Trade\market_db.py` | Master ingest pipeline (30 sources, schemas, readers, dedup) |
| `F:\Trade\watchdog_ingest.py` | Auto-restarts pipeline on crash |
| `F:\Trade\TRADESTORE_DATA_MODEL.md` | Schemas, layout, read-patterns (for app builders) |
| `F:\Trade\TRADESTORE_COVERAGE.md` | Gap analysis + broker-download plan |
| `F:\Trade\TRADESTORE_ARCHITECTURE.md` | Source verification table, known issues |
| `F:\Trade\coverage_report.csv` | Per-symbol from→to + gap-to-today (10,950 rows) |
| `F:\Trade\coverage_report.py` | Regenerates the coverage CSV |
| `F:\Trade\full_audit.py` | Store-wide row/column/schema audit |
| `F:\Trade\add_ingest.py` (in E:\AdditionalHistoricalData) | Ingests the Additional zips |
| `F:\Trade\new_ingest.py` | Ingested E:\NewHistoricalData |
| `F:\Trade\old1min_ingest.py` | Ingested Old\1minute (AngelOne token-keyed) |
| `F:\Trade\bhavcopy_ingest.py` | Ingested NSE F&O + equity bhavcopies (month-batched) |
| `F:\Trade\fix_baddates_all.py`, `fix_rowdates.py`, `fix_quality.py` | Data-quality fixes |

---

## 9. Safe-to-delete source folders (store is the consolidated copy)
Verified ingested → deletable **after backing up `E:\TradeStore` itself**:
- All 30 source dirs (Data\*, FromURL, HistoricalData, E:\python\*)
- E:\NewHistoricalData, E:\NIFTY, F:\ICICI-Minute-EQ, E:\AdditionalHistoricalData
- F:\Trade\Old\1minute (now ingested), Old\500 & Old\Day (empty garbage)
- DailyHistoricalData\Data.zip (duplicate)

**KEEP (not yet fully exploited / rare):** `MCX\TICK`+`NSE\TICK` only live in the store now — back them up. `nse\Derivatives` + `nse\EquityMarketReport` are ingested but are the only raw bhavcopy archives — keep until store is backed up.

⚠️ **Before any deletion: back up `E:\TradeStore` (the store is now the single irreplaceable copy).**

---

## 10. Infra (from project_infra memory)
- PostgreSQL + Redis on Windows (no Docker). All 5 DB migrations applied.
- `F:\TradePlatform` — 37 tests pass; PAUSED pending store completion. Pending: save/load strategies, Category-2 analytics.

---

*Generated end of Session 5 (2026-06-17). Hand this to Session 6 as the single source of truth.*
