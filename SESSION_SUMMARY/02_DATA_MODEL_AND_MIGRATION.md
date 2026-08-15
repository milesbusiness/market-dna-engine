# Topic 2 — Master Data Model & Migration

Schema reference: `F:\Trade\BrokerHistoricalData\MASTER_DATA_MODEL.md`
Migration scripts: `F:\Trade\BrokerHistoricalData\`

## The master model (three schemas)
One canonical column set per instrument type so any broker's data merges cleanly.

| Schema | Columns |
|---|---|
| `MASTER_EQUITY` | `date, open, high, low, close, volume, symbol, exchange, source` (+ `intvwap, ssboe` extras) |
| `MASTER_FUTURES` | equity + `oi, expiry, settle, oi_change` |
| `MASTER_OPTIONS` | futures + `strike, option_type` |

Rules: column is `date` (not `datetime`); `symbol` is root only (`RELIANCE`, `NIFTY`);
`option_type` ∈ {CE, PE}; daily bars at `00:00:00` IST. Defined in `broker_base.py`.

Dedup keys: equity `date+symbol`; futures `+expiry`; options `+strike+option_type`.

## What was migrated this session
### Shoonya — DONE ✅
- `shoonya_migrate.py` — read each symbol's raw `.csv` (cols `time/into/inth/...`) **and** the `.txt` files (newline-delimited JSON), normalised both to `MASTER_EQUITY`, merged, sorted ascending, de-duplicated, saved, then **deleted the `.txt`**.
- Result: `Shoonya-Daily-EQ` 1,244 files ✅, `Shoonya-Minute-EQ` 1,922 files ✅, 0 `.txt` remaining, 0 raw-column files remaining. Symbol values cleaned (`AARON`, not `AARON-EQ`).

### Other brokers — SCRIPT READY, NOT YET RUN ⏳
- `migrate_existing.py` — normalises existing Fyers / AngelOne / ICICI / 5Paisa files to the master schema. Handles:
  - Fyers/AngelOne `timestamp`→`date`, missing symbol/source, `-EQ` filename convention.
  - ICICI `Unnamed: 0`, `stock_code`/`exchange_code` renames, **nested** option/futures folders flattened (`ICICI-Option-NIFTY/{EXPIRY}/...`, `ICICI/{SYMBOL}/...`).
  - 5Paisa nested date dirs (`5PaisaMCX/{DD.MM.YYYY}/...`) → flat per-symbol.
- Run it: `python migrate_existing.py` (supports `--broker` and `--dry-run`).

## Bugs fixed in the broker scripts (so new fetches are clean)
- Shoonya `get_symbols()` now strips `-EQ` and the API gets the correct symbol.
- Fyers/AngelOne equity write to `SYMBOL-EQ.csv` (merges with existing, no orphans).
- 5Paisa legacy gap-detection uses `rglob` (finds files in date subdirs).
- All `normalize()` functions output the full master schema.

## Two stores — don't confuse them
- `F:\Trade\Data\` — per-broker CSV output from the fetchers (raw-ish, being normalised).
- `E:\TradeStore\` — the consolidated, clean **Parquet** store (125k+ files) that the
  analysis/intelligence engine reads. Exchange-first layout (`NSE/EQ/daily/SYMBOL/YEAR.parquet`).

## Open items
- [ ] Run `migrate_existing.py` (dry-run first, then real) for Fyers/AngelOne/ICICI/5Paisa
- [ ] Confirm nothing has orphaned old-format files after migration
- [ ] Keep `E:\TradeStore\` as the single source for analysis; ensure new fetches flow into it
