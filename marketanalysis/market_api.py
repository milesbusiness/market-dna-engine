r"""
market_api.py  —  REST API for the market-intelligence engine
==============================================================

Serves the morning report, walk-forward validation, and ML gap-fill probability
as JSON so a frontend or trader (or another script) can consume them.

Run
---
    cd F:\Trade\marketanalysis
    python market_api.py
    # then open / call:
    #   http://localhost:8060/predict?symbol=NIFTY
    #   http://localhost:8060/report?symbol=BANKNIFTY
    #   http://localhost:8060/validate?symbol=NIFTY
    #   http://localhost:8060/docs        (interactive Swagger UI)

Example /predict response
-------------------------
    {
      "symbol": "NIFTY", "date": "2026-06-05",
      "gap_pct": 0.27, "regime": "TRANSITION",
      "prob_gap_fill": 0.81,
      "recommended_action": "fade the gap (short toward prev close)",
      ...
    }
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse, HTMLResponse


def _clean(o):
    """Recursively convert numpy types / NaN to JSON-native Python."""
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if math.isnan(f) else f
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return _clean(o.tolist())
    return o

sys.path.insert(0, str(Path(__file__).parent))
import market_intel as mi
import market_validate as mv
import market_ml as ml

app = FastAPI(title="Market Intelligence API", version="1.0")

_HTML = Path(__file__).parent / "static" / "intel.html"
_ML_CACHE: dict = {}     # symbol -> trained-model result (so we train once)


def _ml_for(symbol: str) -> dict:
    key = symbol.upper()
    if key not in _ML_CACHE:
        _ML_CACHE[key] = ml.train_and_eval(key, predict_today=True)
    return _ML_CACHE[key]


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return _HTML.read_text(encoding="utf-8")


@app.get("/tables")
def tables(symbol: str = Query("NIFTY")):
    """Gap-fill rate per gap bucket (across all regimes) for the chart."""
    try:
        feat = mi.build(symbol).dropna(subset=["prev_close"])
        feat = feat[feat["gap_filled"].notna()].copy()
        feat["gap_filled"] = feat["gap_filled"].astype(bool)
        g = feat.groupby("gap_bucket")["gap_filled"].agg(["size", "mean"]).reset_index()
        g["fill_pct"] = (g["mean"] * 100).round(1)
        order = ["LARGE_DOWN", "MEDIUM_DOWN", "SMALL_DOWN",
                 "SMALL_UP", "MEDIUM_UP", "LARGE_UP"]
        g["o"] = g["gap_bucket"].apply(lambda b: order.index(b) if b in order else 99)
        g = g.sort_values("o")
        return [{"gap_bucket": r["gap_bucket"], "size": int(r["size"]),
                 "fill_pct": float(r["fill_pct"])} for _, r in g.iterrows()]
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=400)


@app.get("/report")
def report(symbol: str = Query("NIFTY"), date: str | None = None):
    try:
        return _clean(mi.morning_report(symbol, date))
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=400)


@app.get("/validate")
def validate(symbol: str = Query("NIFTY")):
    try:
        r = mv.validate(symbol)
        r["gap"] = r["gap"].to_dict(orient="records")
        r["year_by_year"] = r["year_by_year"].to_dict(orient="records")
        return _clean(r)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=400)


@app.get("/predict")
def predict(symbol: str = Query("NIFTY")):
    """Morning report + ML gap-fill probability + a recommended action."""
    try:
        rep = mi.morning_report(symbol)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=400)

    mlres = _ml_for(symbol)
    prob = None
    if mlres.get("available") and mlres.get("today"):
        prob = mlres["today"]["prob_gap_fill"]

    # decide a plain action
    gap = rep["gap_pct"]
    action = "no clear edge — wait"
    if prob is not None and abs(gap) >= 0.15:
        if prob >= 0.65:
            tgt = rep["prev_close"]
            if gap > 0:
                action = f"fade the gap: short toward {tgt}, stop above R1 {rep['r1']}"
            else:
                action = f"fade the gap: long toward {tgt}, stop below S1 {rep['s1']}"
        elif prob <= 0.35:
            action = ("gap likely to RUN, not fill — trade with the gap direction, "
                      "not against it")
        else:
            action = "mixed — no high-confidence gap trade"

    return _clean({
        "symbol": rep["symbol"], "date": rep["date"],
        "open": rep["open"], "prev_close": rep["prev_close"],
        "gap_pct": rep["gap_pct"], "gap_bucket": rep["gap_bucket"],
        "regime": rep["regime"], "adx": rep["adx"], "vol_regime": rep["vol_regime"],
        "rel_volume": rep.get("rel_volume"), "rsi": rep.get("rsi"),
        "divergence": rep.get("divergence"),
        "pivot": rep["pivot"], "r1": rep["r1"], "r2": rep["r2"],
        "s1": rep["s1"], "s2": rep["s2"], "pdh": rep["pdh"], "pdl": rep["pdl"],
        "prob_gap_fill_historical": (rep["gap_fill_prob"] / 100
                                     if rep["gap_fill_prob"] is not None else None),
        "prob_gap_fill_ml": prob,
        "ml_test_auc": mlres.get("test_auc"),
        "recommended_action": action,
    })


if __name__ == "__main__":
    import uvicorn
    print("\n" + "=" * 56)
    print("  Market Intelligence API")
    print("  http://localhost:8060/predict?symbol=NIFTY")
    print("  http://localhost:8060/docs   (interactive)")
    print("=" * 56 + "\n")
    uvicorn.run(app, host="0.0.0.0", port=8060, log_level="warning")
