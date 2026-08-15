"""
market_intel.py  —  Market-structure intelligence engine (India intraday)
==========================================================================

Instead of naive indicators, this engine tags every trading day with
market-STRUCTURE features and turns 10 years of history into CONDITIONAL
PROBABILITIES, then prints a plain-English morning report.

What it computes per day
------------------------
  Regime      : 14-period ADX on daily candles  -> TREND_UP / TREND_DOWN / RANGE
  Volatility  : daily ATR vs its 50-day average  -> HIGH_VOL / LOW_VOL
  Gap         : (open / prev_close - 1)          -> FLAT / SMALL / MEDIUM / LARGE (up/down)
  Pivots      : P, R1, R2, S1, S2 from PREVIOUS day's H/L/C
  PDH / PDL   : previous day's high / low
  Outcomes    : did the gap fill? did price reach R1/R2/S1/S2? was PDH/PDL swept?

What it produces
----------------
  1. Conditional probability tables (e.g. "MEDIUM_UP gap in RANGE filled 61%, n=143")
  2. A morning report for any day: the setup + the matching historical edge,
     in plain words, like:

       Gap up 0.62% at open.  Prev close 23,150 | Pivot 23,200 | R1 23,310 | R2 23,450
       Regime: RANGE (ADX 18).  Volatility: LOW.
       -> Gaps like this filled 61% of the time (143 cases). Avg fill by 11:15.
       -> Edge: ~60% chance price returns to 23,150 today.
          If short: target 23,150, stop above R1 23,310.

Run
---
    python market_intel.py NIFTY
    python market_intel.py BANKNIFTY
    python market_intel.py NIFTY --date 2024-06-03      (report for a specific day)
    python market_intel.py NIFTY --tables               (print the full stat tables)
"""

from __future__ import annotations

import sys
import glob
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from market_analysis import adx, atr, rsi   # reuse verified indicator code

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

STORE = Path(r"E:\TradeStore")
INDEX_ALIASES = {"NIFTY50": "NIFTY", "BANKNIFTY": "BANKNIFTY", "NIFTY": "NIFTY"}


# ─────────────────────────────────────────────────────────────────────────────
# DATA LOADING
# ─────────────────────────────────────────────────────────────────────────────
def load_minute(symbol: str) -> pd.DataFrame:
    sym = INDEX_ALIASES.get(symbol.upper(), symbol.upper())
    folder = STORE / "NSE" / "INDEX" / "minute" / sym
    files = sorted(glob.glob(str(folder / "*.parquet")))
    if not files:
        raise FileNotFoundError(f"No minute data for {sym} at {folder}")
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)
    df["day"] = df["date"].dt.normalize()
    for c in ("open", "high", "low", "close", "volume"):
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    return df


def to_daily(minute: pd.DataFrame) -> pd.DataFrame:
    g = minute.groupby("day")
    daily = pd.DataFrame({
        "open":   g["open"].first(),
        "high":   g["high"].max(),
        "low":    g["low"].min(),
        "close":  g["close"].last(),
        "volume": g["volume"].sum() if "volume" in minute.columns else 0,
    }).reset_index().rename(columns={"day": "date"})
    return daily.sort_values("date").reset_index(drop=True)


# ─────────────────────────────────────────────────────────────────────────────
# DAILY FEATURES
# ─────────────────────────────────────────────────────────────────────────────
def gap_bucket(g: float) -> str:
    ag = abs(g)
    if ag < 0.15:
        return "FLAT"
    d = "UP" if g > 0 else "DOWN"
    if ag < 0.5:
        return f"SMALL_{d}"
    if ag < 1.0:
        return f"MEDIUM_{d}"
    return f"LARGE_{d}"


def add_daily_features(daily: pd.DataFrame) -> pd.DataFrame:
    d = daily.copy()
    d["prev_close"] = d["close"].shift(1)
    d["pdh"] = d["high"].shift(1)          # previous day high
    d["pdl"] = d["low"].shift(1)           # previous day low

    # gap
    d["gap_pct"] = (d["open"] / d["prev_close"] - 1) * 100
    d["gap_bucket"] = d["gap_pct"].apply(lambda g: gap_bucket(g) if pd.notna(g) else "NA")

    # regime via ADX + directional movement
    adx_v, pdi, mdi = adx(d, 14)
    d["adx"] = adx_v
    cond_trend = d["adx"] > 25
    d["regime"] = np.where(
        cond_trend & (pdi > mdi), "TREND_UP",
        np.where(cond_trend & (mdi >= pdi), "TREND_DOWN",
                 np.where(d["adx"] < 20, "RANGE", "TRANSITION")))

    # volatility regime
    d["atr"] = atr(d, 14)
    d["atr_avg50"] = d["atr"].rolling(50, min_periods=10).mean()
    d["vol_regime"] = np.where(d["atr"] > d["atr_avg50"], "HIGH_VOL", "LOW_VOL")

    # volume analysis
    d["rel_volume"] = d["volume"] / d["volume"].rolling(20, min_periods=5).mean()
    d["vol_spike"] = d["rel_volume"] > 2.0

    # daily RSI + simple divergence (price vs momentum over 5 bars)
    d["rsi"] = rsi(d["close"], 14)
    d["bull_div"] = (d["low"] < d["low"].shift(5)) & (d["rsi"] > d["rsi"].shift(5))
    d["bear_div"] = (d["high"] > d["high"].shift(5)) & (d["rsi"] < d["rsi"].shift(5))

    # classic pivots from PREVIOUS day
    pH, pL, pC = d["high"].shift(1), d["low"].shift(1), d["close"].shift(1)
    P = (pH + pL + pC) / 3
    d["pivot"] = P
    d["r1"] = 2 * P - pL
    d["s1"] = 2 * P - pH
    d["r2"] = P + (pH - pL)
    d["s2"] = P - (pH - pL)
    d["weekday"] = d["date"].dt.day_name()
    return d


# ─────────────────────────────────────────────────────────────────────────────
# INTRADAY OUTCOMES  (what actually happened that day)
# ─────────────────────────────────────────────────────────────────────────────
def add_outcomes(daily: pd.DataFrame, minute: pd.DataFrame) -> pd.DataFrame:
    d = daily.copy()
    # gap fill: gap up filled if intraday low <= prev_close; gap down if high >= prev_close
    up = d["gap_pct"] > 0
    d["gap_filled"] = np.where(
        d["gap_pct"].abs() < 0.15, np.nan,
        np.where(up, d["low"] <= d["prev_close"], d["high"] >= d["prev_close"]))

    # pivot reaches (did the day's range touch the level)
    d["reached_r1"] = d["high"] >= d["r1"]
    d["reached_r2"] = d["high"] >= d["r2"]
    d["reached_s1"] = d["low"] <= d["s1"]
    d["reached_s2"] = d["low"] <= d["s2"]

    # PDH/PDL sweep (poked above PDH but closed back below = failed breakout / stop-hunt)
    d["pdh_sweep"] = (d["high"] > d["pdh"]) & (d["close"] < d["pdh"])
    d["pdl_sweep"] = (d["low"] < d["pdl"]) & (d["close"] > d["pdl"])

    d["day_ret_pct"] = (d["close"] / d["open"] - 1) * 100
    return d


# ─────────────────────────────────────────────────────────────────────────────
# CONDITIONAL PROBABILITY TABLES
# ─────────────────────────────────────────────────────────────────────────────
def gap_fill_table(feat: pd.DataFrame) -> pd.DataFrame:
    sub = feat[feat["gap_filled"].notna()].copy()
    sub["gap_filled"] = sub["gap_filled"].astype(bool)
    g = sub.groupby(["gap_bucket", "regime"])
    tbl = g.agg(n=("gap_filled", "size"),
                fill_rate=("gap_filled", "mean"),
                avg_day_ret=("day_ret_pct", "mean")).reset_index()
    tbl["fill_rate"] = (tbl["fill_rate"] * 100).round(1)
    tbl["avg_day_ret"] = tbl["avg_day_ret"].round(2)
    return tbl.sort_values(["gap_bucket", "regime"])


def pivot_table(feat: pd.DataFrame) -> dict:
    above = feat[feat["open"] > feat["pivot"]]
    below = feat[feat["open"] < feat["pivot"]]
    def rate(s):
        return round(float(s.mean()) * 100, 1) if len(s) else None
    return {
        "open_above_pivot": {
            "n": int(len(above)),
            "reach_r1_pct": rate(above["reached_r1"]),
            "reach_r2_pct": rate(above["reached_r2"]),
        },
        "open_below_pivot": {
            "n": int(len(below)),
            "reach_s1_pct": rate(below["reached_s1"]),
            "reach_s2_pct": rate(below["reached_s2"]),
        },
    }


def sweep_stats(feat: pd.DataFrame) -> dict:
    n = len(feat)
    pdh = feat[feat["pdh_sweep"]]
    pdl = feat[feat["pdl_sweep"]]
    return {
        "pdh_sweep_freq_pct": round(len(pdh) / n * 100, 1) if n else 0,
        "pdh_sweep_avg_day_ret": round(float(pdh["day_ret_pct"].mean()), 2) if len(pdh) else None,
        "pdl_sweep_freq_pct": round(len(pdl) / n * 100, 1) if n else 0,
        "pdl_sweep_avg_day_ret": round(float(pdl["day_ret_pct"].mean()), 2) if len(pdl) else None,
    }


# ─────────────────────────────────────────────────────────────────────────────
# MORNING REPORT
# ─────────────────────────────────────────────────────────────────────────────
def build(symbol: str):
    minute = load_minute(symbol)
    daily = add_daily_features(to_daily(minute))
    feat = add_outcomes(daily, minute)
    return feat


def morning_report(symbol: str, date: str | None = None) -> dict:
    feat = build(symbol)
    feat = feat.dropna(subset=["prev_close", "pivot"]).reset_index(drop=True)

    if date:
        target = pd.to_datetime(date).normalize()
        rows = feat[feat["date"] == target]
        if rows.empty:
            raise ValueError(f"No trading day {date} for {symbol}")
        row = rows.iloc[0]
        hist = feat[feat["date"] < target]
    else:
        row = feat.iloc[-1]
        hist = feat.iloc[:-1]

    gb, regime = row["gap_bucket"], row["regime"]

    # matching historical gap-fill probability
    match = hist[(hist["gap_bucket"] == gb) & (hist["regime"] == regime)]
    match = match[match["gap_filled"].notna()]
    if len(match) >= 10:
        fill_rate = round(float(match["gap_filled"].astype(bool).mean()) * 100, 1)
        n_match = len(match)
        cond = f"{gb} gap in {regime}"
    else:
        # fall back to gap bucket alone
        match = hist[(hist["gap_bucket"] == gb) & hist["gap_filled"].notna()]
        fill_rate = round(float(match["gap_filled"].astype(bool).mean()) * 100, 1) if len(match) else None
        n_match = len(match)
        cond = f"{gb} gap (any regime)"

    piv = pivot_table(hist)
    swp = sweep_stats(hist)

    return {
        "symbol": symbol.upper(),
        "date": str(row["date"])[:10],
        "open": round(float(row["open"]), 2),
        "prev_close": round(float(row["prev_close"]), 2),
        "gap_pct": round(float(row["gap_pct"]), 2),
        "gap_bucket": gb,
        "regime": regime,
        "adx": round(float(row["adx"]), 1) if pd.notna(row["adx"]) else None,
        "vol_regime": row["vol_regime"],
        "rel_volume": round(float(row["rel_volume"]), 2) if pd.notna(row.get("rel_volume")) else None,
        "rsi": round(float(row["rsi"]), 1) if pd.notna(row.get("rsi")) else None,
        "divergence": ("bearish" if bool(row.get("bear_div")) else
                       "bullish" if bool(row.get("bull_div")) else "none"),
        "pivot": round(float(row["pivot"]), 2),
        "r1": round(float(row["r1"]), 2), "r2": round(float(row["r2"]), 2),
        "s1": round(float(row["s1"]), 2), "s2": round(float(row["s2"]), 2),
        "pdh": round(float(row["pdh"]), 2), "pdl": round(float(row["pdl"]), 2),
        "gap_fill_prob": fill_rate, "gap_fill_n": n_match, "gap_cond": cond,
        "pivot_stats": piv, "sweep_stats": swp,
        "actual_outcome": (None if pd.isna(row["gap_filled"])
                           else ("FILLED" if bool(row["gap_filled"]) else "NOT FILLED")),
        "history_days": len(hist),
    }


def print_report(r: dict):
    direction = "up" if r["gap_pct"] > 0 else "down" if r["gap_pct"] < 0 else "flat"
    W = 66
    print("\n" + "=" * W)
    print(f"  MORNING INTELLIGENCE  —  {r['symbol']}   ({r['date']})")
    print(f"  based on {r['history_days']:,} days of history")
    print("=" * W)
    print(f"\n  THE SETUP")
    print(f"   - Gap {direction} {abs(r['gap_pct'])}%   (open {r['open']:,} vs prev close {r['prev_close']:,})")
    print(f"   - Regime : {r['regime']}  (ADX {r['adx']})   Volatility: {r['vol_regime']}")
    rv = r.get("rel_volume")
    print(f"   - Volume : {rv}x the 20-day average"
          + (f"   |  RSI {r['rsi']}  |  divergence: {r['divergence']}" if r.get("rsi") else ""))
    print(f"   - Pivot levels (from yesterday):")
    print(f"        R2 {r['r2']:,}   R1 {r['r1']:,}   P {r['pivot']:,}   S1 {r['s1']:,}   S2 {r['s2']:,}")
    print(f"   - Yesterday high {r['pdh']:,}   low {r['pdl']:,}")

    print(f"\n  THE EDGE (what history says)")
    if r["gap_fill_prob"] is not None:
        print(f"   - {r['gap_cond']}: filled {r['gap_fill_prob']}% of the time "
              f"({r['gap_fill_n']} similar days)")
        if r["gap_pct"] > 0:
            print(f"     -> ~{r['gap_fill_prob']:.0f}% chance price returns down to {r['prev_close']:,}")
            print(f"        If short on a fade: target {r['prev_close']:,}, stop above R1 {r['r1']:,}")
        elif r["gap_pct"] < 0:
            print(f"     -> ~{r['gap_fill_prob']:.0f}% chance price returns up to {r['prev_close']:,}")
            print(f"        If long on a fill: target {r['prev_close']:,}, stop below S1 {r['s1']:,}")
    else:
        print("   - Not a significant gap today — no gap-fill edge.")

    ps = r["pivot_stats"]
    if r["open"] > r["pivot"]:
        a = ps["open_above_pivot"]
        print(f"   - Opened above pivot: historically reached R1 {a['reach_r1_pct']}% / "
              f"R2 {a['reach_r2_pct']}% of such days (n={a['n']})")
    else:
        b = ps["open_below_pivot"]
        print(f"   - Opened below pivot: historically reached S1 {b['reach_s1_pct']}% / "
              f"S2 {b['reach_s2_pct']}% of such days (n={b['n']})")

    sw = r["sweep_stats"]
    print(f"   - Stop-hunt context: yesterday-high swept {sw['pdh_sweep_freq_pct']}% of days "
          f"(avg day {sw['pdh_sweep_avg_day_ret']}%), "
          f"yesterday-low swept {sw['pdl_sweep_freq_pct']}%")

    if r["actual_outcome"]:
        print(f"\n  (For reference — what actually happened that day: gap {r['actual_outcome']})")
    print("=" * W + "\n")


def print_tables(symbol: str):
    feat = build(symbol).dropna(subset=["prev_close", "pivot"])
    print(f"\n=== GAP-FILL PROBABILITY by gap type x regime — {symbol.upper()} ===\n")
    tbl = gap_fill_table(feat)
    print(tbl.to_string(index=False))
    print(f"\n=== PIVOT REACH PROBABILITY ===")
    import json
    print(json.dumps(pivot_table(feat), indent=2))
    print(f"\n=== STOP-HUNT / SWEEP STATS ===")
    print(json.dumps(sweep_stats(feat), indent=2))
    print()


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Market-structure intelligence report")
    ap.add_argument("symbol", help="NIFTY / BANKNIFTY / FINNIFTY")
    ap.add_argument("--date", help="Report for a specific day YYYY-MM-DD (default: latest)")
    ap.add_argument("--tables", action="store_true", help="Print full probability tables")
    args = ap.parse_args()

    if args.tables:
        print_tables(args.symbol)
    else:
        print_report(morning_report(args.symbol, args.date))
