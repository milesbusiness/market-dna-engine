# Topic 8 — Open Data Gaps (as of 2026-08-17)

Real, known, unresolved gaps. Distinct from Topic 1's broker/fetch mechanics —
this tracks *what data is still missing*, regardless of which broker/script
would fill it.

## Needs your input to resume
- **ICICI stock-level options-minute backfill** — 214 underlyings targeted,
  only 4 done so far (BANKNIFTY, NIFTY, OIL, ONGC). Stopped at the circuit
  breaker (`icici_historical.py`'s session-health check) — needs a fresh
  `SESSION_TOKEN` in `icici/icici_credentials.py` to resume. Checkpoint-safe,
  resumes exactly where it stopped, no re-download of completed work.
  Log: `F:\Trade\BrokerHistoricalData\logs\icici_options_minute_queued.log`

## Real gaps, no fetch code exists yet
- **MIDCPNIFTY futures-minute** — 0 rows in `NSE\NFO\FUTURES\minute\MIDCPNIFTY`.
  No source currently covers it at all (unlike NIFTY/BANKNIFTY/FINNIFTY, which
  got refilled via `ICICI-NFO-Futures-Minute` after the 2026-08-15 ANGELONE-
  corruption purge).
- **Weekly NIFTY options, historical (2023-2026)** — the `options_band.py` code
  fix (2026-08-17) only enumerates weekly contracts *going forward* from the
  live scripmaster. The historical window needs its own targeted backfill
  script, same pattern as `BrokerHistoricalData\fyers\backfill_index_minute_gaps.py`
  — not built yet. (Note: BANKNIFTY currently has NO weekly options on the live
  exchange at all — confirmed via the live scripmaster, not a gap to fill.)
- **CDS options for Fyers** (USDINR/EURINR/GBPINR/JPYINR) — not built at all.
  CDS futures exist; options were explicitly deferred in the 2026-08-13 build.

## Partial / in-progress, unclear current completion
- **Fyers stock-level options-minute** — was ~12% done (2,837/23,485 contracts)
  as of the last check this session; likely progressed further during the
  Fyers cycle relaunched 2026-08-17, but not re-verified after that restart.
- **BSE equity minute** (`Fyers-Minute-EQ-BSE`) — was empty last checked; that
  fetch stage may not have produced data yet.
- **ICICI BSE equity + stock-level F&O** (214 underlyings) — only a small
  fraction fetched as of the last check (~22 files); part of the broader
  ICICI daily job, resumes whenever that job runs with a fresh token.

## Fixed this session (2026-08-15 to 08-17) — for context, don't re-investigate
- `NSE\NFO\FUTURES\minute` ANGELONE corruption (purged) + VEGE mislabeling
  (relabeled) for NIFTY/BANKNIFTY/FINNIFTY.
- Systemic ~50% missing-day bug in 6 NSE indices' minute data (NIFTY,
  BANKNIFTY, FINNIFTY, MIDCPNIFTY, NIFTYNXT50, NIFTYIT) — root cause was an
  old `range_to` chunking bug, fixed in code months prior but never
  retroactively backfilled. All 6 now complete 2015/2017→2026-08-14, verified.
- 10 new sector indices wired and confirmed clean from the start.
