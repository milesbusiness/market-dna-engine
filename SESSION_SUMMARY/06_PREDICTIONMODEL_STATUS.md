# Topic 6 — PredictionModel

**Status: dormant since 2026-07-28, not touched this session.**

## Origin and continuation
This is a 2-session mini-stream, previously mis-tracked as one orphaned
standalone — corrected 2026-08-17 via `search_session_transcripts`:
```
Market prediction model for NIFTY (06-21)  ->  Trading historical data audit (07-28)
```
The second session directly touched `F:\Trade\PredictionModel\data_loader.py`,
confirming it's a real continuation, not a separate effort.

## What it is
`F:\Trade\PredictionModel\` — bhavcopy feature engineering, call/OI gradient
analysis, options features, regime-filter evaluation, train/eval scripts:
```
bhavcopy_features.py  call_oi_gradient.py  data_loader.py  expectancy_scan.py
features.py  options_features.py  regime_filter_eval.py  train_eval.py  zones.py
```

## Relationship to marketanalysis/ — UNRESOLVED
`F:\Trade\marketanalysis\` (a separate, earlier effort — the 57-signal suite +
market-structure intelligence engine, see Topic 3/4) covers overlapping
conceptual ground (NIFTY prediction/signal work). Whether `PredictionModel` was
meant to supersede, complement, or duplicate `marketanalysis` was never
determined. **Do not assume either is current or superseded without checking
both.**

## If resuming this work
Continue as a further part of the `Market prediction model for NIFTY` /
`Trading historical data audit` chain (i.e. treat it as part 3), not as a new
standalone session — and resolve the `marketanalysis` relationship question
first, since building further on `PredictionModel` without that answer risks
duplicating work.

## Validation status
**Not validated.** Unlike the Hilega Milega strategy (see
`BACKTEST_SESSION_SUMMARY.md`), nothing in `PredictionModel/` has been through
a rigorous backtest/regime-split validation in this project's memory record.
Treat any of its outputs as unproven until tested the same way.
