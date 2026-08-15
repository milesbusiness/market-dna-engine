# Topic 3 — Market Analysis Suite (57-signal engine)

All code: `F:\Trade\marketanalysis\`

## What it is
A general technical-analysis toolkit over `E:\TradeStore` Parquet: 57 backtested
signals + a confluence aggregator + an ML layer + a trade simulator + charts.

## Modules
| File | Role |
|---|---|
| `market_analysis.py` | Reader + indicator library (RSI, ATR, ADX, MACD, Bollinger, Stoch, OBV, MFI, CCI, Williams%R, Supertrend, Aroon…) + 57-signal confluence + ML verdict |
| `market_trades.py` | Discrete trade simulator — full trade log (entry/stop/target/exit-reason/PnL/R) for any signal as an entry |
| `market_backtest.py` | Walk-forward exposure backtest + equity metrics |
| `market_viz.py` | Standalone interactive HTML chart (candles + EMA + Bollinger + S/D + signal markers + RSI/MACD) |
| `app.py` + `static/index.html` | Original Flask dashboard (port 8050) — superseded by the intelligence dashboard (topic 4) |

## How to run
```powershell
cd F:\Trade\marketanalysis
python market_analysis.py --symbol RELIANCE          # signals + verdict
python market_trades.py --symbol RELIANCE --entry "rsi oversold"   # trade log
python market_trades.py --list                       # all 57 entry signals
python market_backtest.py --symbol RELIANCE --plot   # walk-forward + equity curve
python market_viz.py --symbol RELIANCE --show        # HTML chart
```

## The 57 signals (7 categories)
Momentum (14), Trend (12), Breakout (4), Volatility (5), Volume (8), Candlestick (10),
Open-Interest (4). Each is auto-backtested for its own forward-return edge; the
confluence engine combines the *active, reliable* ones into a single P(up).

## Honest verdict (important)
- The walk-forward backtest on RELIANCE showed **NO reliable edge**: model strategy
  underperformed buy-and-hold AND random (AUC ≈ 0.48). This is expected — predicting
  next-bar direction from indicators on a single liquid stock is near random.
- **Value of this suite:** the discrete trade simulator (`market_trades.py`) is useful
  for testing specific setups, and some setups (e.g. RSI-oversold mean-reversion) show
  positive expectancy. But this is NOT where the real edge was found.
- The real edge came from the **market-structure intelligence engine** (topic 4).

## Trade simulator output (what a trader can read)
Each trade row: `entry_date, exit_date, dir, signal, entry, stop, target, exit,
exit_reason(TARGET/STOP/TIME), bars, pnl_pct, R, result`. Summary: win-rate,
expectancy, profit factor, edge verdict (POSITIVE/BREAK-EVEN/NEGATIVE).

## Known fix applied
ML models now use `random_state=42` (were non-deterministic, gave different verdicts per run).

## Open items
- [ ] Treat this as a research/inspection tool, not the production strategy
- [ ] If keeping the dashboard, point it at the intelligence API instead (topic 4)
- [ ] Consider a universe scanner: rank symbols by which setups show positive expectancy
