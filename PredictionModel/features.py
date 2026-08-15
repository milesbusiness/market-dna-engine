# -*- coding: utf-8 -*-
"""
Feature engineering: for each trading day, build a feature row using only
information available up to the end of the opening 5-min candle (09:15-09:19),
plus prior-day / historical context. Labels are the forward return over
15min, 30min, and rest-of-session from that same signal point.
"""
import numpy as np
import pandas as pd

SESSION_START = "09:15"
SESSION_END = "15:29"
OPEN_CANDLE_MIN = 5          # first 5 one-minute bars = opening candle
SIGNAL_BAR_OFFSET = OPEN_CANDLE_MIN - 1  # index of last bar in opening candle (09:19)


def _rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def _atr(daily: pd.DataFrame, period: int = 14) -> pd.Series:
    prev_close = daily["close"].shift(1)
    tr = pd.concat([
        daily["high"] - daily["low"],
        (daily["high"] - prev_close).abs(),
        (daily["low"] - prev_close).abs(),
    ], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()


def build_daily_context(daily: pd.DataFrame) -> pd.DataFrame:
    """Daily-level indicators computed on info available as of prior close."""
    d = daily.sort_values("date").reset_index(drop=True).copy()
    d["prior_close"] = d["close"].shift(1)
    d["prior_range_pct"] = (d["high"].shift(1) - d["low"].shift(1)) / d["prior_close"] * 100
    d["prior_trend_pct"] = (d["close"].shift(1) - d["open"].shift(1)) / d["open"].shift(1) * 100
    d["gap_pct"] = (d["open"] - d["prior_close"]) / d["prior_close"] * 100
    d["rsi14"] = _rsi(d["close"]).shift(1)          # RSI as of yesterday's close
    d["atr14"] = _atr(d).shift(1)
    d["vol_avg20"] = d["volume"].shift(1).rolling(20).mean()
    d["vol_vs_avg20"] = d["volume"].shift(1) / d["vol_avg20"]
    return d


def build_opening_candle_features(minute: pd.DataFrame) -> pd.DataFrame:
    """Per-day features derived from the first 5 one-minute bars of the session."""
    m = minute.sort_values("datetime").copy()
    m["date"] = m["datetime"].dt.normalize()
    m["time"] = m["datetime"].dt.time

    rows = []
    for date, grp in m.groupby("date", sort=True):
        grp = grp.sort_values("datetime").reset_index(drop=True)
        if len(grp) < OPEN_CANDLE_MIN + 1:
            continue
        opening = grp.iloc[:OPEN_CANDLE_MIN]
        o_open = opening["open"].iloc[0]
        o_high = opening["high"].max()
        o_low = opening["low"].min()
        o_close = opening["close"].iloc[-1]
        o_vol = opening["volume"].sum()

        first1_open = grp["open"].iloc[0]
        first1_close = grp["close"].iloc[0]

        cum_vol = opening["volume"].cumsum()
        cum_typ = (opening["high"] + opening["low"] + opening["close"]) / 3
        vwap = (cum_typ * opening["volume"]).sum() / max(o_vol, 1)

        rows.append({
            "date": date,
            "first1_ret_pct": (first1_close - first1_open) / first1_open * 100,
            "open_candle_ret_pct": (o_close - o_open) / o_open * 100,
            "open_candle_range_pct": (o_high - o_low) / o_open * 100,
            "open_candle_volume": o_vol,
            "open_candle_vwap_dev_pct": (o_close - vwap) / vwap * 100,
            "signal_price": o_close,
            "signal_time": opening["datetime"].iloc[-1],
        })
    return pd.DataFrame(rows)


def build_labels(minute: pd.DataFrame, opening: pd.DataFrame) -> pd.DataFrame:
    """Forward returns from signal_price/signal_time over 15m, 30m, rest-of-session."""
    m = minute.sort_values("datetime").set_index("datetime")
    out = []
    for _, row in opening.iterrows():
        t0 = row["signal_time"]
        p0 = row["signal_price"]
        date = row["date"]

        day_bars = m[m.index.normalize() == date]
        if day_bars.empty:
            continue

        def price_at_or_after(target_time):
            sub = day_bars[day_bars.index >= target_time]
            return sub["close"].iloc[0] if not sub.empty else np.nan

        p15 = price_at_or_after(t0 + pd.Timedelta(minutes=15))
        p30 = price_at_or_after(t0 + pd.Timedelta(minutes=30))
        p_eod = day_bars["close"].iloc[-1]

        out.append({
            "date": date,
            "ret_15m_pct": (p15 - p0) / p0 * 100,
            "ret_30m_pct": (p30 - p0) / p0 * 100,
            "ret_eod_pct": (p_eod - p0) / p0 * 100,
        })
    return pd.DataFrame(out)


def build_dataset(minute: pd.DataFrame, daily: pd.DataFrame, use_zones: bool = True,
                   use_options: bool = True, use_bhav: bool = True, symbol: str = None) -> pd.DataFrame:
    ctx = build_daily_context(daily)
    opening = build_opening_candle_features(minute)
    labels = build_labels(minute, opening)

    df = opening.merge(ctx, on="date", how="left").merge(labels, on="date", how="left")
    df = df.sort_values("date").reset_index(drop=True)

    for h in ["15m", "30m", "eod"]:
        df[f"dir_{h}"] = (df[f"ret_{h}_pct"] > 0).astype(int)

    feature_cols = [
        "first1_ret_pct", "open_candle_ret_pct", "open_candle_range_pct",
        "open_candle_volume", "open_candle_vwap_dev_pct",
        "prior_range_pct", "prior_trend_pct", "gap_pct",
        "rsi14", "atr14", "vol_vs_avg20",
    ]

    if use_zones:
        from zones import build_zone_features
        zf = build_zone_features(daily, df["date"], df["signal_price"])
        df = df.merge(zf, on="date", how="left")
        feature_cols += ["dist_to_seller_pct", "seller_strength",
                          "dist_to_buyer_pct", "buyer_strength", "zone_target_bias"]

    if use_options and symbol:
        from options_features import build_options_features
        of = build_options_features(symbol, df["date"])
        df = df.merge(of, on="date", how="left")
        feature_cols += ["pcr_prev", "pcr_chg_1d_prev", "total_oi_chg_pct_prev"]

    if use_bhav and symbol:
        from bhavcopy_features import build_bhav_features, BHAV_FEATURES
        bf = build_bhav_features(symbol, df["date"])
        df = df.merge(bf, on="date", how="left")
        feature_cols += [f"bh_{c}" for c in BHAV_FEATURES]

    df.attrs["feature_cols"] = feature_cols
    return df


if __name__ == "__main__":
    from data_loader import load_continuous_minute, load_daily_from_minute

    for sym in ["NIFTY", "BANKNIFTY"]:
        minute = load_continuous_minute(sym)
        daily = load_daily_from_minute(minute)
        ds = build_dataset(minute, daily)
        print(sym, "dataset shape:", ds.shape)
        print(ds[["date"] + ds.attrs["feature_cols"] + ["ret_15m_pct", "ret_30m_pct", "ret_eod_pct"]].tail(5))
        print("NaN rows (early history, expected):", ds[ds.attrs["feature_cols"]].isna().any(axis=1).sum())
