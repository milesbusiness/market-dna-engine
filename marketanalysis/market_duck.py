"""
market_duck.py  —  DuckDB SQL layer over the TradeStore parquet files
======================================================================

Query 10 years of data with plain SQL — no loading into pandas first, no
database server. DuckDB reads the parquet files directly and fast.

Python use
----------
    from market_duck import q, bars
    df = bars("NIFTY", "minute")                       # one symbol -> DataFrame
    df = q("SELECT count(*) FROM read_parquet('E:/TradeStore/NSE/EQ/daily/*/*.parquet')")

CLI
---
    python market_duck.py --symbol NIFTY --daily       # quick daily resample + stats
    python market_duck.py --sql "SELECT ..."           # run any SQL
    python market_duck.py --gaps NIFTY                 # gap-fill stats in pure SQL

The parquet layout (see MASTER_DATA_MODEL.md):
    E:/TradeStore/NSE/INDEX/minute/<SYMBOL>/<YEAR>.parquet
    E:/TradeStore/NSE/EQ/daily/<SYMBOL>/<YEAR>.parquet
    E:/TradeStore/NSE/NFO/FUTURES/daily/<SYMBOL>/<YEAR>.parquet
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

STORE = Path(r"E:\TradeStore")
_con = duckdb.connect(database=":memory:")


def q(sql: str):
    """Run any SQL, return a pandas DataFrame."""
    return _con.execute(sql).fetchdf()


def _glob(symbol: str, asset: str, tf: str) -> str:
    sym = symbol.upper()
    if asset.upper() == "INDEX":
        p = STORE / "NSE" / "INDEX" / tf / sym / "*.parquet"
    elif asset.upper() in ("FUT", "FUTURES"):
        p = STORE / "NSE" / "NFO" / "FUTURES" / tf / sym / "*.parquet"
    elif asset.upper() in ("OPT", "OPTIONS"):
        p = STORE / "NSE" / "NFO" / "OPTIONS" / tf / sym / "*.parquet"
    else:
        p = STORE / "NSE" / "EQ" / tf / sym / "*.parquet"
    return str(p).replace("\\", "/")


def bars(symbol: str, tf: str = "minute", asset: str = "INDEX"):
    """Return all bars for a symbol as a DataFrame (via DuckDB read_parquet)."""
    g = _glob(symbol, asset, tf)
    return q(f"SELECT * FROM read_parquet('{g}') ORDER BY date")


def daily_from_minute(symbol: str, asset: str = "INDEX"):
    """Resample minute -> daily OHLCV entirely in SQL."""
    g = _glob(symbol, asset, "minute")
    sql = f"""
        SELECT CAST(date AS DATE) AS day,
               first(open ORDER BY date) AS open,
               max(high)  AS high,
               min(low)   AS low,
               last(close ORDER BY date) AS close,
               sum(volume) AS volume
        FROM read_parquet('{g}')
        GROUP BY 1 ORDER BY 1
    """
    return q(sql)


def gap_fill_sql(symbol: str, asset: str = "INDEX"):
    """Gap-fill probability by gap bucket — computed purely in SQL/DuckDB."""
    g = _glob(symbol, asset, "minute")
    sql = f"""
    WITH daily AS (
        SELECT CAST(date AS DATE) AS day,
               first(open ORDER BY date) AS open,
               max(high) AS high, min(low) AS low,
               last(close ORDER BY date) AS close
        FROM read_parquet('{g}') GROUP BY 1
    ),
    feat AS (
        SELECT day, open, high, low, close,
               lag(close) OVER (ORDER BY day) AS prev_close
        FROM daily
    ),
    tagged AS (
        SELECT *,
            (open/prev_close - 1)*100 AS gap_pct,
            CASE
              WHEN abs(open/prev_close-1)*100 < 0.15 THEN 'FLAT'
              WHEN abs(open/prev_close-1)*100 < 0.5  THEN (CASE WHEN open>prev_close THEN 'SMALL_UP' ELSE 'SMALL_DOWN' END)
              WHEN abs(open/prev_close-1)*100 < 1.0  THEN (CASE WHEN open>prev_close THEN 'MEDIUM_UP' ELSE 'MEDIUM_DOWN' END)
              ELSE (CASE WHEN open>prev_close THEN 'LARGE_UP' ELSE 'LARGE_DOWN' END)
            END AS gap_bucket,
            CASE WHEN open>prev_close THEN (low<=prev_close) ELSE (high>=prev_close) END AS gap_filled
        FROM feat WHERE prev_close IS NOT NULL
    )
    SELECT gap_bucket,
           count(*) AS n,
           round(100.0*avg(CASE WHEN gap_filled THEN 1 ELSE 0 END),1) AS fill_rate_pct
    FROM tagged
    WHERE abs(gap_pct) >= 0.15
    GROUP BY gap_bucket ORDER BY gap_bucket
    """
    return q(sql)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="DuckDB SQL layer over TradeStore parquet")
    ap.add_argument("--symbol")
    ap.add_argument("--asset", default="INDEX")
    ap.add_argument("--daily", action="store_true", help="Show daily resample summary")
    ap.add_argument("--gaps", help="Gap-fill stats (pure SQL) for SYMBOL")
    ap.add_argument("--sql", help="Run arbitrary SQL")
    args = ap.parse_args()

    if args.sql:
        print(q(args.sql).to_string(index=False))
    elif args.gaps:
        print(f"\nGap-fill probability (DuckDB SQL) — {args.gaps.upper()}\n")
        print(gap_fill_sql(args.gaps, args.asset).to_string(index=False))
        print()
    elif args.daily and args.symbol:
        d = daily_from_minute(args.symbol, args.asset)
        print(f"\n{args.symbol.upper()} daily (resampled in SQL): {len(d)} days, "
              f"{d['day'].min()} .. {d['day'].max()}")
        print(d.tail(5).to_string(index=False)); print()
    else:
        ap.print_help()
