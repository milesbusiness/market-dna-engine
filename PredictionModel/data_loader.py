# -*- coding: utf-8 -*-
"""
Stitches ICICI-NFO-Futures-Minute per-contract CSVs into a continuous
front-month 1-min series for NIFTY / BANKNIFTY.

Each file (e.g. NIFTY_2024-01-25_FUT.csv) contains 1-min OHLCV for that
single expiry contract, from ~3 months before expiry to the expiry date.
We roll to the next contract ROLLOVER_DAYS before expiry to avoid the
low-liquidity / settlement-noise tail.
"""
import glob
import re
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(r"F:\Trade\Data\ICICI-NFO-Futures-Minute")
ROLLOVER_DAYS = 3  # roll to next contract this many calendar days before expiry


def _contract_files(symbol: str) -> pd.DataFrame:
    pattern = str(DATA_DIR / f"{symbol}_*_FUT.csv")
    rows = []
    for f in glob.glob(pattern):
        m = re.search(r"_(\d{4}-\d{2}-\d{2})_FUT\.csv$", f)
        if not m:
            continue
        expiry = pd.Timestamp(m.group(1))
        rows.append({"file": f, "expiry": expiry})
    df = pd.DataFrame(rows).sort_values("expiry").reset_index(drop=True)
    if df.empty:
        raise FileNotFoundError(f"No contract files found for {symbol} in {DATA_DIR}")
    return df


def load_continuous_minute(symbol: str) -> pd.DataFrame:
    """Returns a continuous 1-min OHLCV front-month series for `symbol`."""
    contracts = _contract_files(symbol)
    pieces = []
    for i, row in contracts.iterrows():
        expiry = row["expiry"]
        roll_date = expiry - pd.Timedelta(days=ROLLOVER_DAYS)
        # window this contract is "front month": from the day after the
        # previous contract's roll_date, up to this contract's own roll_date
        if i == 0:
            window_start = pd.Timestamp.min
        else:
            prev_expiry = contracts.loc[i - 1, "expiry"]
            window_start = prev_expiry - pd.Timedelta(days=ROLLOVER_DAYS) + pd.Timedelta(days=1)
        window_end = roll_date

        df = pd.read_csv(row["file"], usecols=["datetime", "open", "high", "low", "close", "volume"])
        df["datetime"] = pd.to_datetime(df["datetime"])
        df = df[(df["datetime"] >= window_start) & (df["datetime"] <= window_end)]
        if df.empty:
            continue
        df["expiry"] = expiry
        pieces.append(df)

    full = pd.concat(pieces, ignore_index=True)
    full = full.drop_duplicates(subset="datetime").sort_values("datetime").reset_index(drop=True)
    full["symbol"] = symbol
    return full


def load_daily_from_minute(minute_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate minute bars into daily OHLCV (session close = 15:29)."""
    d = minute_df.copy()
    d["date"] = d["datetime"].dt.normalize()
    agg = d.groupby("date").agg(
        open=("open", "first"),
        high=("high", "max"),
        low=("low", "min"),
        close=("close", "last"),
        volume=("volume", "sum"),
    ).reset_index()
    return agg


if __name__ == "__main__":
    for sym in ["NIFTY", "BANKNIFTY"]:
        m = load_continuous_minute(sym)
        d = load_daily_from_minute(m)
        print(sym, "minute rows:", len(m), "date range:", m["datetime"].min(), "->", m["datetime"].max())
        print(sym, "trading days:", len(d))
