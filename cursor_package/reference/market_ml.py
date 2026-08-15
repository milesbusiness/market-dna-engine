"""
market_ml.py  —  ML gap-fill predictor on market-structure features
====================================================================

Predicts the probability that today's gap will FILL, using the structure
features from market_intel (regime, gap size, volume, pivot distance, RSI,
divergence, weekday). Uses a proper time-series split (train on earlier years,
test on later) so the score is honest, and returns predict_proba — a probability,
not a yes/no — so you only act when confidence is high.

Run
---
    python market_ml.py NIFTY
    python market_ml.py BANKNIFTY --split-year 2022
    python market_ml.py NIFTY --today        (probability for the latest day)
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import market_intel as mi

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


FEATURES_NUM = ["gap_pct", "adx", "atr", "rel_volume", "rsi",
                "open_vs_pivot", "open_vs_pdh", "open_vs_pdl"]
FEATURES_CAT = ["regime", "vol_regime", "weekday", "gap_bucket"]


def _feature_frame(symbol: str) -> pd.DataFrame:
    feat = mi.build(symbol).dropna(subset=["prev_close", "pivot"]).copy()
    feat = feat[feat["gap_filled"].notna()].copy()
    feat["gap_filled"] = feat["gap_filled"].astype(int)
    # distance features (where did we open relative to key levels, in %)
    feat["open_vs_pivot"] = (feat["open"] / feat["pivot"] - 1) * 100
    feat["open_vs_pdh"]   = (feat["open"] / feat["pdh"] - 1) * 100
    feat["open_vs_pdl"]   = (feat["open"] / feat["pdl"] - 1) * 100
    feat["year"] = feat["date"].dt.year
    return feat


def _build_xy(feat: pd.DataFrame):
    X = feat[FEATURES_NUM].copy()
    for c in FEATURES_CAT:
        d = pd.get_dummies(feat[c], prefix=c)
        X = pd.concat([X, d], axis=1)
    X = X.replace([np.inf, -np.inf], np.nan).fillna(0)
    y = feat["gap_filled"].values
    return X, y


def train_and_eval(symbol: str, split_year: int | None = None,
                   predict_today: bool = False) -> dict:
    try:
        from xgboost import XGBClassifier
        from sklearn.metrics import accuracy_score, roc_auc_score, brier_score_loss
    except ImportError:
        return {"available": False, "reason": "xgboost/sklearn not installed"}

    feat = _feature_frame(symbol)
    if split_year is None:
        split_year = int(feat["year"].quantile(0.65))

    X, y = _build_xy(feat)
    tr = feat["year"] < split_year
    te = feat["year"] >= split_year
    if tr.sum() < 200 or te.sum() < 50:
        return {"available": False, "reason": f"not enough data (train {tr.sum()}, test {te.sum()})"}

    model = XGBClassifier(n_estimators=300, max_depth=4, learning_rate=0.03,
                          subsample=0.8, colsample_bytree=0.8,
                          eval_metric="logloss", random_state=42)
    model.fit(X[tr], y[tr])

    proba_te = model.predict_proba(X[te])[:, 1]
    acc  = accuracy_score(y[te], (proba_te > 0.5).astype(int))
    base = max(y[te].mean(), 1 - y[te].mean())   # naive "always majority" accuracy
    try:
        auc = roc_auc_score(y[te], proba_te)
    except ValueError:
        auc = float("nan")
    brier = brier_score_loss(y[te], proba_te)

    # calibration: when model says >threshold, how often did it actually fill?
    bins = [(0.0, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.01)]
    calib = []
    for lo, hi in bins:
        m = (proba_te >= lo) & (proba_te < hi)
        if m.sum() >= 10:
            calib.append({"range": f"{int(lo*100)}-{int(hi*100)}%",
                          "n": int(m.sum()),
                          "predicted": round(float(proba_te[m].mean()) * 100, 1),
                          "actual_fill": round(float(y[te][m].mean()) * 100, 1)})

    imp = sorted(zip(X.columns, model.feature_importances_),
                 key=lambda t: -t[1])[:8]

    out = {
        "available": True, "symbol": symbol.upper(), "split_year": split_year,
        "train_n": int(tr.sum()), "test_n": int(te.sum()),
        "test_accuracy": round(float(acc), 3),
        "baseline_accuracy": round(float(base), 3),
        "test_auc": round(float(auc), 3) if auc == auc else None,
        "brier_score": round(float(brier), 3),
        "calibration": calib,
        "top_features": [(f, round(float(w), 3)) for f, w in imp],
        "edge": ("REAL EDGE" if (auc == auc and auc >= 0.56 and acc > base)
                 else "MARGINAL" if (auc == auc and auc >= 0.53)
                 else "NO EDGE (≈ base rate)"),
    }

    if predict_today:
        last = feat.iloc[[-1]]
        Xl, _ = _build_xy(feat)
        p = float(model.predict_proba(Xl.iloc[[-1]])[0, 1])
        out["today"] = {
            "date": str(last["date"].iloc[0])[:10],
            "gap_pct": round(float(last["gap_pct"].iloc[0]), 2),
            "prob_gap_fill": round(p, 3),
        }
    return out


def print_ml(r: dict):
    W = 66
    if not r.get("available"):
        print(f"\n  ML unavailable: {r.get('reason')}\n"); return
    print("\n" + "=" * W)
    print(f"  ML GAP-FILL PREDICTOR  —  {r['symbol']}")
    print(f"  train < {r['split_year']} ({r['train_n']} days)   test >= {r['split_year']} ({r['test_n']} days)")
    print("=" * W)
    print(f"\n  Out-of-sample accuracy : {r['test_accuracy']*100:.1f}%   "
          f"(naive base rate {r['baseline_accuracy']*100:.1f}%)")
    print(f"  AUC                    : {r['test_auc']}   (0.50 = no skill)")
    print(f"  Brier score            : {r['brier_score']}   (lower = better calibrated)")
    print(f"  >>> {r['edge']}")
    if r.get("calibration"):
        print(f"\n  CALIBRATION — when the model predicts X%, does it really fill X%?")
        print(f"   {'predicted':>12}{'actual':>10}{'days':>8}")
        for c in r["calibration"]:
            print(f"   {c['predicted']:>11}%{c['actual_fill']:>9}%{c['n']:>8}")
    print(f"\n  TOP FEATURES (what drives the prediction):")
    for f, w in r["top_features"]:
        print(f"   - {f:<24} {w}")
    if r.get("today"):
        t = r["today"]
        print(f"\n  TODAY ({t['date']}): gap {t['gap_pct']}%  ->  "
              f"{int(t['prob_gap_fill']*100)}% chance it fills")
    print("=" * W + "\n")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="ML gap-fill probability predictor")
    ap.add_argument("symbol")
    ap.add_argument("--split-year", type=int)
    ap.add_argument("--today", action="store_true", help="Also predict the latest day")
    args = ap.parse_args()
    print_ml(train_and_eval(args.symbol, args.split_year, args.today))
