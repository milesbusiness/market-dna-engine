"""
market_viz.py  —  Visual report for a single symbol's analysis
================================================================

Produces a self-contained interactive HTML chart (plotly) that shows everything
market_analysis.py computed, in one picture:

  • Candlestick price with EMA20/50/200 and Bollinger Bands
  • Demand / supply zones drawn as horizontal lines
  • ATR-based upside / downside target bands
  • Markers where the most recent bullish / bearish signals fired
  • Volume sub-panel (coloured by up/down bar)
  • RSI sub-panel with 30/70 guides
  • MACD sub-panel
  • A verdict box: blended P(up), action, active-signal tally

Usage
-----
    from market_viz import visualize
    path = visualize("RELIANCE")              # opens nothing, returns HTML path
    path = visualize("NIFTY", asset="INDEX", show=True)   # also opens in browser

CLI
---
    python market_viz.py --symbol RELIANCE
    python market_viz.py --symbol NIFTY --asset INDEX --bars 250 --show
"""

from __future__ import annotations

import sys
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from market_analysis import MarketAnalyzer, compute_signals, SIGNAL_DEFS


def visualize(symbol: str, exchange: str = "NSE", asset: str = "EQ",
              timeframe: str = "daily", bars: int = 250,
              ml_horizon: int = 5, out_path: str | None = None,
              show: bool = False) -> str:
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    ma  = MarketAnalyzer()
    full = ma.load(symbol, exchange, asset, timeframe)
    res = ma.analyze(symbol, exchange, asset, timeframe, ml_horizon=ml_horizon)

    df = full.tail(bars).copy()
    x = df["date"]

    fig = make_subplots(
        rows=4, cols=1, shared_xaxes=True,
        row_heights=[0.55, 0.15, 0.15, 0.15], vertical_spacing=0.02,
        subplot_titles=("Price + EMA + Bollinger + Demand/Supply",
                        "Volume", "RSI (14)", "MACD"))

    # ── price ──
    fig.add_trace(go.Candlestick(
        x=x, open=df["open"], high=df["high"], low=df["low"], close=df["close"],
        name="price", increasing_line_color="#26a69a", decreasing_line_color="#ef5350"),
        row=1, col=1)
    for ema, color in (("ema20", "#1f77b4"), ("ema50", "#ff7f0e"), ("ema200", "#9467bd")):
        if ema in df.columns:
            fig.add_trace(go.Scatter(x=x, y=df[ema], name=ema.upper(),
                                     line=dict(width=1, color=color)), row=1, col=1)
    if "bb_up" in df.columns:
        fig.add_trace(go.Scatter(x=x, y=df["bb_up"], name="BB up",
                                 line=dict(width=0.7, color="#bbb", dash="dot"),
                                 showlegend=False), row=1, col=1)
        fig.add_trace(go.Scatter(x=x, y=df["bb_low"], name="BB low",
                                 line=dict(width=0.7, color="#bbb", dash="dot"),
                                 fill="tonexty", fillcolor="rgba(150,150,150,0.07)",
                                 showlegend=False), row=1, col=1)

    # ── demand / supply zones ──
    zones = res.levels.get("zones", {})
    for s in zones.get("supports", [])[:5]:
        fig.add_hline(y=s["price"], line=dict(color="rgba(38,166,154,0.5)", width=1),
                      annotation_text=f"S {s['price']}", annotation_position="right", row=1, col=1)
    for s in zones.get("resistances", [])[:5]:
        fig.add_hline(y=s["price"], line=dict(color="rgba(239,83,80,0.5)", width=1),
                      annotation_text=f"R {s['price']}", annotation_position="right", row=1, col=1)

    # ── ATR target bands ──
    lv = res.levels
    for t in lv.get("upside_targets", []):
        fig.add_hline(y=t, line=dict(color="rgba(38,166,154,0.25)", width=0.8, dash="dash"), row=1, col=1)
    for t in lv.get("downside_targets", []):
        fig.add_hline(y=t, line=dict(color="rgba(239,83,80,0.25)", width=0.8, dash="dash"), row=1, col=1)

    # ── recent signal markers ──
    _add_signal_markers(fig, df, x)

    # ── volume ──
    if "volume" in df.columns and df["volume"].notna().any():
        colors = ["#26a69a" if c >= o else "#ef5350"
                  for c, o in zip(df["close"], df["open"])]
        fig.add_trace(go.Bar(x=x, y=df["volume"], marker_color=colors,
                             name="volume", showlegend=False), row=2, col=1)

    # ── RSI ──
    fig.add_trace(go.Scatter(x=x, y=df["rsi"], name="RSI",
                             line=dict(color="#7e57c2", width=1)), row=3, col=1)
    fig.add_hline(y=70, line=dict(color="#ef5350", width=0.6, dash="dot"), row=3, col=1)
    fig.add_hline(y=30, line=dict(color="#26a69a", width=0.6, dash="dot"), row=3, col=1)

    # ── MACD ──
    fig.add_trace(go.Scatter(x=x, y=df["macd"], name="MACD",
                             line=dict(color="#1f77b4", width=1)), row=4, col=1)
    fig.add_trace(go.Scatter(x=x, y=df["macd_sig"], name="signal",
                             line=dict(color="#ff7f0e", width=1)), row=4, col=1)
    hist_colors = ["#26a69a" if v >= 0 else "#ef5350" for v in df["macd_hist"]]
    fig.add_trace(go.Bar(x=x, y=df["macd_hist"], marker_color=hist_colors,
                         name="hist", showlegend=False), row=4, col=1)

    # ── verdict box ──
    v, cf = res.verdict, res.confluence
    color = {"LONG": "#26a69a", "SHORT": "#ef5350", "NEUTRAL": "#888"}.get(v["action"], "#888")
    ml = res.ml
    ml_txt = (f"ML P(up)={ml.get('prob_up')} (acc={ml.get('holdout_accuracy')}, "
              f"auc={ml.get('holdout_auc')})" if ml.get("available") else "ML: n/a")
    box = (f"<b>{res.symbol}</b>  {res.last_date[:10]}  close {res.last_close}<br>"
           f"<b style='color:{color}'>VERDICT: {v['action']} ({v['confidence']})</b><br>"
           f"Blended P(up)={v['prob_up']}  |  Confluence P(up)={cf['prob_up']} ({cf['bias']})<br>"
           f"Active signals: {cf['active_total']}  →  {v['bullish_signals']} bull / {v['bearish_signals']} bear evidence<br>"
           f"{ml_txt}")
    fig.add_annotation(text=box, xref="paper", yref="paper", x=0.005, y=0.995,
                       showarrow=False, align="left", bgcolor="rgba(255,255,255,0.85)",
                       bordercolor=color, borderwidth=2, font=dict(size=11))

    fig.update_layout(
        title=f"{res.symbol}  ({exchange}/{asset}/{timeframe})  —  market_analysis report",
        template="plotly_white", height=900, xaxis_rangeslider_visible=False,
        legend=dict(orientation="h", y=1.02, x=0.5, xanchor="center"),
        margin=dict(t=80, l=50, r=80, b=40))

    out = out_path or f"analysis_{res.symbol}_{timeframe}.html"
    fig.write_html(out)
    if show:
        webbrowser.open("file://" + str(Path(out).resolve()))
    return out


def _add_signal_markers(fig, df, x):
    """Mark on the price chart where bullish/bearish signals fired (last `bars`)."""
    import plotly.graph_objects as go
    bull_x, bull_y, bull_t = [], [], []
    bear_x, bear_y, bear_t = [], [], []
    for name, cat, direction, fn in SIGNAL_DEFS:
        try:
            mask = fn(df).fillna(False)
        except Exception:
            continue
        for i in df.index[mask.values]:
            if direction == "bull":
                bull_x.append(df.loc[i, "date"]); bull_y.append(df.loc[i, "low"] * 0.995)
                bull_t.append(name)
            else:
                bear_x.append(df.loc[i, "date"]); bear_y.append(df.loc[i, "high"] * 1.005)
                bear_t.append(name)
    if bull_x:
        fig.add_trace(go.Scatter(x=bull_x, y=bull_y, mode="markers", name="bull signal",
                                 marker=dict(symbol="triangle-up", color="#26a69a", size=7),
                                 text=bull_t, hoverinfo="text"), row=1, col=1)
    if bear_x:
        fig.add_trace(go.Scatter(x=bear_x, y=bear_y, mode="markers", name="bear signal",
                                 marker=dict(symbol="triangle-down", color="#ef5350", size=7),
                                 text=bear_t, hoverinfo="text"), row=1, col=1)


def main():
    import argparse
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Visual analysis report (HTML) for one symbol")
    ap.add_argument("--symbol", "-s", required=True)
    ap.add_argument("--exchange", "-e", default="NSE", choices=["NSE", "BSE", "MCX"])
    ap.add_argument("--asset", "-a", default="EQ", choices=["EQ", "INDEX", "FUTURES", "OPTIONS"])
    ap.add_argument("--timeframe", "-t", default="daily", choices=["daily", "minute"])
    ap.add_argument("--bars", type=int, default=250, help="How many recent bars to draw")
    ap.add_argument("--show", action="store_true", help="Open in browser after saving")
    args = ap.parse_args()
    path = visualize(args.symbol, args.exchange, args.asset, args.timeframe,
                     bars=args.bars, show=args.show)
    print(f"\n  Visual report saved → {path}\n  Open it in any browser.\n")


if __name__ == "__main__":
    main()
