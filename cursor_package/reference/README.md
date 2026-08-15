# reference/ — working code to PORT into trading_app.py

These are tested, working modules from the research project. They implement the
proven logic. **Reuse this code** when building `trading_app.py` — don't reinvent it.
(They import each other and use absolute paths; in the final single file, inline the
parts you need.)

| File | What to take from it |
|---|---|
| `market_intel.py` | The feature engine: load Parquet, resample minute→daily, ADX regime, ATR vol regime, gap %/buckets, pivots (P/R1/R2/S1/S2), PDH/PDL liquidity sweeps, relative volume, RSI, divergence. Also the conditional gap-fill probability tables and the plain morning report. **This is the heart of the strategy layer.** |
| `market_validate.py` | Walk-forward validation: train/test split of the probability tables + year-by-year consistency + STABLE/DRIFTING/UNSTABLE verdicts. Port into the backtest's validation step. |
| `market_ml.py` | XGBoost gap-fill predictor: feature matrix build, time-series split, `predict_proba`, calibration check, feature importance. Port as the ML probability gate. |
| `market_backtest.py` | Walk-forward backtest loop + metrics (return, Sharpe, max DD, win rate, profit factor) + equity curve. Port into the backtest engine. |
| `market_trades.py` | Discrete trade simulator: entry/stop/target/exit-reason/PnL/R trade log. Port into both backtest and paper-fill simulation. |
| `market_analysis.py` | Indicator library (RSI, ATR, ADX, etc.) the others import. Take the indicator functions. |

## Mapping to the spec sections
- Spec §3 (data layer)      ← `market_intel.load_minute / to_daily`, `market_analysis` loader
- Spec §4 (strategy)        ← `market_intel` features + probability tables + `market_ml`
- Spec §5 (backtest engine) ← `market_backtest` + `market_trades` + `market_validate`
- Spec §6–7 (live + brokers)← NEW code (not in reference) — build per spec
- Spec §9 (dashboard/API)   ← pattern from the project's FastAPI (`/predict` shape)

## Important
The reference covers research/backtest well. The **live WebSocket + broker order
routing (Fyers, Dhan)** is new — build it from spec §6 and §7, verifying broker SDK
details against current Fyers v3 and DhanHQ docs.
