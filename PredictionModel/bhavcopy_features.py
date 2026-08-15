# -*- coding: utf-8 -*-
"""
Positioning features from the NSE F&O bhavcopy (authoritative EOD, free, no login).

Why this source: it carries real `oi` and `oi_change` for every futures contract
and every option strike -- the columns the TradeStore minute parquet is missing
(OI is zero there) and that the broker minute files only cover patchily.

This is the "who is buying / who is selling" question answered with actual
option-writer positioning rather than price swings:

  - CALL WALL  = strike with the largest call OI. Call writers defend it, so it
                 acts as resistance -> the SELLER zone.
  - PUT WALL   = strike with the largest put OI -> the BUYER zone (support).
  - MAX PAIN   = strike where option writers lose least if expiry happened now;
                 price is often drawn toward it into expiry.
  - PCR (OI)   = total put OI / total call OI. High = puts heavily written
                 (writers expect support to hold) = bullish positioning tilt.
  - BUILDUP    = the classic 4-quadrant read on front-month futures, combining
                 the day's price change with the day's OI change:
                     price up   + OI up   = long buildup      (+2)
                     price up   + OI down = short covering    (+1)
                     price down + OI down = long unwinding    (-1)
                     price down + OI up   = short buildup     (-2)

NO LOOKAHEAD: every feature for day t is computed from day t-1's bhavcopy,
i.e. positioning known overnight, before today's open. The caller shifts.
"""
import glob
from pathlib import Path

import numpy as np
import pandas as pd

BHAV_DIR = Path(r"F:\Trade\Data\NSE-Bhavcopy-FO-CSV")
CACHE_DIR = Path(r"F:\Trade\PredictionModel")
USECOLS = ["datetime", "close", "volume", "oi", "oi_change",
           "symbol", "expiry", "strike", "option_type"]


def _max_pain(calls: pd.DataFrame, puts: pd.DataFrame) -> float:
    """Strike at which total option-writer payout is minimised."""
    strikes = np.union1d(calls["strike"].values, puts["strike"].values)
    if strikes.size == 0:
        return np.nan
    c_k, c_oi = calls["strike"].values, calls["oi"].values
    p_k, p_oi = puts["strike"].values, puts["oi"].values
    pain = []
    for k in strikes:
        # calls ITM below k pay out (k - strike); puts ITM above k pay out (strike - k)
        pain.append((np.clip(k - c_k, 0, None) * c_oi).sum()
                    + (np.clip(p_k - k, 0, None) * p_oi).sum())
    return float(strikes[int(np.argmin(pain))])


def _one_day(df: pd.DataFrame, symbol: str) -> dict | None:
    d = df[df["symbol"] == symbol]
    if d.empty:
        return None

    fut = d[d["option_type"] == "FUT"]
    opt = d[d["option_type"].isin(["CE", "PE"])]
    if fut.empty or opt.empty:
        return None

    # front month = the contract actually being traded (highest volume)
    front = fut.loc[fut["volume"].idxmax()]
    ref_price = float(front["close"])

    # nearest live expiry for options
    exp = pd.to_datetime(opt["expiry"])
    day = pd.to_datetime(d["datetime"].iloc[0])
    live = exp[exp >= day]
    if live.empty:
        return None
    near_exp = live.min()
    near = opt[exp.values == near_exp]

    calls = near[near["option_type"] == "CE"]
    puts = near[near["option_type"] == "PE"]
    if calls.empty or puts.empty:
        return None

    call_oi, put_oi = calls["oi"].sum(), puts["oi"].sum()
    call_wall = calls.loc[calls["oi"].idxmax(), "strike"]
    put_wall = puts.loc[puts["oi"].idxmax(), "strike"]
    mp = _max_pain(calls, puts)

    return {
        "date": day.normalize(),
        "ref_close": ref_price,
        "fut_oi": float(front["oi"]),
        "fut_oi_change": float(front["oi_change"]),
        "pcr_oi": put_oi / call_oi if call_oi else np.nan,
        "call_oi": float(call_oi),
        "put_oi": float(put_oi),
        "call_oi_chg": float(calls["oi_change"].sum()),
        "put_oi_chg": float(puts["oi_change"].sum()),
        # seller zone (call wall) sits above price; buyer zone (put wall) below
        "dist_to_call_wall_pct": (call_wall - ref_price) / ref_price * 100,
        "dist_to_put_wall_pct": (ref_price - put_wall) / ref_price * 100,
        "dist_to_max_pain_pct": (mp - ref_price) / ref_price * 100 if mp == mp else np.nan,
    }


def build_bhavcopy_daily(symbol: str, use_cache: bool = True) -> pd.DataFrame:
    cache = CACHE_DIR / f"_bhav_cache_{symbol}.parquet"
    if use_cache and cache.exists():
        return pd.read_parquet(cache)

    rows = []
    for f in sorted(glob.glob(str(BHAV_DIR / "*.csv"))):
        try:
            df = pd.read_csv(f, usecols=USECOLS)
        except (ValueError, pd.errors.EmptyDataError):
            continue
        r = _one_day(df, symbol)
        if r:
            rows.append(r)

    out = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)

    # derived: day-over-day changes and the buildup quadrant
    out["fut_oi_chg_pct"] = out["fut_oi_change"] / (out["fut_oi"] - out["fut_oi_change"]).replace(0, np.nan) * 100

    # Normalise option OI changes by the prior OI level. Raw contract counts are
    # NON-STATIONARY -- total market OI grows over the years, so a raw change of
    # +30M means something completely different in 2023 vs 2026, and quantile
    # bins fitted on early data do not span later data at all.
    out["call_oi_chg_pct"] = out["call_oi_chg"] / (out["call_oi"] - out["call_oi_chg"]).replace(0, np.nan) * 100
    out["put_oi_chg_pct"] = out["put_oi_chg"] / (out["put_oi"] - out["put_oi_chg"]).replace(0, np.nan) * 100
    out["ref_chg_pct"] = out["ref_close"].pct_change() * 100
    out["pcr_oi_chg"] = out["pcr_oi"].diff()

    price_up = out["ref_chg_pct"] > 0
    oi_up = out["fut_oi_change"] > 0
    out["buildup"] = np.select(
        [price_up & oi_up, price_up & ~oi_up, ~price_up & ~oi_up, ~price_up & oi_up],
        [2, 1, -1, -2], default=0,
    )

    out.to_parquet(cache)
    return out


BHAV_FEATURES = [
    "pcr_oi", "pcr_oi_chg", "fut_oi_chg_pct", "buildup",
    # normalised, not the raw counts -- see the non-stationarity note above
    "call_oi_chg_pct", "put_oi_chg_pct",
    "dist_to_call_wall_pct", "dist_to_put_wall_pct", "dist_to_max_pain_pct",
]


def build_bhav_features(symbol: str, signal_dates: pd.Series) -> pd.DataFrame:
    """Attach the PREVIOUS session's bhavcopy positioning to each signal date."""
    daily = build_bhavcopy_daily(symbol)[["date"] + BHAV_FEATURES].copy()
    daily = daily.rename(columns={c: f"bh_{c}" for c in BHAV_FEATURES})

    sig = pd.DataFrame({"date": pd.to_datetime(pd.Series(signal_dates).unique())}).sort_values("date")
    # merge_asof with allow_exact_matches=False -> strictly the last session BEFORE today
    return pd.merge_asof(sig, daily.sort_values("date"), on="date",
                         direction="backward", allow_exact_matches=False)


if __name__ == "__main__":
    for sym in ["NIFTY", "BANKNIFTY"]:
        d = build_bhavcopy_daily(sym, use_cache=False)
        print(f"\n{sym}: {len(d)} days  {d['date'].min().date()} -> {d['date'].max().date()}")
        print(d[["date", "ref_close", "pcr_oi", "buildup", "fut_oi_chg_pct",
                 "dist_to_call_wall_pct", "dist_to_put_wall_pct", "dist_to_max_pain_pct"]].tail(5).to_string(index=False))
