"""
market_backtest.py  —  Honest walk-forward validation of the ML / signal model
================================================================================

A single accuracy number from one train/test split tells you almost nothing about
live performance. This module answers the real question:

    "If I had traded this model bar-by-bar through history, only ever using data
     available at that moment, how would the equity curve actually look?"

It does WALK-FORWARD (out-of-sample) validation:
  • Train on an expanding window of the past only.
  • Predict the current bar (no future data leaks in).
  • Step forward, periodically retrain.
  • Simulate a long/flat strategy from the predictions.
  • Compare against buy-and-hold and a random baseline.

Metrics reported
----------------
  Classification : out-of-sample accuracy, AUC, n predictions
  Strategy       : total return, CAGR, annualised Sharpe, max drawdown,
                   exposure (% time in market), #trades, win rate, profit factor
  Baselines      : buy-and-hold, random entries (same exposure)

This is what tells you whether there is a real, tradeable edge — or whether the
model is just curve-fitting noise (AUC ≈ 0.50, strategy ≈ buy-and-hold or worse).

Usage
-----
    from market_backtest import walk_forward
    res = walk_forward("RELIANCE")
    print(res["summary"])

CLI
---
    python market_backtest.py --symbol RELIANCE
    python market_backtest.py --symbol NIFTY --asset INDEX --threshold 0.55
    python market_backtest.py --symbol RELIANCE --plot          # save equity-curve HTML
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from market_analysis import MarketAnalyzer

warnings.filterwarnings("ignore")


# ─────────────────────────────────────────────────────────────────────────────
# METRIC HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def _ann_factor(timeframe: str) -> float:
    return 252.0 if timeframe.lower() == "daily" else 252.0 * 375.0


def _equity_metrics(returns: pd.Series, ann: float) -> dict:
    """returns = per-bar strategy returns (already position-weighted)."""
    returns = returns.fillna(0)
    if returns.empty:
        return {}
    equity = (1 + returns).cumprod()
    total  = float(equity.iloc[-1] - 1)
    n      = len(returns)
    cagr   = float(equity.iloc[-1] ** (ann / n) - 1) if n > 0 else 0.0
    vol    = float(returns.std() * np.sqrt(ann))
    sharpe = float(returns.mean() / returns.std() * np.sqrt(ann)) if returns.std() > 0 else 0.0
    roll_max = equity.cummax()
    dd     = float((equity / roll_max - 1).min())
    return {
        "total_return_pct": round(total * 100, 1),
        "cagr_pct":         round(cagr * 100, 1),
        "ann_sharpe":       round(sharpe, 2),
        "ann_vol_pct":      round(vol * 100, 1),
        "max_drawdown_pct": round(dd * 100, 1),
        "final_equity":     round(float(equity.iloc[-1]), 3),
    }


def _trade_stats(position: pd.Series, ret_next: pd.Series) -> dict:
    """Win-rate / profit-factor based on contiguous in-market trades."""
    pos = position.fillna(0).values
    r   = ret_next.fillna(0).values
    trades, cur = [], 0.0
    in_pos = False
    for i in range(len(pos)):
        if pos[i] > 0:
            cur += r[i]
            in_pos = True
        elif in_pos:
            trades.append(cur); cur = 0.0; in_pos = False
    if in_pos:
        trades.append(cur)
    trades = np.array(trades)
    if trades.size == 0:
        return {"n_trades": 0, "win_rate": None, "profit_factor": None}
    wins = trades[trades > 0]; losses = trades[trades < 0]
    pf = (wins.sum() / abs(losses.sum())) if losses.sum() != 0 else float("inf")
    return {
        "n_trades": int(trades.size),
        "win_rate": round(float((trades > 0).mean()) * 100, 1),
        "profit_factor": round(float(pf), 2),
        "avg_trade_pct": round(float(trades.mean()) * 100, 2),
    }


# ─────────────────────────────────────────────────────────────────────────────
# WALK-FORWARD
# ─────────────────────────────────────────────────────────────────────────────
def walk_forward(symbol: str, exchange: str = "NSE", asset: str = "EQ",
                 timeframe: str = "daily", horizon: int = 5,
                 threshold: float = 0.55, train_min: int = 750,
                 retrain_every: int = 21, years: int | None = None,
                 long_short: bool = False) -> dict:
    """
    Expanding-window walk-forward backtest.

    Parameters
    ----------
    horizon       : bars ahead the model is trained to predict (label).
    threshold     : go long when predicted P(up) > threshold.
    train_min     : minimum bars before the first prediction.
    retrain_every : refit the model every N bars (speed vs freshness).
    long_short    : if True, also short when P(up) < 1-threshold.
    """
    try:
        from sklearn.ensemble import HistGradientBoostingClassifier
        from sklearn.metrics import accuracy_score, roc_auc_score
    except ImportError:
        return {"available": False, "reason": "scikit-learn not installed"}

    ma = MarketAnalyzer()
    df = ma.load(symbol, exchange, asset, timeframe,
                 **({"years": years} if years else {}))
    if len(df) < train_min + horizon + 50:
        return {"available": False,
                "reason": f"need >{train_min + horizon + 50} bars, have {len(df)}"}

    feat = ma._build_features(df)
    close = df["close"]
    # forward return label aligned to feat index
    fwd = close.shift(-horizon) / close - 1.0
    # next-bar return for strategy P&L
    ret_next = close.shift(-1) / close - 1.0

    F = feat.copy()
    F["_fwd"]      = fwd.reindex(F.index)
    F["_retnext"]  = ret_next.reindex(F.index)
    F["_date"]     = df["date"].reindex(F.index)
    F["_close"]    = close.reindex(F.index)
    F = F.dropna(subset=["_retnext"])           # keep last rows that still have a next bar
    Xcols = [c for c in F.columns if not c.startswith("_")]

    positions = np.full(len(F), 0.0)
    proba     = np.full(len(F), np.nan)
    actual_up = np.full(len(F), np.nan)

    model = None
    start = max(train_min, 0)
    # iterate by integer position within F
    for t in range(start, len(F)):
        if model is None or (t - start) % retrain_every == 0:
            # training rows: only those whose label was knowable before bar t
            tr = F.iloc[:max(0, t - horizon)]
            tr = tr.dropna(subset=["_fwd"])
            if len(tr) < 200:
                continue
            ytr = (tr["_fwd"] > 0).astype(int)
            if ytr.nunique() < 2:
                continue
            model = HistGradientBoostingClassifier(
                max_iter=150, max_depth=3, learning_rate=0.05,
                random_state=42)
            model.fit(tr[Xcols], ytr)

        if model is None:
            continue
        x = F.iloc[[t]][Xcols]
        p = float(model.predict_proba(x)[0, 1])
        proba[t] = p
        if not np.isnan(F.iloc[t]["_fwd"]):
            actual_up[t] = 1.0 if F.iloc[t]["_fwd"] > 0 else 0.0

        if p > threshold:
            positions[t] = 1.0
        elif long_short and p < (1 - threshold):
            positions[t] = -1.0
        else:
            positions[t] = 0.0

    F["proba"]    = proba
    F["position"] = positions

    # only evaluate the out-of-sample region where we actually predicted
    oos = F.iloc[start:].copy()
    valid = oos["proba"].notna()
    oos = oos[valid]
    if oos.empty:
        return {"available": False, "reason": "no out-of-sample predictions produced"}

    ann = _ann_factor(timeframe)

    # strategy returns: position today earns next-bar return
    strat_ret = (oos["position"] * oos["_retnext"]).astype(float)
    bh_ret    = oos["_retnext"].astype(float)
    rng = np.random.default_rng(42)
    exposure = float((oos["position"] != 0).mean())
    rand_pos = pd.Series(
        rng.choice([1.0, 0.0], size=len(oos),
                   p=[max(exposure, 1e-6), 1 - max(exposure, 1e-6)]),
        index=oos.index)
    rand_ret = (rand_pos * oos["_retnext"]).astype(float)

    # classification metrics where label known
    cls = oos.dropna(subset=["_fwd"])
    y_true = (cls["_fwd"] > 0).astype(int)
    y_prob = cls["proba"]
    acc = accuracy_score(y_true, (y_prob > 0.5).astype(int)) if len(cls) else float("nan")
    try:
        auc = roc_auc_score(y_true, y_prob) if y_true.nunique() > 1 else float("nan")
    except ValueError:
        auc = float("nan")
    # accuracy only on bars where the model actually took a position
    took = cls[cls["position"] != 0]
    signal_acc = (accuracy_score((took["_fwd"] > 0).astype(int),
                                 (took["proba"] > 0.5).astype(int))
                  if len(took) else float("nan"))

    strat_m = _equity_metrics(strat_ret, ann)
    bh_m    = _equity_metrics(bh_ret, ann)
    rand_m  = _equity_metrics(rand_ret, ann)
    trades  = _trade_stats(oos["position"], oos["_retnext"])

    # verdict on whether there's a real edge
    edge = _edge_verdict(auc, strat_m, bh_m, signal_acc, exposure)

    summary = _format_summary(symbol, exchange, asset, timeframe, horizon,
                              threshold, oos, acc, auc, signal_acc,
                              strat_m, bh_m, rand_m, trades, exposure, edge)

    return {
        "available": True,
        "symbol": symbol.upper(), "exchange": exchange, "asset": asset,
        "timeframe": timeframe, "horizon": horizon, "threshold": threshold,
        "oos_bars": int(len(oos)),
        "oos_start": str(oos["_date"].iloc[0])[:10],
        "oos_end": str(oos["_date"].iloc[-1])[:10],
        "classification": {
            "accuracy": round(float(acc), 3),
            "auc": round(float(auc), 3) if auc == auc else None,
            "accuracy_on_signals": round(float(signal_acc), 3) if signal_acc == signal_acc else None,
        },
        "strategy": strat_m,
        "buy_and_hold": bh_m,
        "random_baseline": rand_m,
        "trades": trades,
        "exposure_pct": round(exposure * 100, 1),
        "edge_verdict": edge,
        "summary": summary,
        "_frame": oos[["_date", "_close", "proba", "position", "_retnext"]],  # for plotting
    }


def _edge_verdict(auc, strat_m, bh_m, signal_acc, exposure) -> dict:
    """Plain-English call on whether the model shows a real, tradeable edge."""
    reasons = []
    score = 0
    if auc == auc:
        if auc >= 0.55:
            score += 2; reasons.append(f"AUC {auc:.3f} ≥ 0.55 (genuine directional edge)")
        elif auc >= 0.52:
            score += 1; reasons.append(f"AUC {auc:.3f} marginal (weak edge)")
        else:
            reasons.append(f"AUC {auc:.3f} ≈ coin-flip (no directional edge)")
    if strat_m and bh_m:
        if strat_m["ann_sharpe"] > bh_m["ann_sharpe"] and strat_m["ann_sharpe"] > 0.7:
            score += 2; reasons.append(
                f"Strategy Sharpe {strat_m['ann_sharpe']} beats buy&hold {bh_m['ann_sharpe']}")
        elif strat_m["ann_sharpe"] > bh_m["ann_sharpe"]:
            score += 1; reasons.append("Strategy Sharpe slightly beats buy&hold")
        else:
            reasons.append("Strategy does NOT beat buy&hold on risk-adjusted return")
    if signal_acc == signal_acc and signal_acc >= 0.55:
        score += 1; reasons.append(f"Signal-bar accuracy {signal_acc:.3f}")

    if score >= 4:
        rating = "TRADEABLE EDGE"
    elif score >= 2:
        rating = "WEAK / MARGINAL EDGE — paper-trade before risking capital"
    else:
        rating = "NO RELIABLE EDGE — do NOT trade this as-is"
    return {"rating": rating, "score": score, "reasons": reasons}


def _format_summary(symbol, exchange, asset, timeframe, horizon, threshold,
                    oos, acc, auc, signal_acc, strat_m, bh_m, rand_m,
                    trades, exposure, edge) -> str:
    L = []
    L.append(f"\n{'='*70}")
    L.append(f"  WALK-FORWARD BACKTEST  —  {symbol.upper()} ({exchange}/{asset}/{timeframe})")
    L.append(f"  Out-of-sample: {str(oos['_date'].iloc[0])[:10]} → "
             f"{str(oos['_date'].iloc[-1])[:10]}   ({len(oos)} bars)")
    L.append(f"  Model: predict {horizon}-bar direction, go long when P(up) > {threshold}")
    L.append(f"{'='*70}")
    L.append("\n  CLASSIFICATION (out-of-sample, no lookahead)")
    L.append(f"    Accuracy            : {acc:.3f}   (0.50 = coin-flip)")
    L.append(f"    AUC                 : {auc:.3f}" if auc == auc else "    AUC: n/a")
    if signal_acc == signal_acc:
        L.append(f"    Accuracy on signals : {signal_acc:.3f}  (only bars it traded)")
    L.append("\n  STRATEGY vs BASELINES (long/flat)")
    L.append(f"    {'':18s}{'Return%':>10s}{'CAGR%':>9s}{'Sharpe':>8s}{'MaxDD%':>9s}")
    def row(name, m):
        if not m: return f"    {name:18s}{'n/a':>10s}"
        return (f"    {name:18s}{m['total_return_pct']:>10}{m['cagr_pct']:>9}"
                f"{m['ann_sharpe']:>8}{m['max_drawdown_pct']:>9}")
    L.append(row("Model strategy", strat_m))
    L.append(row("Buy & hold", bh_m))
    L.append(row("Random (same exp)", rand_m))
    L.append(f"\n  TRADES: {trades['n_trades']}   win-rate {trades['win_rate']}%   "
             f"profit-factor {trades['profit_factor']}   exposure {exposure*100:.0f}%")
    L.append(f"\n  EDGE VERDICT: {edge['rating']}  (score {edge['score']}/5)")
    for r in edge["reasons"]:
        L.append(f"    • {r}")
    L.append(f"{'='*70}\n")
    return "\n".join(L)


# ─────────────────────────────────────────────────────────────────────────────
# EQUITY-CURVE PLOT
# ─────────────────────────────────────────────────────────────────────────────
def plot_equity(res: dict, out_path: str | None = None) -> str:
    import plotly.graph_objects as go
    f = res["_frame"].copy()
    strat = (1 + (f["position"] * f["_retnext"]).fillna(0)).cumprod()
    bh    = (1 + f["_retnext"].fillna(0)).cumprod()
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=f["_date"], y=strat, name="Model strategy",
                             line=dict(color="#2ca02c", width=2)))
    fig.add_trace(go.Scatter(x=f["_date"], y=bh, name="Buy & hold",
                             line=dict(color="#888", width=1, dash="dot")))
    fig.update_layout(
        title=f"Walk-forward equity — {res['symbol']} "
              f"({res['timeframe']})  |  {res['edge_verdict']['rating']}",
        yaxis_title="Equity (×)", template="plotly_white", height=500)
    out = out_path or f"backtest_{res['symbol']}_{res['timeframe']}.html"
    fig.write_html(out)
    return out


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────
def main():
    import argparse
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Walk-forward validation of the ML model")
    ap.add_argument("--symbol", "-s", required=True)
    ap.add_argument("--exchange", "-e", default="NSE", choices=["NSE", "BSE", "MCX"])
    ap.add_argument("--asset", "-a", default="EQ", choices=["EQ", "INDEX", "FUTURES", "OPTIONS"])
    ap.add_argument("--timeframe", "-t", default="daily", choices=["daily", "minute"])
    ap.add_argument("--horizon", type=int, default=5)
    ap.add_argument("--threshold", type=float, default=0.55)
    ap.add_argument("--train-min", type=int, default=750)
    ap.add_argument("--retrain-every", type=int, default=21)
    ap.add_argument("--years", type=int)
    ap.add_argument("--long-short", action="store_true")
    ap.add_argument("--plot", action="store_true", help="Save equity-curve HTML")
    args = ap.parse_args()

    res = walk_forward(args.symbol, args.exchange, args.asset, args.timeframe,
                       horizon=args.horizon, threshold=args.threshold,
                       train_min=args.train_min, retrain_every=args.retrain_every,
                       years=args.years, long_short=args.long_short)
    if not res.get("available"):
        print(f"\n  Backtest unavailable: {res.get('reason')}\n")
        return
    print(res["summary"])
    if args.plot:
        path = plot_equity(res)
        print(f"  Equity curve saved → {path}\n")


if __name__ == "__main__":
    main()
