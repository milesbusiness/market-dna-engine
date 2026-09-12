# Session Handoff — 2026-08-29

Covers this session's work across three projects. Read this first, then dive into whichever project you're resuming.

## 1. New strategies tested — all REJECTED net of costs

Three new strategies backtested this session, sourced from user-pasted docs / web research. Full numbers in memory `backtest_session_findings.md` and `participant_oi_orb_findings.md`.

| Strategy | Project | Gross | Net (0.10% cost) | Verdict |
|---|---|---|---|---|
| Heikin-Ashi daily-bias + EMA34(H/L) intraday (both continuous & daily-reset EMA variants) | `F:\AlgoTrading\heikin_ema_strategy\` | +731 pts | **-42,028 pts** | REJECTED |
| OOPS gap-reversal (Larry Williams), NIFTY index 2015-2026 | `F:\AlgoTrading\heikin_ema_strategy\oops_backtest.py` | -198.5 to -1,895.7 pts (already negative gross) | not yet costed | REJECTED |
| Participant-OI (FII+Pro) bias + 15-min ORB, NIFTY futures 2012-2026 | `F:\AlgoTrading\participant_oi_orb\` | +2,389.5 pts | **-11,544.5 pts** | REJECTED |

**One thin, unresolved thread**: OOPS SHORT-side-alone is the only positive slice in both variants tested (avg +6.67pts and +2.19pts/trade) — never cost-tested, never tried on individual stocks. Worth one more look if you want to chase it further; everything else in this pattern is closed.

**Session-wide pattern, now confirmed across 30+ ideas total**: daily/intraday signal strategies at moderate-to-high trade frequency essentially never survive a 0.10% round-trip cost, even when gross looks marginally positive. Apply the net-of-cost check EARLY on any new idea, not as an afterthought.

**Still the only validated portfolio**: Hilega Milega + pivot-filtered gap-fade (CAGR +19.94%, Sharpe 1.31, currently in a -29.11% drawdown, not recovered). No changes to this this session.

## 2. Bug fixed — benefits multiple projects

`F:\AlgoTrading\keylevel_alert\backtest.py`'s `load_continuous_front_month()` was silently dropping ALL pre-2021 NIFTY/BANKNIFTY minute futures data (null-expiry rows lost in an inner join). Fixed with a null-expiry fallback merge (same pattern already used in `oi_sequence_scanner/data_loader.py`). Verified: NIFTY minute data now spans 2011-01-03 → 2026-08-14 (3617 trading days, was 1163). Any project importing this function (participant_oi_orb does) now benefits automatically — no separate action needed. Full detail: memory `keylevel_alert_loader_bug_fix.md`.

## 3. keylevel_alert full doc set (separate thread, also touched this session)

Full docs now in `F:\AlgoTrading\keylevel_alert\`: `README.md`, `BACKTEST_RESULTS.md`, `RISK_MANAGEMENT.md`, `TRADINGVIEW.md`, `SESSION_HANDOFF.md`. Read `SESSION_HANDOFF.md` there before continuing that thread.

**Explicitly NOT done yet** (don't claim otherwise):
1. No real capital has traded — everything is backtest-only.
2. TradingView full-range validation against Python numbers started but unfinished.
3. No Task Scheduler automation set up.
4. Options-execution translation gap unaddressed.
5. SENSEX data too thin to trust standalone.
6. Client-facing artifact still reflects the smaller 1.5-year window, not full-history numbers.

## 4. Open items for next session, priority order

1. If continuing strategy research: OOPS SHORT-side-alone (needs cost model + per-stock test) is the only live thread from this session; otherwise fall back to the still-open hero-zero "breakout+OI agree bullish" lead (needs 25-30+ 2024-era expiries, only 7 landed so far — check `minute_options_backfill_status` memory for re-ingestion progress).
2. keylevel_alert: pick any of the 6 items in section 3 above.
3. No TradeStore writes needed for either thread — both participant_oi_orb and oi_sequence_scanner use local caches, TradeStore stays strictly read-only per standing rule.
4. Standing rules still in effect: Fyers+ICICI-only broker jobs (no AngelOne/Shoonya/5Paisa), AngelOne-NFO-StockFutures backfill skipped by decision, TradeStore single-symbol convention (no `-EQ` suffix splits).

## 5. Memory files backing this handoff

- `participant_oi_orb_findings.md`, `keylevel_alert_loader_bug_fix.md` (new this session)
- `backtest_session_findings.md` (updated with this session's 3 new results)
- `keylevel_alert_handoff.md` (unchanged, still current)
- `MEMORY.md` index updated to reflect all of the above
