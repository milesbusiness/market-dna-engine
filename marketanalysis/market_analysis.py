"""
market_analysis.py  —  Historical analysis & predictive engine over TradeStore
================================================================================

A single importable module that reads OHLC (+volume, +OI where available) from
the consolidated parquet store at E:\\TradeStore and produces:

  1. RSI DIVERGENCE          — price makes a lower low while RSI makes a higher
                               low (bullish), or mirror (bearish). Backtested
                               forward-return statistics + latest live signal.
  2. VOLUME-SPIKE INDECISION — indecisive (small-body) candle with volume above
                               the last-20-bar average. Measures how often a
                               reversal followed, with average follow-through.
  3. GAP ANALYSIS            — gap-up / gap-down at the open; conditional
                               probability of gap-fill vs continuation, split by
                               the first candle's behaviour.
  4. DEMAND / SUPPLY ZONES   — swing-pivot + volume clustered support/resistance
                               levels, ranked by strength, projected forward.

On top of the empirical layer it trains an ML model (gradient boosting) that
consumes the same features + pattern flags to predict next-N-bar direction and
expected move.

Quick use (from another file)
-----------------------------
    from market_analysis import MarketAnalyzer, analyze

    # one-shot convenience
    report = analyze("RELIANCE")                 # NSE equity, daily
    report = analyze("NIFTY", asset="INDEX", timeframe="minute")
    report = analyze("GOLD",  exchange="MCX", asset="FUTURES")

    # or hold the analyzer and call pieces
    ma  = MarketAnalyzer()
    df  = ma.load("BANKNIFTY", asset="INDEX")
    div = ma.rsi_divergence(df)
    lv  = ma.predict_levels(df)

CLI
---
    python market_analysis.py --symbol RELIANCE
    python market_analysis.py --symbol NIFTY --asset INDEX --timeframe daily --ml
    python market_analysis.py --symbol GOLD --exchange MCX --asset FUTURES
"""

from __future__ import annotations

import glob
import os
import sys
import warnings
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────────────────────
TRADESTORE_ROOT = Path(r"E:\TradeStore")

# Forward-return horizons (in bars) used by every backtest
DEFAULT_HORIZONS = (1, 3, 5, 10, 20)

# Index name normalisation (long names → canonical)
INDEX_ALIASES = {
    "NIFTY 50": "NIFTY", "NIFTY50": "NIFTY",
    "NIFTY BANK": "BANKNIFTY", "BANK NIFTY": "BANKNIFTY",
    "NIFTY FIN SERVICE": "FINNIFTY", "NIFTYFINSERVICE": "FINNIFTY",
    "NIFTY MIDCAP SELECT": "MIDCPNIFTY",
    "INDIA VIX": "INDIAVIX",
}


# ─────────────────────────────────────────────────────────────────────────────
# DATA READER
# ─────────────────────────────────────────────────────────────────────────────
class TradeStoreReader:
    """Resolve a symbol to its parquet folder and load a clean OHLCV(+OI) frame."""

    def __init__(self, root: Path = TRADESTORE_ROOT):
        self.root = Path(root)

    # path layout:
    #   NSE/EQ/{tf}/{SYMBOL}/*.parquet
    #   NSE/INDEX/{tf}/{SYMBOL}/*.parquet
    #   NSE/NFO/FUTURES/{tf}/{SYMBOL}/*.parquet
    #   NSE/NFO/OPTIONS/{tf}/{SYMBOL}/*.parquet
    #   MCX/FUTURES/{tf}/{SYMBOL}/*.parquet      (tf in {minute, continuous})
    def resolve_dir(self, symbol: str, exchange: str,
                    asset: str, timeframe: str) -> Optional[Path]:
        symbol   = INDEX_ALIASES.get(symbol.upper(), symbol.upper())
        exchange = exchange.upper()
        asset    = asset.upper()
        tf       = timeframe.lower()

        if exchange == "MCX":
            base = self.root / "MCX" / "FUTURES" / tf / symbol
        elif asset in ("EQ", "EQUITY"):
            base = self.root / "NSE" / "EQ" / tf / symbol
        elif asset == "INDEX":
            base = self.root / "NSE" / "INDEX" / tf / symbol
        elif asset in ("FUT", "FUTURES"):
            base = self.root / "NSE" / "NFO" / "FUTURES" / tf / symbol
        elif asset in ("OPT", "OPTIONS"):
            base = self.root / "NSE" / "NFO" / "OPTIONS" / tf / symbol
        else:
            base = self.root / "NSE" / asset / tf / symbol

        return base if base.exists() else None

    def load(self, symbol: str, exchange: str = "NSE",
             asset: str = "EQ", timeframe: str = "daily",
             start: str | None = None, end: str | None = None,
             years: int | None = None) -> pd.DataFrame:
        """
        Load all years for one symbol, concatenated and sorted ascending.

        Parameters
        ----------
        years : if given, keep only the most recent N years of data.
        start/end : 'YYYY-MM-DD' filters.
        """
        folder = self.resolve_dir(symbol, exchange, asset, timeframe)
        if folder is None:
            raise FileNotFoundError(
                f"No data for {symbol} ({exchange}/{asset}/{timeframe}) under {self.root}"
            )

        files = sorted(glob.glob(str(folder / "*.parquet")))
        if not files:
            raise FileNotFoundError(f"Folder exists but no parquet files: {folder}")

        frames = [pd.read_parquet(f) for f in files]
        df = pd.concat(frames, ignore_index=True)

        # normalise datetime column name
        if "date" not in df.columns and "datetime" in df.columns:
            df.rename(columns={"datetime": "date"}, inplace=True)
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df = df.dropna(subset=["date"]).sort_values("date").reset_index(drop=True)

        # de-dup identical timestamps (keep last)
        df = df.drop_duplicates(subset=["date"], keep="last").reset_index(drop=True)

        if start:
            df = df[df["date"] >= pd.to_datetime(start)]
        if end:
            df = df[df["date"] <= pd.to_datetime(end)]
        if years:
            cutoff = df["date"].max() - pd.DateOffset(years=years)
            df = df[df["date"] >= cutoff]

        # numeric coercion
        for c in ("open", "high", "low", "close", "volume", "oi"):
            if c in df.columns:
                df[c] = pd.to_numeric(df[c], errors="coerce")

        return df.reset_index(drop=True)

    def available_symbols(self, exchange: str = "NSE",
                          asset: str = "EQ", timeframe: str = "daily") -> list[str]:
        if exchange.upper() == "MCX":
            base = self.root / "MCX" / "FUTURES" / timeframe.lower()
        elif asset.upper() in ("FUT", "FUTURES"):
            base = self.root / "NSE" / "NFO" / "FUTURES" / timeframe.lower()
        elif asset.upper() in ("OPT", "OPTIONS"):
            base = self.root / "NSE" / "NFO" / "OPTIONS" / timeframe.lower()
        elif asset.upper() == "INDEX":
            base = self.root / "NSE" / "INDEX" / timeframe.lower()
        else:
            base = self.root / "NSE" / "EQ" / timeframe.lower()
        if not base.exists():
            return []
        return sorted(p.name for p in base.iterdir() if p.is_dir())


# ─────────────────────────────────────────────────────────────────────────────
# INDICATORS
# ─────────────────────────────────────────────────────────────────────────────
def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    """Wilder's RSI."""
    delta = close.diff()
    gain  = delta.clip(lower=0)
    loss  = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    out = 100 - 100 / (1 + rs)
    return out.fillna(50)


def atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    h, l, c = df["high"], df["low"], df["close"]
    pc = c.shift()
    tr = pd.concat([(h - l), (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()


def ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9):
    line = ema(close, fast) - ema(close, slow)
    sig  = ema(line, signal)
    return line, sig, line - sig


def bollinger(close: pd.Series, period: int = 20, mult: float = 2.0):
    mid = close.rolling(period).mean()
    sd  = close.rolling(period).std()
    up, lo = mid + mult * sd, mid - mult * sd
    pctb = (close - lo) / (up - lo).replace(0, np.nan)
    bw   = (up - lo) / mid.replace(0, np.nan)
    return up, mid, lo, pctb, bw


def stochastic(df: pd.DataFrame, k: int = 14, d: int = 3):
    ll = df["low"].rolling(k).min()
    hh = df["high"].rolling(k).max()
    kp = 100 * (df["close"] - ll) / (hh - ll).replace(0, np.nan)
    return kp, kp.rolling(d).mean()


def adx(df: pd.DataFrame, period: int = 14):
    h, l, c = df["high"], df["low"], df["close"]
    up, dn = h.diff(), -l.diff()
    plus_dm  = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=df.index)
    minus_dm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=df.index)
    tr = pd.concat([(h - l), (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr_ = tr.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    pdi = 100 * plus_dm.ewm(alpha=1 / period, min_periods=period, adjust=False).mean() / atr_
    mdi = 100 * minus_dm.ewm(alpha=1 / period, min_periods=period, adjust=False).mean() / atr_
    dx  = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return dx.ewm(alpha=1 / period, min_periods=period, adjust=False).mean(), pdi, mdi


def cci(df: pd.DataFrame, period: int = 20) -> pd.Series:
    tp = (df["high"] + df["low"] + df["close"]) / 3
    sma_tp = tp.rolling(period).mean()
    md = (tp - sma_tp).abs().rolling(period).mean()
    return (tp - sma_tp) / (0.015 * md.replace(0, np.nan))


def williams_r(df: pd.DataFrame, period: int = 14) -> pd.Series:
    hh = df["high"].rolling(period).max()
    ll = df["low"].rolling(period).min()
    return -100 * (hh - df["close"]) / (hh - ll).replace(0, np.nan)


def mfi(df: pd.DataFrame, period: int = 14) -> pd.Series:
    tp = (df["high"] + df["low"] + df["close"]) / 3
    mf = tp * df["volume"]
    pos = mf.where(tp > tp.shift(), 0.0).rolling(period).sum()
    neg = mf.where(tp < tp.shift(), 0.0).rolling(period).sum()
    mfr = pos / neg.replace(0, np.nan)
    return 100 - 100 / (1 + mfr)


def cmf(df: pd.DataFrame, period: int = 20) -> pd.Series:
    rng = (df["high"] - df["low"]).replace(0, np.nan)
    mfm = ((df["close"] - df["low"]) - (df["high"] - df["close"])) / rng
    mfv = mfm * df["volume"]
    return mfv.rolling(period).sum() / df["volume"].rolling(period).sum().replace(0, np.nan)


def obv(df: pd.DataFrame) -> pd.Series:
    sign = np.sign(df["close"].diff()).fillna(0)
    return (sign * df["volume"]).cumsum()


def supertrend(df: pd.DataFrame, period: int = 10, mult: float = 3.0) -> pd.Series:
    """Return trend direction series: +1 up, -1 down."""
    hl2 = (df["high"] + df["low"]) / 2
    atr_ = atr(df, period)
    upper = (hl2 + mult * atr_).values
    lower = (hl2 - mult * atr_).values
    close = df["close"].values
    n = len(df)
    trend = np.ones(n, dtype=int)
    fu, fl = upper.copy(), lower.copy()
    for i in range(1, n):
        fu[i] = min(upper[i], fu[i - 1]) if close[i - 1] <= fu[i - 1] else upper[i]
        fl[i] = max(lower[i], fl[i - 1]) if close[i - 1] >= fl[i - 1] else lower[i]
        if close[i] > fu[i - 1]:
            trend[i] = 1
        elif close[i] < fl[i - 1]:
            trend[i] = -1
        else:
            trend[i] = trend[i - 1]
    return pd.Series(trend, index=df.index)


def aroon(df: pd.DataFrame, period: int = 25):
    up = df["high"].rolling(period + 1).apply(lambda x: (period - x.argmax()) / period * 100, raw=True)
    dn = df["low"].rolling(period + 1).apply(lambda x: (period - x.argmin()) / period * 100, raw=True)
    return up, dn


def add_indicators(df: pd.DataFrame, rsi_period: int = 14,
                   atr_period: int = 14, vol_window: int = 20) -> pd.DataFrame:
    """Attach the full indicator suite every analysis below relies on."""
    df = df.copy()
    c = df["close"]

    # ── core ──
    df["rsi"]   = rsi(c, rsi_period)
    df["atr"]   = atr(df, atr_period)
    df["body"]  = (c - df["open"]).abs()
    df["range"] = (df["high"] - df["low"]).replace(0, np.nan)
    df["body_pct"] = (df["body"] / df["range"]).fillna(0)          # 0 = doji, 1 = marubozu
    df["upper_wick"] = (df["high"] - df[["open", "close"]].max(axis=1)) / df["range"]
    df["lower_wick"] = (df[["open", "close"]].min(axis=1) - df["low"]) / df["range"]
    df["ret"]   = c.pct_change()
    df["atr_pct"] = (df["atr"] / c).replace([np.inf, -np.inf], np.nan)

    # ── moving averages ──
    for p in (9, 20, 50, 100, 200):
        df[f"ema{p}"] = ema(c, p)
    for p in (20, 50, 200):
        df[f"sma{p}"] = c.rolling(p).mean()
    df["ema20_slope"] = df["ema20"].diff()
    df["ema50_slope"] = df["ema50"].diff()

    # ── momentum ──
    df["macd"], df["macd_sig"], df["macd_hist"] = macd(c)
    df["stoch_k"], df["stoch_d"] = stochastic(df)
    df["cci"]        = cci(df)
    df["williams_r"] = williams_r(df)
    df["roc"]        = c.pct_change(10) * 100
    df["mom"]        = c.diff(10)
    df["adx"], df["di_plus"], df["di_minus"] = adx(df)
    df["aroon_up"], df["aroon_dn"] = aroon(df)
    df["supertrend"] = supertrend(df)

    # ── volatility / bands ──
    df["bb_up"], df["bb_mid"], df["bb_low"], df["bb_pctb"], df["bb_bw"] = bollinger(c)
    df["bb_bw_pct"] = df["bb_bw"].rolling(120, min_periods=20).rank(pct=True)   # squeeze gauge
    df["zscore"]    = (c - c.rolling(20).mean()) / c.rolling(20).std()

    # ── breakout structure ──
    df["dc_high"]   = df["high"].rolling(20).max().shift(1)
    df["dc_low"]    = df["low"].rolling(20).min().shift(1)
    df["hh_252"]    = df["high"].rolling(252, min_periods=50).max().shift(1)
    df["ll_252"]    = df["low"].rolling(252, min_periods=50).min().shift(1)

    # ── volume family ──
    if "volume" in df.columns and df["volume"].notna().any():
        df["vol_ma"]    = df["volume"].rolling(vol_window, min_periods=5).mean()
        df["vol_ratio"] = (df["volume"] / df["vol_ma"]).replace([np.inf, -np.inf], np.nan)
        df["vol_max20"] = df["volume"].rolling(vol_window, min_periods=5).max().shift(1)
        df["obv"]       = obv(df)
        df["obv_slope"] = df["obv"].diff(5)
        df["mfi"]       = mfi(df)
        df["cmf"]       = cmf(df)
    else:
        for col in ("vol_ma", "vol_ratio", "vol_max20", "obv",
                    "obv_slope", "mfi", "cmf"):
            df[col] = np.nan

    # ── open interest (futures) ──
    if "oi" in df.columns and df["oi"].notna().any():
        df["oi_chg"]     = df["oi"].diff()
        df["oi_chg_pct"] = df["oi"].pct_change()
    else:
        df["oi_chg"] = df["oi_chg_pct"] = np.nan

    df = add_candle_patterns(df)
    return df


# ─────────────────────────────────────────────────────────────────────────────
# CANDLESTICK PATTERNS  (vectorised boolean columns, prefix cdl_)
# ─────────────────────────────────────────────────────────────────────────────
def add_candle_patterns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    o, h, l, c = df["open"], df["high"], df["low"], df["close"]
    rng  = (h - l).replace(0, np.nan)
    body = (c - o).abs()
    upper = h - df[["open", "close"]].max(axis=1)
    lower = df[["open", "close"]].min(axis=1) - l
    green = c > o
    red   = c < o
    pc, po = c.shift(1), o.shift(1)
    p_green, p_red = pc > po, pc < po

    df["cdl_doji"]          = (body / rng) < 0.1
    df["cdl_hammer"]        = (lower > 2 * body) & (upper < body) & ((body / rng) < 0.4)
    df["cdl_shooting_star"] = (upper > 2 * body) & (lower < body) & ((body / rng) < 0.4)
    df["cdl_marubozu"]      = (body / rng) > 0.9
    df["cdl_bull_engulf"]   = green & p_red & (c >= po) & (o <= pc)
    df["cdl_bear_engulf"]   = red & p_green & (o >= pc) & (c <= po)
    df["cdl_bull_harami"]   = p_red & green & (c <= po) & (o >= pc)
    df["cdl_bear_harami"]   = p_green & red & (o <= pc) & (c >= po)
    df["cdl_inside"]        = (h < h.shift(1)) & (l > l.shift(1))
    df["cdl_outside"]       = (h > h.shift(1)) & (l < l.shift(1))
    df["cdl_pin_bull"]      = (lower > 2 * body) & (c > (h + l) / 2)
    df["cdl_pin_bear"]      = (upper > 2 * body) & (c < (h + l) / 2)
    # 3-candle
    g1, g2 = green.shift(1), green.shift(2)
    df["cdl_3_white"]       = green & g1 & g2 & (c > pc) & (pc > c.shift(2))
    df["cdl_3_black"]       = red & red.shift(1) & red.shift(2) & (c < pc) & (pc < c.shift(2))
    # NR7 — narrowest range of last 7 bars (volatility contraction)
    df["cdl_nr7"]           = rng == rng.rolling(7).min()
    for col in [c for c in df.columns if c.startswith("cdl_")]:
        df[col] = df[col].fillna(False)
    return df


def swing_points(df: pd.DataFrame, left: int = 3, right: int = 3) -> pd.DataFrame:
    """
    Mark confirmed swing highs/lows.
    A bar is a swing low if its low is the minimum across [i-left, i+right].
    The signal is only *known* `right` bars later (we record confirm index).
    """
    df = df.copy()
    n  = len(df)
    is_low  = np.zeros(n, dtype=bool)
    is_high = np.zeros(n, dtype=bool)
    lows  = df["low"].values
    highs = df["high"].values
    for i in range(left, n - right):
        win_lo = lows[i - left:i + right + 1]
        win_hi = highs[i - left:i + right + 1]
        if lows[i] == win_lo.min():
            is_low[i] = True
        if highs[i] == win_hi.max():
            is_high[i] = True
    df["swing_low"]  = is_low
    df["swing_high"] = is_high
    return df


def _forward_returns(df: pd.DataFrame, idx: list[int],
                     horizons=DEFAULT_HORIZONS) -> dict[int, np.ndarray]:
    """Forward % return from close[i] to close[i+h] for each event index i."""
    close = df["close"].values
    n = len(close)
    out = {}
    for h in horizons:
        vals = []
        for i in idx:
            j = i + h
            if j < n:
                vals.append((close[j] - close[i]) / close[i] * 100.0)
        out[h] = np.array(vals, dtype=float)
    return out


def _stats(arr: np.ndarray, direction: str = "up") -> dict:
    """Summarise a forward-return distribution. direction picks the 'hit' side."""
    if arr.size == 0:
        return dict(n=0)
    if direction == "up":
        hit = float((arr > 0).mean())
    else:
        hit = float((arr < 0).mean())
    return dict(
        n=int(arr.size),
        hit_rate=round(hit * 100, 1),
        avg_move=round(float(arr.mean()), 2),
        median=round(float(np.median(arr)), 2),
        std=round(float(arr.std()), 2),
        best=round(float(arr.max()), 2),
        worst=round(float(arr.min()), 2),
    )


# ─────────────────────────────────────────────────────────────────────────────
# SIGNAL LIBRARY  —  every detector returns a boolean Series (active per bar)
# ─────────────────────────────────────────────────────────────────────────────
# Each entry: (name, category, direction, function(df) -> bool Series)
# direction "bull" = expects price up, "bear" = expects price down.
# The historical EDGE of each signal is measured automatically by signal_edge().

def _cross_up(a: pd.Series, b: pd.Series) -> pd.Series:
    return (a > b) & (a.shift(1) <= b.shift(1))


def _cross_dn(a: pd.Series, b: pd.Series) -> pd.Series:
    return (a < b) & (a.shift(1) >= b.shift(1))


SIGNAL_DEFS: list[tuple] = [
    # ── momentum / oscillators ──
    ("RSI oversold (<30)",        "momentum", "bull", lambda d: d["rsi"] < 30),
    ("RSI overbought (>70)",      "momentum", "bear", lambda d: d["rsi"] > 70),
    ("RSI cross up 30",           "momentum", "bull", lambda d: _cross_up(d["rsi"], pd.Series(30, index=d.index))),
    ("RSI cross dn 70",           "momentum", "bear", lambda d: _cross_dn(d["rsi"], pd.Series(70, index=d.index))),
    ("MACD bull cross",           "momentum", "bull", lambda d: _cross_up(d["macd"], d["macd_sig"])),
    ("MACD bear cross",           "momentum", "bear", lambda d: _cross_dn(d["macd"], d["macd_sig"])),
    ("MACD hist > 0 turn",        "momentum", "bull", lambda d: (d["macd_hist"] > 0) & (d["macd_hist"].shift(1) <= 0)),
    ("Stoch oversold cross",      "momentum", "bull", lambda d: _cross_up(d["stoch_k"], d["stoch_d"]) & (d["stoch_k"] < 30)),
    ("Stoch overbought cross",    "momentum", "bear", lambda d: _cross_dn(d["stoch_k"], d["stoch_d"]) & (d["stoch_k"] > 70)),
    ("CCI oversold (<-100)",      "momentum", "bull", lambda d: d["cci"] < -100),
    ("CCI overbought (>100)",     "momentum", "bear", lambda d: d["cci"] > 100),
    ("Williams%R oversold",       "momentum", "bull", lambda d: d["williams_r"] < -80),
    ("Williams%R overbought",     "momentum", "bear", lambda d: d["williams_r"] > -20),
    ("ROC turns positive",        "momentum", "bull", lambda d: (d["roc"] > 0) & (d["roc"].shift(1) <= 0)),

    # ── trend ──
    ("Price > EMA200",            "trend",    "bull", lambda d: d["close"] > d["ema200"]),
    ("Price < EMA200",            "trend",    "bear", lambda d: d["close"] < d["ema200"]),
    ("Golden cross 50/200",       "trend",    "bull", lambda d: _cross_up(d["sma50"], d["sma200"])),
    ("Death cross 50/200",        "trend",    "bear", lambda d: _cross_dn(d["sma50"], d["sma200"])),
    ("EMA20 > EMA50 stack",       "trend",    "bull", lambda d: (d["ema20"] > d["ema50"]) & (d["ema50"] > d["ema200"])),
    ("EMA20 < EMA50 stack",       "trend",    "bear", lambda d: (d["ema20"] < d["ema50"]) & (d["ema50"] < d["ema200"])),
    ("ADX strong + DI+ > DI-",    "trend",    "bull", lambda d: (d["adx"] > 25) & (d["di_plus"] > d["di_minus"])),
    ("ADX strong + DI- > DI+",    "trend",    "bear", lambda d: (d["adx"] > 25) & (d["di_minus"] > d["di_plus"])),
    ("Supertrend flip up",        "trend",    "bull", lambda d: (d["supertrend"] == 1) & (d["supertrend"].shift(1) == -1)),
    ("Supertrend flip down",      "trend",    "bear", lambda d: (d["supertrend"] == -1) & (d["supertrend"].shift(1) == 1)),
    ("Aroon up dominant",         "trend",    "bull", lambda d: (d["aroon_up"] > 70) & (d["aroon_dn"] < 30)),
    ("Aroon down dominant",       "trend",    "bear", lambda d: (d["aroon_dn"] > 70) & (d["aroon_up"] < 30)),

    # ── breakout / structure ──
    ("Donchian-20 breakout",      "breakout", "bull", lambda d: d["close"] > d["dc_high"]),
    ("Donchian-20 breakdown",     "breakout", "bear", lambda d: d["close"] < d["dc_low"]),
    ("52w high breakout",         "breakout", "bull", lambda d: d["close"] > d["hh_252"]),
    ("52w low breakdown",         "breakout", "bear", lambda d: d["close"] < d["ll_252"]),

    # ── volatility / mean reversion ──
    ("Close below lower BB",      "volatility", "bull", lambda d: d["close"] < d["bb_low"]),
    ("Close above upper BB",      "volatility", "bear", lambda d: d["close"] > d["bb_up"]),
    ("BB squeeze release up",     "volatility", "bull", lambda d: (d["bb_bw_pct"].shift(1) < 0.2) & (d["close"] > d["bb_mid"]) & (d["bb_bw_pct"] > d["bb_bw_pct"].shift(1))),
    ("Z-score < -2 (oversold)",   "volatility", "bull", lambda d: d["zscore"] < -2),
    ("Z-score > 2 (overbought)",  "volatility", "bear", lambda d: d["zscore"] > 2),

    # ── volume ──
    ("OBV rising",                "volume",   "bull", lambda d: d["obv_slope"] > 0),
    ("OBV falling",               "volume",   "bear", lambda d: d["obv_slope"] < 0),
    ("MFI oversold (<20)",        "volume",   "bull", lambda d: d["mfi"] < 20),
    ("MFI overbought (>80)",      "volume",   "bear", lambda d: d["mfi"] > 80),
    ("CMF positive (>0.1)",       "volume",   "bull", lambda d: d["cmf"] > 0.1),
    ("CMF negative (<-0.1)",      "volume",   "bear", lambda d: d["cmf"] < -0.1),
    ("Volume spike up bar",       "volume",   "bull", lambda d: (d["vol_ratio"] > 2) & (d["close"] > d["open"])),
    ("Volume spike down bar",     "volume",   "bear", lambda d: (d["vol_ratio"] > 2) & (d["close"] < d["open"])),

    # ── candlestick ──
    ("Bullish engulfing",         "candle",   "bull", lambda d: d["cdl_bull_engulf"]),
    ("Bearish engulfing",         "candle",   "bear", lambda d: d["cdl_bear_engulf"]),
    ("Hammer",                    "candle",   "bull", lambda d: d["cdl_hammer"]),
    ("Shooting star",             "candle",   "bear", lambda d: d["cdl_shooting_star"]),
    ("Bullish harami",            "candle",   "bull", lambda d: d["cdl_bull_harami"]),
    ("Bearish harami",            "candle",   "bear", lambda d: d["cdl_bear_harami"]),
    ("Bullish pin bar",           "candle",   "bull", lambda d: d["cdl_pin_bull"]),
    ("Bearish pin bar",           "candle",   "bear", lambda d: d["cdl_pin_bear"]),
    ("Three white soldiers",      "candle",   "bull", lambda d: d["cdl_3_white"]),
    ("Three black crows",         "candle",   "bear", lambda d: d["cdl_3_black"]),

    # ── open interest (futures) ──
    ("OI long buildup",           "oi",       "bull", lambda d: (d["ret"] > 0) & (d["oi_chg"] > 0)),
    ("OI short buildup",          "oi",       "bear", lambda d: (d["ret"] < 0) & (d["oi_chg"] > 0)),
    ("OI short covering",         "oi",       "bull", lambda d: (d["ret"] > 0) & (d["oi_chg"] < 0)),
    ("OI long unwinding",         "oi",       "bear", lambda d: (d["ret"] < 0) & (d["oi_chg"] < 0)),
]


def signal_edge(df: pd.DataFrame, mask: pd.Series, direction: str,
                horizon: int) -> dict:
    """Historical forward-return edge of a boolean signal at one horizon."""
    mask = mask.fillna(False)
    idx = list(np.where(mask.values)[0])
    fr = _forward_returns(df, idx, (horizon,))[horizon]
    return _stats(fr, "up" if direction == "bull" else "down")


def compute_signals(df: pd.DataFrame, horizon: int = 5,
                    min_samples: int = 20) -> list[dict]:
    """
    Evaluate every signal in SIGNAL_DEFS: its historical edge + whether it is
    active on the latest bar. Skips signals whose required column is missing
    (e.g. OI signals on equities).
    """
    out = []
    last = len(df) - 1
    for name, cat, direction, fn in SIGNAL_DEFS:
        try:
            mask = fn(df)
        except Exception:
            continue
        if mask is None or mask.isna().all():
            continue
        mask = mask.fillna(False)
        edge = signal_edge(df, mask, direction, horizon)
        active = bool(mask.iloc[last]) if len(mask) else False
        out.append({
            "name": name, "category": cat, "direction": direction,
            "events": edge.get("n", 0),
            "hit_rate": edge.get("hit_rate"),
            "avg_move": edge.get("avg_move"),
            "active": active,
            "reliable": edge.get("n", 0) >= min_samples,
        })
    return out


def confluence(df: pd.DataFrame, horizon: int = 5,
               min_samples: int = 20) -> dict:
    """
    Aggregate every ACTIVE, statistically-reliable signal into a single
    next-bar(s) probability. Each signal votes with weight =
    (edge strength) × (sample-size confidence). Bullish signals vote toward
    P(up); bearish toward P(down).
    """
    signals = compute_signals(df, horizon, min_samples)
    num = den = 0.0
    bull_votes, bear_votes = [], []

    for s in signals:
        if not s["active"] or not s["reliable"] or s["hit_rate"] is None:
            continue
        hr = s["hit_rate"] / 100.0
        p_up = hr if s["direction"] == "bull" else (1 - hr)   # bear hit = % fell
        n = s["events"]
        edge_strength = abs(p_up - 0.5)            # 0 = coin-flip, 0.5 = certain
        conf = min(n, 200) / 200.0                  # sample-size confidence
        w = edge_strength * conf
        if w <= 0:
            continue
        num += w * p_up
        den += w
        rec = {"name": s["name"], "category": s["category"],
               "hit_rate": s["hit_rate"], "events": n,
               "p_up": round(p_up, 3), "weight": round(w, 3)}
        (bull_votes if p_up >= 0.5 else bear_votes).append(rec)

    prob_up = round(num / den, 3) if den > 0 else 0.5
    active_all = [s for s in signals if s["active"]]

    return {
        "horizon_bars": horizon,
        "prob_up": prob_up,
        "prob_down": round(1 - prob_up, 3),
        "bias": "BULLISH" if prob_up > 0.55 else "BEARISH" if prob_up < 0.45 else "NEUTRAL",
        "active_total": len(active_all),
        # nominal (textbook) direction of active signals
        "active_bullish": sum(1 for s in active_all if s["direction"] == "bull"),
        "active_bearish": sum(1 for s in active_all if s["direction"] == "bear"),
        # realized-evidence voters (what actually happened historically)
        "voters": len(bull_votes) + len(bear_votes),
        "voters_bullish": len(bull_votes),
        "voters_bearish": len(bear_votes),
        "top_bullish": sorted(bull_votes, key=lambda x: -x["weight"])[:8],
        "top_bearish": sorted(bear_votes, key=lambda x: -x["weight"])[:8],
        "all_active": [s["name"] for s in active_all],
    }


# ─────────────────────────────────────────────────────────────────────────────
# RESULT CONTAINER
# ─────────────────────────────────────────────────────────────────────────────
@dataclass
class AnalysisResult:
    symbol: str
    exchange: str
    asset: str
    timeframe: str
    bars: int
    last_date: str
    last_close: float
    rsi_divergence: dict = field(default_factory=dict)
    volume_spike: dict = field(default_factory=dict)
    gap_analysis: dict = field(default_factory=dict)
    levels: dict = field(default_factory=dict)
    signals: list = field(default_factory=list)
    confluence: dict = field(default_factory=dict)
    ml: dict = field(default_factory=dict)
    verdict: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "symbol": self.symbol, "exchange": self.exchange,
            "asset": self.asset, "timeframe": self.timeframe,
            "bars": self.bars, "last_date": self.last_date,
            "last_close": self.last_close,
            "rsi_divergence": self.rsi_divergence,
            "volume_spike": self.volume_spike,
            "gap_analysis": self.gap_analysis,
            "levels": self.levels,
            "signals": self.signals,
            "confluence": self.confluence,
            "ml": self.ml,
            "verdict": self.verdict,
        }


# ─────────────────────────────────────────────────────────────────────────────
# MAIN ANALYZER
# ─────────────────────────────────────────────────────────────────────────────
class MarketAnalyzer:
    """High-level API: load + run all four analyses + optional ML layer."""

    def __init__(self, reader: TradeStoreReader | None = None):
        self.reader = reader or TradeStoreReader()

    # ── load ────────────────────────────────────────────────────────────────
    def load(self, symbol: str, exchange: str = "NSE", asset: str = "EQ",
             timeframe: str = "daily", **kw) -> pd.DataFrame:
        df = self.reader.load(symbol, exchange, asset, timeframe, **kw)
        return add_indicators(df)

    # ── 1. RSI DIVERGENCE ─────────────────────────────────────────────────────
    def rsi_divergence(self, df: pd.DataFrame, left: int = 3, right: int = 3,
                       lookback: int = 60, recent_bars: int = 10,
                       horizons=DEFAULT_HORIZONS) -> dict:
        """
        Bullish: price lower-low, RSI higher-low → reversal up expected.
        Bearish: price higher-high, RSI lower-high → reversal down expected.

        Returns backtested forward-return stats for both, plus whether a
        divergence confirmed within the last `recent_bars` bars (live signal).
        """
        sp = swing_points(df, left, right)
        rsi_v = sp["rsi"].values

        bull_idx, bear_idx = [], []
        low_piv  = [i for i in range(len(sp)) if sp["swing_low"].iat[i]]
        high_piv = [i for i in range(len(sp)) if sp["swing_high"].iat[i]]

        # bullish: compare consecutive swing lows within lookback
        for a, b in zip(low_piv, low_piv[1:]):
            if b - a > lookback:
                continue
            if sp["low"].iat[b] < sp["low"].iat[a] and rsi_v[b] > rsi_v[a]:
                confirm = min(b + right, len(sp) - 1)   # signal known `right` bars later
                bull_idx.append(confirm)

        # bearish: compare consecutive swing highs
        for a, b in zip(high_piv, high_piv[1:]):
            if b - a > lookback:
                continue
            if sp["high"].iat[b] > sp["high"].iat[a] and rsi_v[b] < rsi_v[a]:
                confirm = min(b + right, len(sp) - 1)
                bear_idx.append(confirm)

        bull_fr = _forward_returns(df, bull_idx, horizons)
        bear_fr = _forward_returns(df, bear_idx, horizons)

        last_i = len(df) - 1
        live_bull = any(last_i - i <= recent_bars for i in bull_idx)
        live_bear = any(last_i - i <= recent_bars for i in bear_idx)

        return {
            "bullish": {
                "events": len(bull_idx),
                "forward_stats": {h: _stats(bull_fr[h], "up") for h in horizons},
                "live_signal": live_bull,
            },
            "bearish": {
                "events": len(bear_idx),
                "forward_stats": {h: _stats(bear_fr[h], "down") for h in horizons},
                "live_signal": live_bear,
            },
            "interpretation": _divergence_text(bull_idx, bear_idx, bull_fr,
                                               bear_fr, live_bull, live_bear, horizons),
        }

    # ── 2. VOLUME-SPIKE INDECISION ────────────────────────────────────────────
    def volume_spike_indecision(self, df: pd.DataFrame,
                                body_thresh: float = 0.3,
                                vol_mult: float = 1.0,
                                trend_lookback: int = 5,
                                horizons=DEFAULT_HORIZONS) -> dict:
        """
        Event = small-body (indecisive) candle whose volume exceeds the prior
        20-bar maximum (vol_mult=1.0) or `vol_mult`×20-bar average.

        "Reversal" is measured relative to the prior `trend_lookback`-bar trend:
        after an up-trend we check for a down move and vice-versa.
        """
        if "vol_ratio" not in df.columns or df["vol_ratio"].isna().all():
            return {"available": False, "reason": "no volume data"}

        idx = []
        prior_dir = []   # +1 up-trend, -1 down-trend before the event
        close = df["close"].values
        for i in range(trend_lookback, len(df) - 1):
            small_body = df["body_pct"].iat[i] <= body_thresh
            # volume spike: above prior 20-bar max OR above mult×avg
            spike = False
            if not np.isnan(df["vol_max20"].iat[i]):
                spike = df["volume"].iat[i] > df["vol_max20"].iat[i]
            if not spike and not np.isnan(df["vol_ratio"].iat[i]):
                spike = df["vol_ratio"].iat[i] >= max(vol_mult, 1.5)
            if small_body and spike:
                trend = close[i] - close[i - trend_lookback]
                idx.append(i)
                prior_dir.append(1 if trend > 0 else -1)

        fr = _forward_returns(df, idx, horizons)
        prior_dir = np.array(prior_dir)

        # reversal stats: forward move opposite to prior trend
        rev_stats = {}
        for h in horizons:
            arr = fr[h]
            if arr.size == 0:
                rev_stats[h] = dict(n=0); continue
            pdir = prior_dir[:arr.size]
            reversed_ = ((pdir > 0) & (arr < 0)) | ((pdir < 0) & (arr > 0))
            # signed "reversal magnitude" = move in the reversal direction
            rev_mag = np.where(pdir > 0, -arr, arr)
            rev_stats[h] = dict(
                n=int(arr.size),
                reversal_rate=round(float(reversed_.mean()) * 100, 1),
                avg_reversal_move=round(float(rev_mag.mean()), 2),
                median_reversal=round(float(np.median(rev_mag)), 2),
            )

        last_i = len(df) - 1
        live = (last_i in idx) or ((last_i - 1) in idx)

        return {
            "available": True,
            "events": len(idx),
            "reversal_stats": rev_stats,
            "live_signal": live,
            "interpretation": _volspike_text(idx, rev_stats, live, horizons),
        }

    # ── 3. GAP ANALYSIS ───────────────────────────────────────────────────────
    def gap_analysis(self, df: pd.DataFrame, gap_thresh: float = 0.3,
                     horizons=DEFAULT_HORIZONS) -> dict:
        """
        Gap = today's open vs yesterday's close (in %).
        For each gap-up / gap-down event we measure, split by whether the
        candle's first move (open→close sign) confirmed or faded the gap:
          - gap fill  : price returned to the prior close during the bar
          - continuation: close finished beyond the open in the gap direction
        """
        df = df.copy()
        df["prev_close"] = df["close"].shift(1)
        df["gap_pct"] = (df["open"] - df["prev_close"]) / df["prev_close"] * 100.0

        gap_up   = df[df["gap_pct"] >= gap_thresh]
        gap_down = df[df["gap_pct"] <= -gap_thresh]

        def _bucket(sub: pd.DataFrame, direction: str) -> dict:
            if sub.empty:
                return dict(n=0)
            # gap-fill: gap up filled if low <= prev_close; gap down if high >= prev_close
            if direction == "up":
                filled = (sub["low"] <= sub["prev_close"]).mean()
            else:
                filled = (sub["high"] >= sub["prev_close"]).mean()
            # candle confirmed gap = close beyond open in gap direction
            if direction == "up":
                confirmed = (sub["close"] > sub["open"])
            else:
                confirmed = (sub["close"] < sub["open"])
            # next-day continuation given confirm vs fade
            idx_conf = [df.index.get_loc(i) for i in sub.index[confirmed.values]]
            idx_fade = [df.index.get_loc(i) for i in sub.index[~confirmed.values]]
            fr_conf = _forward_returns(df, idx_conf, horizons)
            fr_fade = _forward_returns(df, idx_fade, horizons)
            d = "up" if direction == "up" else "down"
            return dict(
                n=int(len(sub)),
                avg_gap=round(float(sub["gap_pct"].mean()), 2),
                fill_rate_same_bar=round(float(filled) * 100, 1),
                first_candle_confirm_rate=round(float(confirmed.mean()) * 100, 1),
                fwd_if_confirmed={h: _stats(fr_conf[h], d) for h in horizons},
                fwd_if_faded={h: _stats(fr_fade[h], d) for h in horizons},
            )

        # latest gap
        last = df.iloc[-1]
        live_gap = None
        if abs(last["gap_pct"]) >= gap_thresh and not np.isnan(last["gap_pct"]):
            live_gap = {
                "direction": "up" if last["gap_pct"] > 0 else "down",
                "gap_pct": round(float(last["gap_pct"]), 2),
                "date": str(last["date"])[:10],
            }

        up_b, dn_b = _bucket(gap_up, "up"), _bucket(gap_down, "down")
        return {
            "gap_up": up_b,
            "gap_down": dn_b,
            "live_gap": live_gap,
            "interpretation": _gap_text(up_b, dn_b, live_gap),
        }

    # ── 4. DEMAND / SUPPLY LEVELS ─────────────────────────────────────────────
    def demand_supply_zones(self, df: pd.DataFrame, left: int = 5, right: int = 5,
                            cluster_pct: float = 0.5, top_n: int = 6) -> dict:
        """
        Build support (demand) and resistance (supply) zones from swing pivots,
        clustered by proximity and ranked by:  touches × recency × volume.
        """
        sp = swing_points(df, left, right)
        last_close = float(df["close"].iat[-1])
        n = len(df)

        raw = []   # (price, kind, idx, volume)
        for i in range(n):
            if sp["swing_low"].iat[i]:
                v = df["volume"].iat[i] if "volume" in df.columns else 0
                raw.append((sp["low"].iat[i], "demand", i, v))
            if sp["swing_high"].iat[i]:
                v = df["volume"].iat[i] if "volume" in df.columns else 0
                raw.append((sp["high"].iat[i], "supply", i, v))

        # cluster levels within cluster_pct of each other
        clusters: list[dict] = []
        for price, kind, i, v in sorted(raw, key=lambda x: x[0]):
            placed = False
            for c in clusters:
                if c["kind"] == kind and abs(price - c["price"]) / c["price"] * 100 <= cluster_pct:
                    # update weighted price
                    c["touches"] += 1
                    c["last_idx"] = max(c["last_idx"], i)
                    c["vol"] += float(v) if not np.isnan(v) else 0.0
                    c["price"] = (c["price"] * (c["touches"] - 1) + price) / c["touches"]
                    placed = True
                    break
            if not placed:
                clusters.append(dict(price=float(price), kind=kind, touches=1,
                                     last_idx=i, vol=float(v) if not np.isnan(v) else 0.0))

        # score: touches × recency × log-volume
        max_vol = max((c["vol"] for c in clusters), default=1.0) or 1.0
        for c in clusters:
            recency = (c["last_idx"] + 1) / n             # 0..1, newer = higher
            volw    = np.log1p(c["vol"]) / np.log1p(max_vol) if max_vol > 0 else 0
            c["strength"] = round(c["touches"] * (0.5 + recency) * (0.5 + volw), 2)
            c["price"] = round(c["price"], 2)
            c.pop("vol", None)
            c.pop("last_idx", None)

        supports = sorted([c for c in clusters if c["price"] < last_close],
                          key=lambda x: -x["strength"])[:top_n]
        resists  = sorted([c for c in clusters if c["price"] > last_close],
                          key=lambda x: -x["strength"])[:top_n]

        nearest_sup = max((c for c in clusters if c["price"] < last_close),
                          key=lambda x: x["price"], default=None)
        nearest_res = min((c for c in clusters if c["price"] > last_close),
                          key=lambda x: x["price"], default=None)

        return {
            "last_close": last_close,
            "supports": supports,
            "resistances": resists,
            "nearest_support": nearest_sup,
            "nearest_resistance": nearest_res,
        }

    # ── LEVEL PREDICTION (combines zones + ATR) ───────────────────────────────
    def predict_levels(self, df: pd.DataFrame) -> dict:
        """Project next support/resistance & ATR-based target bands."""
        zones = self.demand_supply_zones(df)
        last_close = float(df["close"].iat[-1])
        a = float(df["atr"].iat[-1]) if not np.isnan(df["atr"].iat[-1]) else last_close * 0.01

        return {
            "last_close": round(last_close, 2),
            "atr": round(a, 2),
            "nearest_support": zones["nearest_support"],
            "nearest_resistance": zones["nearest_resistance"],
            "upside_targets": [round(last_close + k * a, 2) for k in (1, 2, 3)],
            "downside_targets": [round(last_close - k * a, 2) for k in (1, 2, 3)],
            "expected_range_1bar": [round(last_close - a, 2), round(last_close + a, 2)],
            "zones": zones,
        }

    # ── ML LAYER ──────────────────────────────────────────────────────────────
    def ml_predict(self, df: pd.DataFrame, horizon: int = 5,
                   move_thresh: float = 0.0, test_frac: float = 0.2) -> dict:
        """
        Layered ML: build features from indicators + the empirical pattern flags,
        train a gradient-boosting classifier for P(up over `horizon` bars), and a
        regressor for the expected move. Time-ordered split (no shuffle).
        """
        try:
            from sklearn.ensemble import (GradientBoostingClassifier,
                                          GradientBoostingRegressor)
            from sklearn.metrics import accuracy_score, roc_auc_score
        except ImportError:
            return {"available": False, "reason": "scikit-learn not installed"}

        feat = self._build_features(df)
        if len(feat) < 200:
            return {"available": False, "reason": f"insufficient data ({len(feat)} rows)"}

        close = df["close"].values
        fwd = np.full(len(df), np.nan)
        for i in range(len(df) - horizon):
            fwd[i] = (close[i + horizon] - close[i]) / close[i] * 100.0
        feat = feat.assign(_fwd=fwd[feat.index])
        feat = feat.dropna()

        y_cls = (feat["_fwd"] > move_thresh).astype(int)
        y_reg = feat["_fwd"]
        X = feat.drop(columns=["_fwd"])

        split = int(len(X) * (1 - test_frac))
        Xtr, Xte = X.iloc[:split], X.iloc[split:]
        ytr_c, yte_c = y_cls.iloc[:split], y_cls.iloc[split:]
        ytr_r = y_reg.iloc[:split]

        clf = GradientBoostingClassifier(n_estimators=200, max_depth=3,
                                         learning_rate=0.05, subsample=0.8,
                                         random_state=42)
        reg = GradientBoostingRegressor(n_estimators=200, max_depth=3,
                                        learning_rate=0.05, subsample=0.8,
                                        random_state=42)
        clf.fit(Xtr, ytr_c)
        reg.fit(Xtr, ytr_r)

        # holdout metrics
        proba_te = clf.predict_proba(Xte)[:, 1]
        acc = accuracy_score(yte_c, (proba_te > 0.5).astype(int))
        try:
            auc = roc_auc_score(yte_c, proba_te)
        except ValueError:
            auc = float("nan")

        # latest-bar prediction
        x_last = X.iloc[[-1]]
        p_up = float(clf.predict_proba(x_last)[0, 1])
        exp_move = float(reg.predict(x_last)[0])

        # feature importances
        imp = sorted(zip(X.columns, clf.feature_importances_),
                     key=lambda t: -t[1])[:8]

        return {
            "available": True,
            "horizon_bars": horizon,
            "train_rows": int(len(Xtr)),
            "test_rows": int(len(Xte)),
            "holdout_accuracy": round(float(acc), 3),
            "holdout_auc": round(float(auc), 3) if auc == auc else None,
            "prob_up": round(p_up, 3),
            "prob_down": round(1 - p_up, 3),
            "expected_move_pct": round(exp_move, 2),
            "direction": "UP" if p_up > 0.5 else "DOWN",
            "top_features": [(f, round(float(w), 3)) for f, w in imp],
        }

    def _build_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Engineer the ML feature matrix from indicators + pattern context."""
        f = pd.DataFrame(index=df.index)
        # momentum
        f["rsi"]       = df["rsi"]
        f["rsi_chg"]   = df["rsi"].diff()
        f["macd_hist"] = df["macd_hist"]
        f["stoch_k"]   = df["stoch_k"]
        f["cci"]       = df["cci"]
        f["williams_r"] = df["williams_r"]
        f["roc"]       = df["roc"]
        # trend
        f["adx"]       = df["adx"]
        f["di_diff"]   = df["di_plus"] - df["di_minus"]
        f["supertrend"] = df["supertrend"]
        f["close_vs_ema20"]  = df["close"] / df["ema20"] - 1
        f["close_vs_ema50"]  = df["close"] / df["ema50"] - 1
        f["close_vs_ema200"] = df["close"] / df["ema200"] - 1
        f["ema20_slope"] = df["ema20_slope"]
        # volatility / structure
        f["atr_pct"]   = df["atr_pct"]
        f["bb_pctb"]   = df["bb_pctb"]
        f["bb_bw"]     = df["bb_bw"]
        f["zscore"]    = df["zscore"]
        f["body_pct"]  = df["body_pct"]
        f["upper_wick"] = df["upper_wick"]
        f["lower_wick"] = df["lower_wick"]
        # returns
        f["ret1"]      = df["ret"]
        f["ret3"]      = df["close"].pct_change(3)
        f["ret5"]      = df["close"].pct_change(5)
        f["ret10"]     = df["close"].pct_change(10)
        # volume
        if "vol_ratio" in df.columns and df["vol_ratio"].notna().any():
            f["vol_ratio"] = df["vol_ratio"]
            f["mfi"]       = df["mfi"]
            f["cmf"]       = df["cmf"]
            f["obv_slope"] = df["obv_slope"]
        # open interest
        if "oi" in df.columns and df["oi"].notna().any():
            f["oi_chg_pct"] = df["oi_chg_pct"]
        # gap + day-of-week seasonality
        f["gap_pct"] = (df["open"] - df["close"].shift(1)) / df["close"].shift(1) * 100
        f["dow"] = pd.to_datetime(df["date"]).dt.dayofweek
        return f.replace([np.inf, -np.inf], np.nan).dropna()

    # ── ORCHESTRATION ─────────────────────────────────────────────────────────
    def analyze(self, symbol: str, exchange: str = "NSE", asset: str = "EQ",
                timeframe: str = "daily", run_ml: bool = True,
                ml_horizon: int = 5, **load_kw) -> AnalysisResult:
        df = self.load(symbol, exchange, asset, timeframe, **load_kw)
        if len(df) < 50:
            raise ValueError(f"{symbol}: only {len(df)} bars — need at least 50.")

        res = AnalysisResult(
            symbol=symbol.upper(), exchange=exchange.upper(),
            asset=asset.upper(), timeframe=timeframe.lower(),
            bars=len(df), last_date=str(df["date"].iat[-1])[:19],
            last_close=round(float(df["close"].iat[-1]), 2),
        )
        res.rsi_divergence = self.rsi_divergence(df)
        res.volume_spike   = self.volume_spike_indecision(df)
        res.gap_analysis   = self.gap_analysis(df)
        res.levels         = self.predict_levels(df)
        res.signals        = compute_signals(df, horizon=ml_horizon)
        res.confluence     = confluence(df, horizon=ml_horizon)
        if run_ml:
            res.ml = self.ml_predict(df, horizon=ml_horizon)
        res.verdict = self._build_verdict(res)
        return res

    # ── final blended verdict ────────────────────────────────────────────────
    def _build_verdict(self, res: AnalysisResult,
                       conf_weight: float = 0.5) -> dict:
        """
        Blend the empirical confluence probability with the ML probability into
        one next-trade call. If ML is unavailable, confluence stands alone.
        """
        cp = res.confluence.get("prob_up", 0.5)
        if res.ml.get("available"):
            mp = res.ml.get("prob_up", 0.5)
            p_up = conf_weight * cp + (1 - conf_weight) * mp
            basis = "confluence + ML"
        else:
            p_up = cp
            basis = "confluence only"
        p_up = round(float(p_up), 3)

        if p_up >= 0.60:
            action, conf = "LONG", "high" if p_up >= 0.68 else "moderate"
        elif p_up <= 0.40:
            action, conf = "SHORT", "high" if p_up <= 0.32 else "moderate"
        else:
            action, conf = "NEUTRAL", "low"

        lv = res.levels
        target = lv["upside_targets"][1] if action == "LONG" else \
                 lv["downside_targets"][1] if action == "SHORT" else None
        stop = (lv["nearest_support"]["price"] if action == "LONG" and lv.get("nearest_support")
                else lv["nearest_resistance"]["price"] if action == "SHORT" and lv.get("nearest_resistance")
                else None)

        return {
            "action": action,
            "confidence": conf,
            "prob_up": p_up,
            "prob_down": round(1 - p_up, 3),
            "basis": basis,
            "active_signals": res.confluence.get("active_total", 0),
            "bullish_signals": res.confluence.get("voters_bullish", 0),
            "bearish_signals": res.confluence.get("voters_bearish", 0),
            "suggested_target": target,
            "suggested_stop": stop,
        }


# ─────────────────────────────────────────────────────────────────────────────
# HUMAN-READABLE INTERPRETATION HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def _divergence_text(bull_idx, bear_idx, bull_fr, bear_fr,
                     live_bull, live_bear, horizons) -> str:
    h = 5 if 5 in horizons else horizons[0]
    parts = []
    if bull_idx:
        s = _stats(bull_fr[h], "up")
        parts.append(f"Bullish RSI divergence seen {len(bull_idx)}× — "
                     f"{s.get('hit_rate','?')}% rose over next {h} bars "
                     f"(avg {s.get('avg_move','?')}%).")
    if bear_idx:
        s = _stats(bear_fr[h], "down")
        parts.append(f"Bearish divergence seen {len(bear_idx)}× — "
                     f"{s.get('hit_rate','?')}% fell over next {h} bars "
                     f"(avg {s.get('avg_move','?')}%).")
    if live_bull:
        parts.append("⚡ LIVE bullish divergence on recent bars — reversal up favoured.")
    if live_bear:
        parts.append("⚡ LIVE bearish divergence on recent bars — reversal down favoured.")
    return " ".join(parts) or "No RSI divergence events found."


def _volspike_text(idx, rev_stats, live, horizons) -> str:
    if not idx:
        return "No indecision+volume-spike events found."
    h = 5 if 5 in horizons else horizons[0]
    s = rev_stats.get(h, {})
    msg = (f"Indecisive candle on above-average volume seen {len(idx)}× — "
           f"reversal within {h} bars {s.get('reversal_rate','?')}% of the time "
           f"(avg reversal move {s.get('avg_reversal_move','?')}%).")
    if live:
        msg += " ⚡ LIVE signal on the latest bar."
    return msg


def _gap_text(up_b, dn_b, live_gap) -> str:
    parts = []
    if up_b.get("n"):
        parts.append(f"Gap-ups ({up_b['n']}): same-bar fill {up_b['fill_rate_same_bar']}%, "
                     f"first candle confirmed {up_b['first_candle_confirm_rate']}%.")
    if dn_b.get("n"):
        parts.append(f"Gap-downs ({dn_b['n']}): same-bar fill {dn_b['fill_rate_same_bar']}%, "
                     f"first candle confirmed {dn_b['first_candle_confirm_rate']}%.")
    if live_gap:
        parts.append(f"⚡ LIVE {live_gap['direction']}-gap of {live_gap['gap_pct']}% "
                     f"on {live_gap['date']}.")
    return " ".join(parts) or "No significant gaps found."


# ─────────────────────────────────────────────────────────────────────────────
# CONVENIENCE WRAPPER
# ─────────────────────────────────────────────────────────────────────────────
def analyze(symbol: str, exchange: str = "NSE", asset: str = "EQ",
            timeframe: str = "daily", run_ml: bool = True,
            ml_horizon: int = 5, **kw) -> dict:
    """One-call analysis → plain dict (easy to JSON-dump or feed elsewhere)."""
    ma = MarketAnalyzer()
    return ma.analyze(symbol, exchange, asset, timeframe,
                      run_ml=run_ml, ml_horizon=ml_horizon, **kw).to_dict()


# ─────────────────────────────────────────────────────────────────────────────
# PRETTY PRINT (for CLI)
# ─────────────────────────────────────────────────────────────────────────────
def _print_report(r: AnalysisResult):
    print(f"\n{'='*70}")
    print(f"  {r.symbol}  ({r.exchange}/{r.asset}/{r.timeframe})")
    print(f"  bars={r.bars}   last={r.last_date}   close={r.last_close}")
    print(f"{'='*70}")

    print("\n── 1. RSI DIVERGENCE ──")
    print("  " + r.rsi_divergence.get("interpretation", ""))

    print("\n── 2. VOLUME-SPIKE INDECISION ──")
    if r.volume_spike.get("available", True):
        print("  " + r.volume_spike.get("interpretation", ""))
    else:
        print("  (no volume data)")

    print("\n── 3. GAP ANALYSIS ──")
    print("  " + r.gap_analysis.get("interpretation", ""))

    print("\n── 4. DEMAND / SUPPLY & LEVELS ──")
    lv = r.levels
    ns, nr = lv.get("nearest_support"), lv.get("nearest_resistance")
    print(f"  Close {lv['last_close']}   ATR {lv['atr']}")
    if ns:
        print(f"  Nearest support   : {ns['price']}  (strength {ns['strength']}, touches {ns['touches']})")
    if nr:
        print(f"  Nearest resistance: {nr['price']}  (strength {nr['strength']}, touches {nr['touches']})")
    print(f"  Upside targets   : {lv['upside_targets']}")
    print(f"  Downside targets : {lv['downside_targets']}")
    print(f"  Expected 1-bar range: {lv['expected_range_1bar']}")

    # 5. Confluence engine
    cf = r.confluence
    print(f"\n── 5. SIGNAL CONFLUENCE  ({cf.get('active_total',0)} active: "
          f"{cf.get('active_bullish',0)} bull / {cf.get('active_bearish',0)} bear) ──")
    print(f"  Empirical P(up over {cf.get('horizon_bars','?')} bars) = "
          f"{cf.get('prob_up')}  →  {cf.get('bias')}   ({cf.get('voters',0)} reliable voters)")
    if cf.get("top_bullish"):
        print("  Strongest bullish evidence (realized P-up / events):")
        for v in cf["top_bullish"][:5]:
            print(f"    + {v['name']:<26s} P(up)={int(v['p_up']*100)}%  n={v['events']}")
    if cf.get("top_bearish"):
        print("  Strongest bearish evidence (realized P-up / events):")
        for v in cf["top_bearish"][:5]:
            print(f"    - {v['name']:<26s} P(up)={int(v['p_up']*100)}%  n={v['events']}")

    # 6. ML
    if r.ml:
        print("\n── 6. ML PREDICTION (layered) ──")
        if r.ml.get("available"):
            m = r.ml
            print(f"  Horizon {m['horizon_bars']} bars  |  P(up)={m['prob_up']}  "
                  f"P(down)={m['prob_down']}  →  {m['direction']}")
            print(f"  Expected move: {m['expected_move_pct']}%   "
                  f"(holdout acc={m['holdout_accuracy']}, auc={m['holdout_auc']})")
            print(f"  Top features: {', '.join(f'{f}({w})' for f,w in m['top_features'][:5])}")
        else:
            print(f"  (skipped: {r.ml.get('reason')})")

    # 7. Final verdict
    v = r.verdict
    print(f"\n{'='*70}")
    print(f"  VERDICT:  {v.get('action')}   (confidence {v.get('confidence')})")
    print(f"  Blended P(up)={v.get('prob_up')}  P(down)={v.get('prob_down')}   [{v.get('basis')}]")
    print(f"  Evidence voters: {v.get('bullish_signals')} bullish / {v.get('bearish_signals')} bearish "
          f"(of {v.get('active_signals')} active signals)")
    if v.get("suggested_target") is not None:
        print(f"  Suggested target: {v.get('suggested_target')}   stop: {v.get('suggested_stop')}")
    print(f"{'='*70}\n")


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────
def main():
    import argparse
    # Windows consoles default to cp1252 — force UTF-8 so box/emoji chars print
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(
        description="Historical analysis & prediction over TradeStore",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples
--------
  python market_analysis.py --symbol RELIANCE
  python market_analysis.py --symbol NIFTY --asset INDEX
  python market_analysis.py --symbol NIFTY --asset FUTURES --timeframe daily
  python market_analysis.py --symbol GOLD --exchange MCX --asset FUTURES
  python market_analysis.py --symbol RELIANCE --no-ml
  python market_analysis.py --list --asset INDEX
""",
    )
    ap.add_argument("--symbol", "-s", help="Symbol, e.g. RELIANCE / NIFTY / GOLD")
    ap.add_argument("--exchange", "-e", default="NSE", choices=["NSE", "BSE", "MCX"])
    ap.add_argument("--asset", "-a", default="EQ",
                    choices=["EQ", "INDEX", "FUTURES", "OPTIONS"])
    ap.add_argument("--timeframe", "-t", default="daily", choices=["daily", "minute"])
    ap.add_argument("--years", type=int, help="Limit to most recent N years")
    ap.add_argument("--ml-horizon", type=int, default=5, help="ML forward horizon in bars")
    ap.add_argument("--no-ml", action="store_true", help="Skip the ML layer")
    ap.add_argument("--list", action="store_true", help="List available symbols and exit")
    args = ap.parse_args()

    reader = TradeStoreReader()
    if args.list:
        syms = reader.available_symbols(args.exchange, args.asset, args.timeframe)
        print(f"\n{len(syms)} symbols in {args.exchange}/{args.asset}/{args.timeframe}:")
        for i, s in enumerate(syms):
            print(f"  {s:<22s}", end="\n" if (i + 1) % 5 == 0 else "")
        print()
        return

    if not args.symbol:
        ap.error("--symbol is required (or use --list)")

    ma = MarketAnalyzer(reader)
    kw = {"years": args.years} if args.years else {}
    res = ma.analyze(args.symbol, args.exchange, args.asset, args.timeframe,
                     run_ml=not args.no_ml, ml_horizon=args.ml_horizon, **kw)
    _print_report(res)


if __name__ == "__main__":
    main()
