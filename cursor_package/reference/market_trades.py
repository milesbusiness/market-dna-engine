"""
market_trades.py  —  Transparent, rule-based trade simulator with a full trade log
====================================================================================

Unlike a position/exposure backtest, this runs DISCRETE trades and records every
one of them so you can see exactly:

    • WHY the trade was taken   (which signal/strategy triggered it)
    • ENTRY date & price
    • STOP-LOSS price           (ATR-based, explicit)
    • TARGET price              (risk:reward multiple of the stop distance)
    • EXIT date, price & reason (TARGET hit / STOP hit / TIME stop)
    • P&L %, R-multiple, bars held, win/loss

The rules are 100% explicit and printable — no black box.

Strategy (default)
------------------
  ENTRY  : when the chosen signal fires (e.g. "RSI oversold", "Bullish engulfing")
           and we are currently flat. Entry is taken at the NEXT bar's open
           (realistic — you can't trade the same close the signal printed on).
  STOP   : entry price -/+ (atr_mult × ATR at signal bar)
  TARGET : entry price +/- (rr × stop-distance)        [default rr = 2.0 → 2:1]
  EXIT   : whichever is hit first, checked bar-by-bar on high/low.
           If neither hits within `time_stop` bars, exit at that bar's close.
  One position at a time (no pyramiding / no overlap).

Usage
-----
    from market_trades import run_strategy, list_entries
    res = run_strategy("RELIANCE", entry="rsi oversold", rr=2.0, atr_mult=1.5)
    print(res["log"])          # the trade-by-trade DataFrame

CLI
---
    python market_trades.py --symbol RELIANCE --entry "rsi oversold"
    python market_trades.py --symbol NIFTY --asset INDEX --entry "macd bull cross" --rr 3 --atr 2
    python market_trades.py --symbol RELIANCE --entry "bullish engulfing" --show 20
    python market_trades.py --list                      # show all entry triggers
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from market_analysis import MarketAnalyzer, SIGNAL_DEFS

# entry-trigger registry: name -> (direction, function)
_ENTRIES = {name.lower(): (direction, fn) for name, _, direction, fn in SIGNAL_DEFS}


def list_entries() -> list[str]:
    return [name for name, _, _, _ in SIGNAL_DEFS]


def _resolve_entry(entry: str):
    """Match an entry name (exact or partial, case-insensitive) to a signal."""
    e = entry.lower().strip()
    if e in _ENTRIES:
        return e, _ENTRIES[e]
    matches = [k for k in _ENTRIES if e in k]
    if len(matches) == 1:
        return matches[0], _ENTRIES[matches[0]]
    if len(matches) > 1:
        raise ValueError(f"'{entry}' is ambiguous: {matches}")
    raise ValueError(f"No entry signal matches '{entry}'. Use --list to see options.")


def run_strategy(symbol: str, exchange: str = "NSE", asset: str = "EQ",
                 timeframe: str = "daily", entry: str = "rsi oversold",
                 direction: str | None = None, atr_mult: float = 1.5,
                 rr: float = 2.0, time_stop: int = 15,
                 years: int | None = None) -> dict:
    """
    Simulate discrete trades for one explicit entry signal and return the full
    trade log + summary statistics.
    """
    entry_name, (sig_dir, sig_fn) = _resolve_entry(entry)
    direction = (direction or sig_dir).lower()
    is_long = direction in ("long", "bull", "buy")

    ma = MarketAnalyzer()
    df = ma.load(symbol, exchange, asset, timeframe,
                 **({"years": years} if years else {}))
    if len(df) < 60:
        return {"available": False, "reason": f"only {len(df)} bars"}

    sig = sig_fn(df).fillna(False).values
    o = df["open"].values
    h = df["high"].values
    l = df["low"].values
    c = df["close"].values
    a = df["atr"].values
    dates = df["date"].astype(str).values
    n = len(df)

    trades = []
    i = 0
    while i < n - 1:
        if not sig[i] or np.isnan(a[i]) or a[i] <= 0:
            i += 1
            continue

        # entry at NEXT bar open
        e_idx = i + 1
        entry_px = o[e_idx]
        risk = atr_mult * a[i]
        if is_long:
            stop   = entry_px - risk
            target = entry_px + rr * risk
        else:
            stop   = entry_px + risk
            target = entry_px - rr * risk

        exit_px = exit_reason = exit_idx = None
        for j in range(e_idx, min(e_idx + time_stop, n)):
            if is_long:
                # conservative: if both stop & target in same bar, assume stop first
                if l[j] <= stop:
                    exit_px, exit_reason, exit_idx = stop, "STOP", j; break
                if h[j] >= target:
                    exit_px, exit_reason, exit_idx = target, "TARGET", j; break
            else:
                if h[j] >= stop:
                    exit_px, exit_reason, exit_idx = stop, "STOP", j; break
                if l[j] <= target:
                    exit_px, exit_reason, exit_idx = target, "TARGET", j; break
        if exit_px is None:                       # time stop
            exit_idx = min(e_idx + time_stop - 1, n - 1)
            exit_px, exit_reason = c[exit_idx], "TIME"

        pnl_pct = ((exit_px - entry_px) / entry_px * 100.0) * (1 if is_long else -1)
        r_mult  = ((exit_px - entry_px) / risk) * (1 if is_long else -1)
        trades.append({
            "entry_date": dates[e_idx][:10],
            "exit_date":  dates[exit_idx][:10],
            "dir":        "LONG" if is_long else "SHORT",
            "signal":     entry_name,
            "entry":      round(float(entry_px), 2),
            "stop":       round(float(stop), 2),
            "target":     round(float(target), 2),
            "exit":       round(float(exit_px), 2),
            "exit_reason": exit_reason,
            "bars":       int(exit_idx - e_idx + 1),
            "pnl_pct":    round(float(pnl_pct), 2),
            "R":          round(float(r_mult), 2),
            "result":     "WIN" if pnl_pct > 0 else "LOSS",
        })
        i = exit_idx + 1                          # no overlapping trades

    log = pd.DataFrame(trades)
    summ = _summarize(log, symbol, exchange, asset, timeframe,
                      entry_name, direction, atr_mult, rr, time_stop)
    return {"available": True, "log": log, "summary": summ,
            "symbol": symbol.upper(), "entry": entry_name}


def _summarize(log, symbol, exchange, asset, timeframe,
               entry_name, direction, atr_mult, rr, time_stop) -> dict:
    if log.empty:
        return {"n_trades": 0, "text": "No trades triggered by this signal."}

    wins = log[log["pnl_pct"] > 0]
    losses = log[log["pnl_pct"] <= 0]
    gross_win = wins["pnl_pct"].sum()
    gross_loss = abs(losses["pnl_pct"].sum())
    pf = (gross_win / gross_loss) if gross_loss > 0 else float("inf")
    win_rate = len(wins) / len(log) * 100
    avg_win = wins["pnl_pct"].mean() if len(wins) else 0.0
    avg_loss = losses["pnl_pct"].mean() if len(losses) else 0.0
    expectancy = log["pnl_pct"].mean()
    avg_R = log["R"].mean()
    total_R = log["R"].sum()
    # compounded equity from sequential trades
    equity = (1 + log["pnl_pct"] / 100).cumprod()
    total_ret = (equity.iloc[-1] - 1) * 100
    roll_max = equity.cummax()
    max_dd = ((equity / roll_max - 1).min()) * 100
    # max consecutive losses
    streak = mx = 0
    for r in log["result"]:
        streak = streak + 1 if r == "LOSS" else 0
        mx = max(mx, streak)
    # exit-reason breakdown
    reasons = log["exit_reason"].value_counts().to_dict()

    edge = ("POSITIVE expectancy" if expectancy > 0 and pf > 1.1
            else "BREAK-EVEN" if 0.9 <= pf <= 1.1
            else "NEGATIVE expectancy")

    return {
        "n_trades": len(log),
        "win_rate": round(win_rate, 1),
        "avg_win_pct": round(avg_win, 2),
        "avg_loss_pct": round(avg_loss, 2),
        "expectancy_pct": round(expectancy, 2),
        "avg_R": round(avg_R, 2),
        "total_R": round(total_R, 1),
        "profit_factor": round(pf, 2),
        "total_return_pct": round(total_ret, 1),
        "max_drawdown_pct": round(max_dd, 1),
        "max_consec_losses": mx,
        "exit_reasons": reasons,
        "edge": edge,
        "config": {"symbol": symbol.upper(), "market": f"{exchange}/{asset}/{timeframe}",
                   "entry": entry_name, "direction": direction,
                   "stop": f"{atr_mult}×ATR", "target": f"{rr}:1 RR",
                   "time_stop": f"{time_stop} bars"},
    }


def _print(res: dict, show: int = 15):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if not res.get("available"):
        print(f"\n  Unavailable: {res.get('reason')}\n"); return
    s = res["summary"]
    log = res["log"]
    cfg = s.get("config", {})
    print(f"\n{'='*78}")
    print(f"  STRATEGY: enter {cfg.get('direction','').upper()} on '{cfg.get('entry')}'  |  "
          f"{cfg.get('symbol')}  {cfg.get('market')}")
    print(f"  RULES: entry=next-bar open   stop={cfg.get('stop')}   "
          f"target={cfg.get('target')}   time-stop={cfg.get('time_stop')}")
    print(f"{'='*78}")
    if s["n_trades"] == 0:
        print("  " + s.get("text", "No trades.")); print(); return

    print(f"\n  Last {min(show, len(log))} trades:")
    print(f"  {'entry':<11}{'exit':<11}{'dir':<6}{'entry':>9}{'stop':>9}"
          f"{'target':>9}{'exit':>9}{'why':>8}{'bars':>5}{'P&L%':>8}{'R':>6}")
    print(f"  {'-'*97}")
    for _, t in log.tail(show).iterrows():
        print(f"  {t['entry_date']:<11}{t['exit_date']:<11}{t['dir']:<6}"
              f"{t['entry']:>9}{t['stop']:>9}{t['target']:>9}{t['exit']:>9}"
              f"{t['exit_reason']:>8}{t['bars']:>5}{t['pnl_pct']:>8}{t['R']:>6}")

    print(f"\n  {'─'*40} SUMMARY {'─'*28}")
    print(f"  Trades            : {s['n_trades']}")
    print(f"  Win rate          : {s['win_rate']}%   "
          f"(avg win {s['avg_win_pct']}% / avg loss {s['avg_loss_pct']}%)")
    print(f"  Expectancy / trade: {s['expectancy_pct']}%   (avg {s['avg_R']}R)")
    print(f"  Profit factor     : {s['profit_factor']}")
    print(f"  Total return      : {s['total_return_pct']}%  (compounded, sequential)")
    print(f"  Total R           : {s['total_R']}R")
    print(f"  Max drawdown      : {s['max_drawdown_pct']}%")
    print(f"  Max consec losses : {s['max_consec_losses']}")
    print(f"  Exits             : {s['exit_reasons']}")
    print(f"  >>> EDGE          : {s['edge']}")
    print(f"{'='*78}\n")


def main():
    import argparse
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Rule-based trade simulator with full trade log")
    ap.add_argument("--symbol", "-s")
    ap.add_argument("--exchange", "-e", default="NSE", choices=["NSE", "BSE", "MCX"])
    ap.add_argument("--asset", "-a", default="EQ", choices=["EQ", "INDEX", "FUTURES", "OPTIONS"])
    ap.add_argument("--timeframe", "-t", default="daily", choices=["daily", "minute"])
    ap.add_argument("--entry", default="rsi oversold", help="Entry signal (see --list)")
    ap.add_argument("--direction", choices=["long", "short"], help="Override signal direction")
    ap.add_argument("--atr", type=float, default=1.5, help="Stop = ATR × this")
    ap.add_argument("--rr", type=float, default=2.0, help="Reward:risk multiple for target")
    ap.add_argument("--time-stop", type=int, default=15, help="Max bars to hold")
    ap.add_argument("--years", type=int)
    ap.add_argument("--show", type=int, default=15, help="How many recent trades to print")
    ap.add_argument("--csv", action="store_true", help="Export full trade log to CSV")
    ap.add_argument("--list", action="store_true", help="List all entry signals")
    args = ap.parse_args()

    if args.list:
        print("\nAvailable entry signals:")
        for nm in list_entries():
            print(f"  • {nm}")
        print()
        return
    if not args.symbol:
        ap.error("--symbol required (or --list)")

    res = run_strategy(args.symbol, args.exchange, args.asset, args.timeframe,
                       entry=args.entry, direction=args.direction,
                       atr_mult=args.atr, rr=args.rr, time_stop=args.time_stop,
                       years=args.years)
    _print(res, show=args.show)
    if args.csv and res.get("available") and not res["log"].empty:
        path = f"trades_{res['symbol']}_{args.entry.replace(' ', '_')}.csv"
        res["log"].to_csv(path, index=False)
        print(f"  Full trade log → {path}\n")


if __name__ == "__main__":
    main()
