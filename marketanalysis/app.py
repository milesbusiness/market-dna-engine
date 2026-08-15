r"""
app.py  —  Market Analysis dashboard (Flask web UI)
====================================================

A local web app to:
  • Pick any symbol / asset / timeframe
  • See the full analysis: verdict, 57-signal confluence, RSI divergence,
    volume-spike, gaps, demand/supply levels, ML probability
  • Read a plain-English narrative of "what the analysis says"
  • See an interactive price chart (candles + EMA + Bollinger + S/D zones +
    signal markers + trade entry/exit markers)
  • Run a rule-based strategy and see EVERY trade (entry/stop/target/exit/PnL)
    plus the equity curve and an honest edge assessment

Run
---
    cd F:\Trade\marketanalysis
    python app.py
    # open http://localhost:8050
"""

from __future__ import annotations

import os
import sys
import traceback

import numpy as np
import pandas as pd
from flask import Flask, jsonify, request, send_from_directory
from flask.json.provider import DefaultJSONProvider

sys.path.insert(0, os.path.dirname(__file__))
from market_analysis import MarketAnalyzer, TradeStoreReader, compute_signals, SIGNAL_DEFS
import market_trades as mt


# ── numpy/pandas-safe JSON ──────────────────────────────────────────────────
class SafeProvider(DefaultJSONProvider):
    def default(self, obj):
        if isinstance(obj, np.integer):   return int(obj)
        if isinstance(obj, np.floating):  return None if np.isnan(obj) else float(obj)
        if isinstance(obj, np.ndarray):   return obj.tolist()
        if isinstance(obj, np.bool_):     return bool(obj)
        if isinstance(obj, (pd.Timestamp,)): return str(obj)
        if obj is pd.NaT:                 return None
        return super().default(obj)


_STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
app = Flask(__name__, static_folder=_STATIC)
app.json_provider_class = SafeProvider
app.json = SafeProvider(app)

_reader = TradeStoreReader()
_ma = MarketAnalyzer(_reader)
_sym_cache: dict[str, list] = {}


# ── helpers ─────────────────────────────────────────────────────────────────
def _symbols(asset: str, timeframe: str) -> list[str]:
    key = f"{asset}/{timeframe}"
    if key not in _sym_cache:
        _sym_cache[key] = _reader.available_symbols("NSE", asset, timeframe)
    return _sym_cache[key]


def _chart_payload(df: pd.DataFrame, bars: int) -> dict:
    d = df.tail(bars).copy()
    dates = d["date"].astype(str).tolist()

    def col(name):
        return [None if pd.isna(v) else round(float(v), 2) for v in d[name]] \
            if name in d.columns else []

    # Only mark DISCRETE EVENT signals on the chart (crosses, candles, breakouts,
    # oversold/overbought extremes) — not persistent "state" regimes that fire
    # on nearly every bar. Keeps the chart readable and actionable.
    _EVENT_KW = ("cross", "flip", "engulf", "harami", "hammer", "star",
                 "pin", "soldiers", "crows", "squeeze", "turn")
    bull_map: dict = {}
    bear_map: dict = {}
    for name, cat, direction, fn in SIGNAL_DEFS:
        if not any(k in name.lower() for k in _EVENT_KW):
            continue
        try:
            mask = fn(df).fillna(False)
        except Exception:
            continue
        vis = mask.tail(bars)
        for idx in d.index[vis.values]:
            row = d.loc[idx]
            dt = str(row["date"])
            tgt = bull_map if direction == "bull" else bear_map
            if dt not in tgt:
                price = row["low"] * 0.997 if direction == "bull" else row["high"] * 1.003
                tgt[dt] = {"date": dt, "price": round(float(price), 2), "names": []}
            tgt[dt]["names"].append(name)
    # require >=2 coinciding events for a marker — highlights confluence, not noise
    bull = [{"date": v["date"], "price": v["price"], "count": len(v["names"]),
             "name": " + ".join(v["names"])} for v in bull_map.values() if len(v["names"]) >= 2]
    bear = [{"date": v["date"], "price": v["price"], "count": len(v["names"]),
             "name": " + ".join(v["names"])} for v in bear_map.values() if len(v["names"]) >= 2]

    return {
        "dates": dates,
        "open": col("open"), "high": col("high"), "low": col("low"),
        "close": col("close"), "volume": col("volume"),
        "ema20": col("ema20"), "ema50": col("ema50"), "ema200": col("ema200"),
        "bb_up": col("bb_up"), "bb_low": col("bb_low"),
        "rsi": col("rsi"), "macd": col("macd"), "macd_sig": col("macd_sig"),
        "macd_hist": col("macd_hist"),
        "bull_signals": bull, "bear_signals": bear,
    }


def _narrative(res, df) -> str:
    """Plain-English read of what the analysis is saying."""
    v, cf, lv = res.verdict, res.confluence, res.levels
    last = df.iloc[-1]
    parts = []

    # trend context
    trend = []
    if last["close"] > last.get("ema200", last["close"]):
        trend.append("above its 200-EMA (longer-term uptrend)")
    else:
        trend.append("below its 200-EMA (longer-term downtrend)")
    if not pd.isna(last.get("adx", np.nan)):
        if last["adx"] > 25:
            trend.append(f"with a strong trend (ADX {last['adx']:.0f})")
        else:
            trend.append(f"in a weak/rangebound trend (ADX {last['adx']:.0f})")
    parts.append(f"{res.symbol} is trading at {res.last_close}, " + ", ".join(trend) + ".")

    # momentum
    rsi_v = last.get("rsi", np.nan)
    if not pd.isna(rsi_v):
        if rsi_v < 30:
            parts.append(f"RSI is {rsi_v:.0f} — oversold, which often precedes a bounce.")
        elif rsi_v > 70:
            parts.append(f"RSI is {rsi_v:.0f} — overbought, watch for a pullback.")
        else:
            parts.append(f"RSI is neutral at {rsi_v:.0f}.")

    # confluence
    parts.append(
        f"Of {cf['active_total']} signals firing now, the historical evidence leans "
        f"{cf['voters_bullish']} bullish vs {cf['voters_bearish']} bearish, giving an "
        f"empirical P(up over {cf['horizon_bars']} bars) of {int(cf['prob_up']*100)}% "
        f"({cf['bias'].lower()}).")
    if cf.get("top_bullish"):
        names = ", ".join(x["name"] for x in cf["top_bullish"][:3])
        parts.append(f"Strongest bullish evidence: {names}.")
    if cf.get("top_bearish"):
        names = ", ".join(x["name"] for x in cf["top_bearish"][:3])
        parts.append(f"Strongest bearish evidence: {names}.")

    # ML
    if res.ml.get("available"):
        ml = res.ml
        parts.append(
            f"The ML model puts P(up) at {int(ml['prob_up']*100)}% (holdout AUC "
            f"{ml['holdout_auc']}). Note: AUC near 0.50 means the model has little "
            f"real directional edge — treat ML as a weak tiebreaker, not gospel.")

    # levels
    ns, nr = lv.get("nearest_support"), lv.get("nearest_resistance")
    lvl = []
    if ns: lvl.append(f"nearest support {ns['price']}")
    if nr: lvl.append(f"nearest resistance {nr['price']}")
    if lvl:
        parts.append("Key levels: " + ", ".join(lvl) +
                     f". ATR-based 1-bar range ≈ {lv['expected_range_1bar']}.")

    # verdict
    parts.append(
        f"BOTTOM LINE: blended call is {v['action']} ({v['confidence']} confidence), "
        f"P(up)={int(v['prob_up']*100)}%. "
        + ("Setup favours longs toward " + str(v["suggested_target"]) +
           ", invalidated below " + str(v["suggested_stop"]) + "."
           if v["action"] == "LONG" and v.get("suggested_target") else
           "Setup favours shorts toward " + str(v["suggested_target"]) +
           ", invalidated above " + str(v["suggested_stop"]) + "."
           if v["action"] == "SHORT" and v.get("suggested_target") else
           "No strong directional edge right now — stand aside or wait for a cleaner setup."))
    return " ".join(parts)


def _trades_narrative(summary: dict, entry: str, symbol: str) -> str:
    if summary.get("n_trades", 0) == 0:
        return f"The '{entry}' signal produced no trades on {symbol} in this period."
    s = summary
    verdict = {
        "POSITIVE expectancy": "This setup shows a genuine positive edge historically",
        "BREAK-EVEN": "This setup is essentially break-even — no reliable edge",
        "NEGATIVE expectancy": "This setup LOST money historically — do not trade it as-is",
    }.get(s["edge"], s["edge"])
    return (
        f"Over {s['n_trades']} trades, '{entry}' on {symbol} won {s['win_rate']}% of the "
        f"time. Average winner +{s['avg_win_pct']}% vs average loser {s['avg_loss_pct']}%, "
        f"for an expectancy of {s['expectancy_pct']}% per trade ({s['avg_R']}R). "
        f"Profit factor {s['profit_factor']}, total {s['total_return_pct']}% compounded, "
        f"worst drawdown {s['max_drawdown_pct']}%, up to {s['max_consec_losses']} losses in "
        f"a row. {verdict}. Win rate under 50% is fine when winners are far bigger than "
        f"losers — what matters is the positive expectancy and profit factor above 1.")


# ── routes ──────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return send_from_directory(_STATIC, "index.html")


@app.route("/api/symbols")
def api_symbols():
    asset = request.args.get("asset", "EQ")
    tf    = request.args.get("timeframe", "daily")
    q     = request.args.get("q", "").upper().strip()
    syms  = _symbols(asset, tf)
    if q:
        syms = [s for s in syms if q in s.upper()]
    return jsonify(syms[:500])


@app.route("/api/entries")
def api_entries():
    return jsonify([{"name": n, "direction": d, "category": c}
                    for n, c, d, _ in SIGNAL_DEFS])


@app.route("/api/analyze", methods=["POST"])
def api_analyze():
    b = request.json or {}
    symbol = b.get("symbol", "RELIANCE")
    exch   = b.get("exchange", "NSE")
    asset  = b.get("asset", "EQ")
    tf     = b.get("timeframe", "daily")
    bars   = int(b.get("chart_bars", 300))
    run_ml = bool(b.get("run_ml", True))
    try:
        df  = _ma.load(symbol, exch, asset, tf)
        res = _ma.analyze(symbol, exch, asset, tf, run_ml=run_ml)
        out = res.to_dict()
        out["chart"] = _chart_payload(df, bars)
        out["narrative"] = _narrative(res, df)
        return jsonify(out)
    except Exception as e:
        return jsonify({"error": str(e), "trace": traceback.format_exc()}), 500


@app.route("/api/trades", methods=["POST"])
def api_trades():
    b = request.json or {}
    symbol = b.get("symbol", "RELIANCE")
    exch   = b.get("exchange", "NSE")
    asset  = b.get("asset", "EQ")
    tf     = b.get("timeframe", "daily")
    entry  = b.get("entry", "rsi oversold")
    rr     = float(b.get("rr", 2.0))
    atr    = float(b.get("atr", 1.5))
    tstop  = int(b.get("time_stop", 15))
    direction = b.get("direction") or None
    try:
        res = mt.run_strategy(symbol, exch, asset, tf, entry=entry,
                              direction=direction, atr_mult=atr, rr=rr,
                              time_stop=tstop)
        if not res.get("available"):
            return jsonify({"error": res.get("reason", "unavailable")}), 400
        log = res["log"]
        summary = res["summary"]
        # equity curve
        equity, eq_dates = [], []
        if not log.empty:
            eq = (1 + log["pnl_pct"] / 100).cumprod()
            equity   = [round(float(x), 4) for x in eq]
            eq_dates = log["exit_date"].tolist()
        return jsonify({
            "entry": res["entry"],
            "summary": summary,
            "trades": log.to_dict(orient="records") if not log.empty else [],
            "equity": equity, "equity_dates": eq_dates,
            "narrative": _trades_narrative(summary, res["entry"], symbol.upper()),
        })
    except Exception as e:
        return jsonify({"error": str(e), "trace": traceback.format_exc()}), 500


if __name__ == "__main__":
    import threading, webbrowser
    URL = "http://localhost:8050"
    print("\n" + "=" * 60)
    print("  Market Analysis Dashboard")
    print(f"  Open in your browser:  {URL}")
    print("  (do NOT open the .html file directly)")
    print("=" * 60 + "\n")
    # auto-open the correct URL in the default browser shortly after boot
    threading.Timer(1.5, lambda: webbrowser.open(URL)).start()
    app.run(host="0.0.0.0", port=8050, debug=False, threaded=True)
