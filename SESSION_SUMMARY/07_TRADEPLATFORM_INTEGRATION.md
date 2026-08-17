# Topic 7 — TradePlatform Integration (2026-08-17)

**TradePlatform (`F:\TradePlatform`) is the current, live app** — confirmed by
the user 2026-08-17, correcting an earlier wrong assumption in this project's
context that `TradingTerminal` was current. See `F:\TradePlatform\TRADEPLATFORM.md`
for its own "START HERE" instructions (Postgres/Redis setup, run commands).

## Real bugs found and fixed in TradePlatform's existing code
None of this was introduced today — all pre-existing, silently broken:

1. **`get_db` import bug** — `app.tasks.scanner_tasks` and
   `app.api.v1.endpoints.scanner` imported `get_db` from `app.db.postgres`,
   which doesn't exist (the real function is `get_db_session`). Would have
   crashed every scheduled scanner run. Fixed.
2. **Wrong async pattern** — `async for db in get_db_session():` doesn't work
   on an `@asynccontextmanager`; needed `async with get_db_session() as db:`.
   Fixed in both files above.
3. **Major: the entire data-access layer pointed at a TradeStore layout that
   doesn't exist.** `app/db/duckdb.py` assumed `equities/daily/{SYM}.parquet`
   (lowercase, no exchange prefix, flat file); the real layout (from
   `market_db.py`) is `NSE/EQ/daily/{SYM}/*.parquet` (uppercase, exchange-
   prefixed, year-partitioned per symbol folder — except NFO futures-daily,
   which is a flat file). Every query was silently returning empty. Rewrote
   all path logic in `equity_daily/minute`, `index_daily/minute`,
   `futures_daily/minute`, `options_daily`, `available_symbols`, `coverage`.
   This fix benefits both the scanner AND the backtest engine (they share the
   same `TradeStoreReader` singleton) — verified both working end-to-end
   against real data afterward, not just code-reviewed.

## New capability added
`PRIOR_HIGH_N` / `PRIOR_LOW_N` indicators in
`app/engines/backtest/indicators.py` — trailing N bars EXCLUDING the current
bar. The existing `HIGH_N`/`DONCHIAN_HIGH` include today's own bar, which
can't express a breakout condition ("close > prior N-day high") correctly.

## Hilega Milega — now live in TradePlatform, not a standalone script
- Registered as a `ScanRule` DB row (`seed_hilega_milega_scanrule.py`) — 11
  validated indices, `close > PRIOR_HIGH_N_21`, no volume filter.
- Runs via TradePlatform's existing Celery beat schedule (09:20 IST pre-market
  + 15:35 IST post-close) — no new scheduling infrastructure was needed.
- Gets Telegram alerts for free (already built into the scanner framework).
- **Known gap**: only fires the entry alert. The strategy's 20-trading-day
  hold/exit isn't automated — would need a position-tracking addition to
  `app/engines/backtest/` or a new lightweight tracker. Not built yet.

## Metrics sanity-checked, not buggy
An early verification run showed `sharpe_ratio=-39.40` (nonsensical). Traced
to the test's own `position_sizing` defaulting to `fixed_qty=1` (one unit of
NIFTY against ₹1M capital — near-zero portfolio variance, risk-free drag
dominates). Re-run with `pct_capital=20%` gave a sane `-1.08`. **The
`metrics.py` Sharpe/Sortino formulas themselves are correct** — this was a
test-input artifact, not a code bug. Worth a UX improvement later: warn/reject
when position sizing would leave capital this idle.

## Verification method (for future sessions touching this code)
Every fix above was proven with a real run (`ScannerEngine(...).run()`,
`BacktestEngine(request).run()` returning `BacktestStatus.COMPLETED` with real
metrics), not just code review. Continue that discipline — this codebase had
multiple silent failures that a code read alone would not have caught.
