# Data Model — historical store the backtest reads

Historical data is pre-saved as **Parquet** (do not re-download). The backtest loader
reads from `CFG["TRADESTORE_ROOT"]`.

## Folder layout
```
<TRADESTORE_ROOT>/
  NSE/EQ/daily/<SYMBOL>/<YEAR>.parquet
  NSE/EQ/minute/<SYMBOL>/<YEAR>.parquet
  NSE/INDEX/minute/<SYMBOL>/<YEAR>.parquet      # NIFTY, BANKNIFTY, FINNIFTY (2015→)
  NSE/NFO/FUTURES/{daily,minute}/<SYMBOL>/<YEAR>.parquet
  NSE/NFO/OPTIONS/{daily,minute}/<SYMBOL>/<YEAR>.parquet
  MCX/FUTURES/{minute,continuous}/<SYMBOL>/<YEAR>.parquet
```
> Note: there are no separate daily INDEX files — derive daily bars by resampling minute data.

## Column schemas
Column name is **`date`** (not `datetime`). IST, no timezone suffix. Daily bars use `00:00:00`.

| Schema | Columns |
|---|---|
| Equity / Index | `date, open, high, low, close, volume, symbol, exchange, source` |
| Futures | above **+** `oi, expiry, settle, oi_change` |
| Options | futures **+** `strike, option_type` |

- `symbol` — root only: `RELIANCE`, `NIFTY` (no `-EQ`, no `NSE:` prefix).
- `exchange` — `NSE` / `BSE` / `NFO` / `MCX`.
- `option_type` — `CE` / `PE`.
- `expiry` — `YYYY-MM-DD`, blank for continuous.

## Identity / dedup keys
| Schema | Key |
|---|---|
| Equity / Index | `date + symbol` |
| Futures | `date + symbol + expiry` |
| Options | `date + symbol + expiry + strike + option_type` |

## Loader contract
```python
def load_history(symbol, asset, timeframe, start, end) -> pd.DataFrame:
    # glob <ROOT>/.../<SYMBOL>/*.parquet, concat years, sort by date, dedup on key,
    # filter [start,end]. Optionally use DuckDB read_parquet / Polars for speed.
```
`reference/market_intel.py` and `reference/market_analysis.py` already implement this exact loading + resampling — reuse it.
