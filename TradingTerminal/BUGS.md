# Bug tracker — Trading Terminal POC

Running log of real bugs found during development/verification, per session.
Each entry: what broke, why, the fix, and how it was verified. This is the
paper trail referenced from `logging_setup.py` / `lib/logger.ts` — runtime
errors get logged to `backend/logs/backend.log` and `backend/logs/client.log`;
this file is where we record the ones we diagnosed and fixed.

## Fixed

### 1. Toggling an indicator off didn't remove it from the chart
- **Symptom:** clicking EMA to deactivate it sometimes left the line on the chart.
- **Root cause:** `loadData()` is async and re-fires on every indicator
  toggle (it's a dependency of the effect). No request was ever cancelled —
  if an *older* fetch (from before the toggle) resolved *after* a *newer*
  one (after the toggle), the older call's closure still had EMA in its
  `activeIndicators` snapshot and re-added the series right after the newer
  call had removed it. Classic out-of-order async race, not a rendering bug.
- **Fix:** `frontend/components/TradingChart.tsx` — added a monotonic
  `requestGenRef` generation counter. Every `loadData()`/`addOverlay()` call
  captures its generation at start and checks it before every `setData`/
  `setMarkers` call; a superseded call bails out silently instead of
  applying stale results.
- **Verified:** rapid toggling of EMA/VWAP/CPR/Pivot/FVG in the browser, no
  stale series observed; console clean.

### 2. Fyers intraday candles occasionally non-ascending / duplicated
- **Symptom:** `lightweight-charts` threw `Assertion failed: data must be
  asc ordered by time` on longer intraday ranges.
- **Root cause:** Fyers' `history()` response isn't guaranteed strictly
  ascending/unique on longer windows.
- **Fix:** `backend/app/main.py` `history()` — dedupe by timestamp (last
  write wins) and sort ascending server-side before returning.
- **Verified:** direct backend check across 1125-row and 483-row responses,
  zero out-of-order pairs.

### 3. Fyers silently caps intraday history at 100 days
- **Symptom:** `/api/history` returned `{"error": "Invalid input", ...
  "range_to cannot be 100 days greater than range_from"}` for 1H/180-day
  requests.
- **Fix:** clamp `days` to 100 for all non-daily resolutions in both
  `backend/app/main.py` and the frontend's default day-range table
  (`TradingChart.tsx`). Multi-chunk stitching to go beyond 100 days is not
  yet implemented — tracked as an open item, not silently worked around.
- **Verified:** 1H/100-day request returns 200 with data; no error.

## Known limitations (not bugs — see architecture "Known Constraints")
- Footprint is tick-rule-classified (approximated), not true MBO — see
  session discussion / `footprint.py` docstring.
- No candle reconciliation-after-close yet — live candles update from ticks
  only; the broker's REST bar isn't re-confirmed on close (planned).
- No multi-chunk history stitching beyond Fyers' 100-day intraday cap.
- Nothing persisted to Parquet/DuckDB yet — all in-memory/session-only.

## How to add an entry
When you (or I) find and fix a real bug: file, symptom, root cause, fix,
verification — same shape as above. Keep it to what's non-obvious; skip
typo-level fixes.
