"""
simple.py  —  Plain-English stock analysis. One command, readable answer.

Run:
    python simple.py RELIANCE
    python simple.py NIFTY
    python simple.py TCS

That's it. It prints what to do, why, and the levels — in plain words.
"""

from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from market_analysis import MarketAnalyzer

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def money(x):
    return f"{x:,.2f}" if x is not None else "—"


def analyze(symbol: str, asset: str = "EQ"):
    ma = MarketAnalyzer()
    # auto-detect index names
    if symbol.upper() in ("NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY"):
        asset = "INDEX"
        tf = "minute"
    else:
        tf = "daily"

    try:
        df = ma.load(symbol, "NSE", asset, tf)
    except Exception:
        # fall back to daily equity
        df = ma.load(symbol, "NSE", "EQ", "daily")
        asset, tf = "EQ", "daily"

    res = ma.analyze(symbol, "NSE", asset, tf, run_ml=False)
    last = df.iloc[-1]
    v, cf, lv = res.verdict, res.confluence, res.levels

    # translate to plain words
    action = {"LONG": "BUY", "SHORT": "SELL / AVOID", "NEUTRAL": "WAIT"}[v["action"]]
    pct_up = int(v["prob_up"] * 100)

    # trend in plain words
    if last["close"] > last.get("ema200", last["close"]):
        trend = "UP (price is above its long-term average)"
    else:
        trend = "DOWN (price is below its long-term average)"

    # momentum in plain words
    rsi = last.get("rsi", 50)
    if rsi < 30:
        mom = f"oversold (RSI {rsi:.0f}) — often bounces from here"
    elif rsi > 70:
        mom = f"overbought (RSI {rsi:.0f}) — may pull back"
    else:
        mom = f"neutral (RSI {rsi:.0f})"

    ns = lv.get("nearest_support")
    nr = lv.get("nearest_resistance")
    sup = ns["price"] if ns else None
    res_ = nr["price"] if nr else None
    target = lv["upside_targets"][1] if action == "BUY" else lv["downside_targets"][1]

    W = 60
    print()
    print("=" * W)
    print(f"  {symbol.upper()}  —  Simple Analysis")
    print("=" * W)
    print(f"  Price now : {money(res.last_close)}   (as of {res.last_date[:10]})")
    print()
    print(f"  WHAT TO DO:  >>> {action} <<<")
    print(f"  Confidence : {pct_up}% chance it goes up over the next few days")
    print()
    print("  WHY:")
    print(f"   - Trend is {trend}")
    print(f"   - Momentum is {mom}")
    print(f"   - {cf['voters_bullish']} signals point UP, {cf['voters_bearish']} point DOWN "
          f"(of {cf['active_total']} active now)")
    print()
    if action == "BUY":
        print("  IF YOU BUY:")
        print(f"   - Buy near : {money(res.last_close)}")
        print(f"   - Target   : {money(target)}")
        print(f"   - Stop loss: {money(sup)}   (exit if it falls below this)")
    elif action == "SELL / AVOID":
        print("  THE SETUP FAVOURS DOWNSIDE — best to avoid buying now.")
        print(f"   - If short:  target {money(target)}, stop above {money(res_)}")
    else:
        print("  NO CLEAR EDGE RIGHT NOW — better to wait for a cleaner setup.")
    print()
    print("  KEY LEVELS:")
    print(f"   - Support    (may bounce here) : {money(sup)}")
    print(f"   - Resistance (may stall here)  : {money(res_)}")
    print("=" * W)
    print()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("\n  Usage:  python simple.py SYMBOL")
        print("  Example: python simple.py RELIANCE\n")
        sys.exit()
    try:
        analyze(sys.argv[1])
    except Exception as e:
        print(f"\n  Could not analyse '{sys.argv[1]}': {e}\n")
