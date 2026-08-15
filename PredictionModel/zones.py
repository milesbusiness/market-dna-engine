# -*- coding: utf-8 -*-
"""
Buyer zones (support / demand) and seller zones (resistance / supply),
built from historical swing highs/lows on the daily chart.

A "swing high" is a local peak — a day whose high is higher than the
`window` days before and after it. Sellers have shown up there before
(price got rejected down), so it's a candidate resistance/seller zone.
A "swing low" is the mirror: a local trough where buyers showed up.

Nearby swing points get clustered into "zones" — a zone with more touches
is considered stronger (more sellers/buyers have defended it historically).

CRITICAL: a swing point is only "confirmed" `window` days after it happens
(you need the following days' data to know it was a peak/trough). For each
day we predict, zones are built ONLY from swing points confirmed strictly
before that day — no lookahead.
"""
import numpy as np
import pandas as pd

SWING_WINDOW = 3       # days each side to confirm a swing high/low
CLUSTER_TOL_PCT = 0.4  # merge swing points within this % of each other into one zone


def find_swing_points(daily: pd.DataFrame, window: int = SWING_WINDOW) -> pd.DataFrame:
    """Returns all swing highs/lows with the date they occurred AND the date
    they became confirmed (occurred_date + window trading days)."""
    d = daily.sort_values("date").reset_index(drop=True)
    highs, lows = d["high"].values, d["low"].values
    dates = d["date"].values
    n = len(d)

    points = []
    for i in range(window, n - window):
        seg_h = highs[i - window:i + window + 1]
        seg_l = lows[i - window:i + window + 1]
        if highs[i] == seg_h.max() and np.argmax(seg_h) == window:
            points.append({"kind": "seller", "price": highs[i],
                            "occurred_date": dates[i], "confirmed_date": dates[i + window]})
        if lows[i] == seg_l.min() and np.argmin(seg_l) == window:
            points.append({"kind": "buyer", "price": lows[i],
                            "occurred_date": dates[i], "confirmed_date": dates[i + window]})
    return pd.DataFrame(points)


def _cluster_levels(prices: np.ndarray, tol_pct: float = CLUSTER_TOL_PCT) -> list:
    """Greedy 1D clustering of price levels into zones; returns [(zone_price, strength), ...]."""
    if len(prices) == 0:
        return []
    order = np.sort(prices)
    zones = []
    cluster = [order[0]]
    for p in order[1:]:
        if (p - cluster[-1]) / cluster[-1] * 100 <= tol_pct:
            cluster.append(p)
        else:
            zones.append((float(np.mean(cluster)), len(cluster)))
            cluster = [p]
    zones.append((float(np.mean(cluster)), len(cluster)))
    return zones


def nearest_zone_features(current_price: float, zones: list, kind: str) -> dict:
    """For a given current price, find the nearest zone (above for sellers,
    below for buyers) and return distance % + strength. Empty -> NaN."""
    if not zones:
        return {f"dist_to_{kind}_pct": np.nan, f"{kind}_strength": np.nan}
    if kind == "seller":
        candidates = [(p, s) for p, s in zones if p >= current_price]
        if not candidates:
            return {f"dist_to_{kind}_pct": np.nan, f"{kind}_strength": np.nan}
        price, strength = min(candidates, key=lambda x: x[0])
        dist = (price - current_price) / current_price * 100
    else:
        candidates = [(p, s) for p, s in zones if p <= current_price]
        if not candidates:
            return {f"dist_to_{kind}_pct": np.nan, f"{kind}_strength": np.nan}
        price, strength = max(candidates, key=lambda x: x[0])
        dist = (current_price - price) / current_price * 100
    return {f"dist_to_{kind}_pct": dist, f"{kind}_strength": strength}


def build_zone_features(daily: pd.DataFrame, signal_dates: pd.Series, signal_prices: pd.Series) -> pd.DataFrame:
    """For each (date, price) pair — the day being predicted and its opening-candle
    price — compute distance to nearest historical buyer/seller zone, using only
    swing points confirmed before that date."""
    swings = find_swing_points(daily)
    rows = []
    for date, price in zip(signal_dates, signal_prices):
        confirmed = swings[swings["confirmed_date"] < date]
        seller_zones = _cluster_levels(confirmed.loc[confirmed["kind"] == "seller", "price"].values)
        buyer_zones = _cluster_levels(confirmed.loc[confirmed["kind"] == "buyer", "price"].values)

        row = {"date": date}
        row.update(nearest_zone_features(price, seller_zones, "seller"))
        row.update(nearest_zone_features(price, buyer_zones, "buyer"))

        # target bias: which zone is closer (positive = seller/resistance closer -> downside target nearer)
        ds, db = row["dist_to_seller_pct"], row["dist_to_buyer_pct"]
        row["zone_target_bias"] = (db - ds) if (pd.notna(ds) and pd.notna(db)) else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    from data_loader import load_continuous_minute, load_daily_from_minute

    minute = load_continuous_minute("NIFTY")
    daily = load_daily_from_minute(minute)
    swings = find_swing_points(daily)
    print("Swing points found:", len(swings), swings["kind"].value_counts().to_dict())
    zf = build_zone_features(daily, daily["date"].iloc[100:105], daily["close"].iloc[100:105])
    print(zf)
