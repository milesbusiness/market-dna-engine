# Stock/Index Minute-Options Backfill — Status Snapshot (2026-08-16 ~17:40, refreshed 2026-08-17 ~18:05)

**2026-08-17 refresh** — `run_fyers.py` (PID 4052) is running, currently on a `fetch_historical.py --exchange NFO --segment options --freq daily` stage (PID 7760), not the minute-options stage. Fyers-NFO-Options-Minute is at **3,559/23,485 (15.2%)**, up from 12.1% yesterday, but its last file write was 03:06 today — no new minute-options files in ~15h because the cycle has moved to other stages (checkpoint-safe, will loop back). Not stalled, just mid-cycle. Fyers-BFO-Options-Minute unchanged at 188 files, last write still 2026-08-13 01:29 — genuinely stalled, untouched. ICICI-Option-Minute grew slightly to 10,660 files (+124), with a burst of activity around 00:38 today on `ONGC` before going quiet again — no `icici_historical.py` process currently running, consistent with the one-process-at-a-time rule still in effect.


This documents how far along the three minute-frequency options backfills are, since
none of them are wired into TradeStore yet (daily-frequency options ARE wired and
usable today — see the "Stock options — daily" section at the bottom for that context).

## 1. Fyers-NFO-Options-Minute (NSE stock + index options, live-contract only)

- **Universe**: 23,485 contracts across 208 underlyings (NIFTY/BANKNIFTY + all
  live-eligible NSE stocks), recalculated daily from the current band (`options_band.py`).
- **Progress**: 2,837 files on disk / 2,837 of 23,485 checkpointed done ≈ **12.1%**.
  31 of 208 underlyings touched so far (alphabetical order: A → BHARTIARTL as of this
  snapshot).
- **Status**: ACTIVELY RUNNING (part of today's `run_fyers.py` cycle, started this stage
  at 07:08:27, still progressing as of 17:38 — currently on `BHARTIARTL`).
- **Rate**: ~270 contracts/hour over the last 10.5h → **rough ETA ~76h (~3 days) of
  continuous fetching** if uninterrupted (historically it hasn't run uninterrupted —
  auth hiccups and full-cycle restarts have paused/resumed it before, so treat this as
  optimistic).
- **Architectural limit**: only *live* (currently listed) contracts are reachable via
  Fyers' scripmaster-based lookup — no expired-contract history, same limitation
  documented for futures.
- **Resume behavior**: checkpoint-safe across restarts (per-symbol, not per-cycle) —
  a killed/restarted `run_fyers.py` picks this stage back up from where it left off,
  it does not restart from contract #1.

## 2. Fyers-BFO-Options-Minute (BSE SENSEX/BANKEX + stocks)

- **Progress**: 188 files on disk.
- **Status**: STALLED — most recent file modified 2026-08-13 01:29, i.e. **no new
  files in ~3.5 days** as of this snapshot. Not part of the currently-running cycle's
  active work; unclear whether this stage completed a small early band and the cycle
  hasn't looped back, or it's silently stuck. Worth checking `run_fyers.py`'s stage
  order/logs directly next time this is investigated.

## 3. ICICI-Option-Minute (expired-contract historical backfill, both NFO index + stock)

- **Progress**: 10,536 files on disk, but only **3 underlyings represented**:
  `BANKNIFTY`, `NIFTY`, `OIL`. The 214-underlying stock-level expansion (wired
  2026-08-13) has barely started — only `OIL` so far.
- **Status**: STALLED — most recent file modified 2026-08-13 15:26, i.e. **no new
  files in ~2 days**. Root cause: this is a *separate* process
  (`icici_historical.py --exchange NFO --segment options --freq minute --historical`)
  from the daily-runnable `run_icici.py` (equity+BSE). Per the standing rule set
  2026-08-13 ("only ONE ICICI process at a time" — concurrent-session risk, unproven
  whether ICICI errors cleanly or silently degrades), this historical F&O backfill
  process was deliberately killed that day and has **not been relaunched since** —
  every ICICI session since then has been `run_icici.py` (equity/BSE) only.
- **To resume**: needs `run_icici.py`'s current equity/BSE pass to finish or be
  intentionally paused first, then manually relaunch:
  ```powershell
  cd F:\Trade\BrokerHistoricalData
  python icici/icici_historical.py --exchange NFO --segment options --freq minute --historical --hist-from 2024-01-25 --hist-to <today>
  ```
  (fresh `SESSION_TOKEN` required first, verify via `test_login.py --broker icici`.)

## Bottom line

**None of the three minute-options sources are close to a usable, comprehensive state
for stock-level intraday options backtesting today.** Fyers is the only one actively
progressing (12% done, live contracts only, ~3 days out at current rate if
uninterrupted). ICICI and BFO are both paused pending a deliberate decision to resume
them — ICICI specifically is paused because of the one-process-at-a-time safety rule,
not because it's finished or broken.

**Index-level minute options (NIFTY/BANKNIFTY) already exist in TradeStore right now**
(`E:\TradeStore\NSE\NFO\OPTIONS\minute\{NIFTY,BANKNIFTY,NIFTYWK,BANKNIFTYWK}`, 2 parquet
files each — ingested from an earlier source, not these three). Only *stock-level*
minute options are the gap.

---

## Context: stock options at DAILY frequency (already wired, usable today)

For comparison — this part is done and already in TradeStore:

- 480 stock underlyings have daily options data; **233 go back to 2010-01-04** (the
  original bhavcopy start), the rest start from each stock's actual F&O-eligibility
  date (43 in 2021, 37 in 2024, 29 in 2025, etc. — real eligibility dates, not gaps).
- Continuous coverage through 2026-08-14, ~99.9% from official NSE bhavcopy
  (`source=NSE`), with `FYERS` filling the most recent 1-2 days before the next
  bhavcopy lands.
- Full contract data: `open/high/low/close/volume/oi/oi_change/settle/strike/expiry/
  option_type`. `oi=0` on ~58% of rows is realistic (illiquid strikes), confirmed
  present in the trusted NSE source itself, not a broker artifact.
- **Backtestable today** for daily-frequency stock options strategies (covered calls,
  spreads, OI-based signals, expiry-day analysis). Not backtestable yet at intraday
  granularity — that's exactly the gap this document tracks.
