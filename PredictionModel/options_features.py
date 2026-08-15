# -*- coding: utf-8 -*-
"""
Daily Put-Call Ratio (PCR) and open-interest features from ICICI's
per-strike options minute files, aggregated across all strikes for the
underlying's near-month contracts.

PCR = total Put OI / total Call OI, computed from the END-OF-DAY (15:29)
snapshot for each strike, summed across all strikes trading that day
(across whichever expiries are live). This is a genuinely different
signal from price action: it reflects where large option writers are
positioned, which is often read as where the market is expected to find
support (heavy put OI) or resistance (heavy call OI).

Feature for day t uses OI as of day t-1's close only (no lookahead —
option writers' overnight positioning going into today's open).
"""
import glob
import re
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(r"F:\Trade\Data\ICICI-Option-Minute")


def _eod_oi_for_file(path: str) -> pd.DataFrame:
    """Read one strike file, return one row per date with EOD (15:29) OI."""
    try:
        df = pd.read_csv(path, usecols=["datetime", "oi", "option_type"])
    except (ValueError, pd.errors.EmptyDataError):
        return pd.DataFrame()
    if df.empty:
        return pd.DataFrame()
    df["datetime"] = pd.to_datetime(df["datetime"])
    df["date"] = df["datetime"].dt.normalize()
    eod = df.sort_values("datetime").groupby("date", as_index=False).last()
    eod["option_type"] = df["option_type"].iloc[0]
    return eod[["date", "oi", "option_type"]]


def build_daily_pcr(symbol: str, cache_path: Path = None) -> pd.DataFrame:
    """Aggregate CE/PE OI across all strike files into daily total PCR."""
    if cache_path and cache_path.exists():
        return pd.read_parquet(cache_path)

    files = glob.glob(str(DATA_DIR / f"{symbol}_*.csv"))
    pieces = []
    for f in files:
        eod = _eod_oi_for_file(f)
        if not eod.empty:
            pieces.append(eod)

    all_eod = pd.concat(pieces, ignore_index=True)
    daily = all_eod.groupby(["date", "option_type"])["oi"].sum().unstack(fill_value=0)
    daily = daily.rename(columns={"CE": "call_oi", "PE": "put_oi"}).reset_index()
    daily["pcr"] = daily["put_oi"] / daily["call_oi"].replace(0, np.nan)
    daily = daily.sort_values("date").reset_index(drop=True)

    daily["pcr_chg_1d"] = daily["pcr"].diff()
    daily["total_oi"] = daily["call_oi"] + daily["put_oi"]
    daily["total_oi_chg_pct"] = daily["total_oi"].pct_change() * 100

    if cache_path:
        daily.to_parquet(cache_path)
    return daily


def build_options_features(symbol: str, signal_dates: pd.Series) -> pd.DataFrame:
    """For each day being predicted, attach YESTERDAY's PCR snapshot (no lookahead)."""
    cache = Path(r"F:\Trade\PredictionModel") / f"_pcr_cache_{symbol}.parquet"
    daily_pcr = build_daily_pcr(symbol, cache_path=cache)
    daily_pcr = daily_pcr.rename(columns={
        "pcr": "pcr_prev", "pcr_chg_1d": "pcr_chg_1d_prev",
        "total_oi_chg_pct": "total_oi_chg_pct_prev",
    })[["date", "pcr_prev", "pcr_chg_1d_prev", "total_oi_chg_pct_prev"]]
    daily_pcr["date"] = daily_pcr["date"] + pd.Timedelta(days=1)  # shift fwd: attach to NEXT trading day

    sig = pd.DataFrame({"date": pd.to_datetime(signal_dates)}).drop_duplicates()
    merged = sig.merge(daily_pcr, on="date", how="left")
    # forward-fill across non-trading days (weekend gap etc.) using merge_asof instead for correctness
    daily_pcr_sorted = daily_pcr.sort_values("date")
    sig_sorted = sig.sort_values("date")
    merged = pd.merge_asof(sig_sorted, daily_pcr_sorted, on="date", direction="backward")
    return merged


if __name__ == "__main__":
    for sym in ["NIFTY", "BANKNIFTY"]:
        d = build_daily_pcr(sym, cache_path=Path(rf"F:\Trade\PredictionModel\_pcr_cache_{sym}.parquet"))
        print(sym, "days with PCR:", len(d), "range:", d["date"].min(), "->", d["date"].max())
        print(d.tail(5))
