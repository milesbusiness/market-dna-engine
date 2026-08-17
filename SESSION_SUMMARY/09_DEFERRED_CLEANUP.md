# Topic 9 — Deferred TradeStore Cleanup

Both items below were explicitly deferred on 2026-07-14 ("first fix ICICI then
we will think about tradestore") and have **not been touched since** — carried
forward through every session since, still open.

## 1. TradeStore wrong-symbol-folders
2,101 daily + 2,117 minute symbol folders are keyed under **ICICI isec codes**
(e.g. `EVEKAN`) instead of real NSE symbols (e.g. `EKC`). Discovered while
tracing the equity-CSV contamination fix on 2026-07-14.

**Fix needed**: an isec-code → NSE-symbol mapping (the Security Master,
`NSEScripMaster.txt`, is the same source already used for `stock_code`
normalization elsewhere) + a folder rename/merge pass. Apply the same
independent-verification discipline used for the 2026-07-14 equity-CSV fix
(re-read every written file, check row counts, zero NaN symbols, zero
duplicate datetimes) rather than trusting the rename operation blindly.

## 2. `E:\HistoricalData` audit/merge
38.45GB of zip archives + `*_ingest.py` scripts in the repo root
(`angelone_indices_ingest.py`, `bhavcopy_ingest.py`, `fivepaisa_ingest.py`,
`hist_options_ingest.py`, etc.) — a possible older/additional data source.
**No overlap/dedup analysis has been done at all.** Could be redundant with
data already in TradeStore, or could contain real additional coverage.

**Fix needed**: first characterize what's actually in there (date ranges,
symbols, sources) before deciding whether to merge, archive, or discard.

## Why these keep getting deferred
Every session since 2026-07-14 has had higher-priority live-fetch/backfill
work in front of these two. If a session has genuine slack time and no active
backfill blocking on external input (like an ICICI token), these are the
next-best use of that time — they've been sitting untouched for over a month.
