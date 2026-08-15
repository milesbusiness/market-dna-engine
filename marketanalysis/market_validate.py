"""
market_validate.py  —  Walk-forward validation of the intelligence edges
=========================================================================

A probability is only tradeable if it HOLDS on data the engine never saw.
This module takes the conditional probabilities from market_intel.py and checks
them out-of-sample:

  1. TRAIN/TEST SPLIT — compute each gap-fill probability on early years (train),
     then re-measure it on later years (test). If SMALL_UP filled 66% in train
     and 65% in test -> real/stable. If 66% train but 45% test -> noise/overfit.

  2. YEAR-BY-YEAR — show the headline buckets' fill rate per calendar year, so you
     can see whether the edge is consistent or driven by one lucky period.

  3. PIVOT reach probabilities validated the same way.

Verdict per edge:
  STABLE    — both samples big enough AND train vs test within 8 points
  DRIFTING  — within 8-15 points (use with caution)
  UNSTABLE  — differ by >15 points OR sample too small (do NOT trust)

Run
---
    python market_validate.py NIFTY
    python market_validate.py BANKNIFTY --split-year 2022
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

MIN_N = 20          # minimum sample for a bucket to be judged
STABLE_PTS = 8      # train/test gap (percentage points) for STABLE
DRIFT_PTS = 15      # beyond this = UNSTABLE


def _verdict(train_n, test_n, train_p, test_p) -> str:
    if train_n < MIN_N or test_n < MIN_N:
        return "TOO_FEW"
    diff = abs(train_p - test_p)
    if diff <= STABLE_PTS:
        return "STABLE"
    if diff <= DRIFT_PTS:
        return "DRIFTING"
    return "UNSTABLE"


def _pick_split_year(feat: pd.DataFrame) -> int:
    """Choose a split so test ~= most recent 35% of days."""
    years = feat["date"].dt.year
    uniq = sorted(years.unique())
    if len(uniq) <= 2:
        return uniq[-1]
    # cumulative day counts; find year where ~65% of days are before it
    counts = feat.groupby(years).size()
    total = counts.sum()
    run = 0
    for y in uniq:
        run += counts[y]
        if run >= 0.65 * total:
            return y + 1 if (y + 1) in uniq else y
    return uniq[-1]


def validate(symbol: str, split_year: int | None = None) -> dict:
    feat = mi.build(symbol).dropna(subset=["prev_close", "pivot"]).reset_index(drop=True)
    feat = feat[feat["gap_filled"].notna()].copy()
    feat["gap_filled"] = feat["gap_filled"].astype(bool)
    feat["year"] = feat["date"].dt.year

    if split_year is None:
        split_year = _pick_split_year(feat)

    train = feat[feat["year"] < split_year]
    test  = feat[feat["year"] >= split_year]

    # ── gap-fill train vs test per (bucket, regime) ──
    rows = []
    keys = feat.groupby(["gap_bucket", "regime"]).size().index
    for gb, rg in keys:
        tr = train[(train["gap_bucket"] == gb) & (train["regime"] == rg)]
        te = test[(test["gap_bucket"] == gb) & (test["regime"] == rg)]
        if len(tr) == 0 and len(te) == 0:
            continue
        trp = round(tr["gap_filled"].mean() * 100, 1) if len(tr) else None
        tep = round(te["gap_filled"].mean() * 100, 1) if len(te) else None
        v = _verdict(len(tr), len(te), trp or 0, tep or 0)
        rows.append({"gap_bucket": gb, "regime": rg,
                     "train_n": len(tr), "train_pct": trp,
                     "test_n": len(te), "test_pct": tep, "verdict": v})
    gap_df = pd.DataFrame(rows)

    # ── year-by-year for headline buckets ──
    headline = ["SMALL_UP", "SMALL_DOWN", "MEDIUM_UP", "MEDIUM_DOWN", "LARGE_UP", "LARGE_DOWN"]
    yb = (feat[feat["gap_bucket"].isin(headline)]
          .groupby(["gap_bucket", "year"])["gap_filled"]
          .agg(["size", "mean"]).reset_index())
    yb["mean"] = (yb["mean"] * 100).round(0).astype(int)

    # ── pivot reach validation ──
    def reach(df, side):
        if side == "above":
            d = df[df["open"] > df["pivot"]]
            return len(d), (round(d["reached_r1"].mean() * 100, 1) if len(d) else None)
        d = df[df["open"] < df["pivot"]]
        return len(d), (round(d["reached_s1"].mean() * 100, 1) if len(d) else None)

    piv = {}
    for side, label in [("above", "open>P reach R1"), ("below", "open<P reach S1")]:
        trn, trp = reach(train, side)
        ten, tep = reach(test, side)
        piv[label] = {"train_n": trn, "train_pct": trp, "test_n": ten, "test_pct": tep,
                      "verdict": _verdict(trn, ten, trp or 0, tep or 0)}

    return {"symbol": symbol.upper(), "split_year": split_year,
            "train_range": f"{train['date'].min():%Y-%m}..{train['date'].max():%Y-%m}" if len(train) else "—",
            "test_range": f"{test['date'].min():%Y-%m}..{test['date'].max():%Y-%m}" if len(test) else "—",
            "gap": gap_df, "year_by_year": yb, "pivot": piv}


def print_validation(r: dict):
    W = 78
    print("\n" + "=" * W)
    print(f"  WALK-FORWARD VALIDATION  —  {r['symbol']}")
    print(f"  TRAIN {r['train_range']}   vs   TEST {r['test_range']}   (split {r['split_year']})")
    print("=" * W)

    print("\n  GAP-FILL EDGE — does train probability hold in test?\n")
    g = r["gap"].copy()
    # only show buckets with enough data, sorted by reliability
    g = g.sort_values(["verdict", "gap_bucket"])
    print(f"  {'gap type':<12}{'regime':<12}{'train n':>8}{'train%':>8}"
          f"{'test n':>8}{'test%':>8}   verdict")
    print("  " + "-" * (W - 2))
    for _, x in g.iterrows():
        tp = "—" if x["train_pct"] is None else f"{x['train_pct']}"
        ep = "—" if x["test_pct"] is None else f"{x['test_pct']}"
        print(f"  {x['gap_bucket']:<12}{x['regime']:<12}{x['train_n']:>8}{tp:>8}"
              f"{x['test_n']:>8}{ep:>8}   {x['verdict']}")

    stable = (g["verdict"] == "STABLE").sum()
    judged = g["verdict"].isin(["STABLE", "DRIFTING", "UNSTABLE"]).sum()
    print(f"\n  -> {stable}/{judged} edges STABLE out-of-sample "
          f"(within {STABLE_PTS} points train vs test)")

    print("\n  PIVOT-REACH EDGE\n")
    for label, p in r["pivot"].items():
        print(f"   {label:<18} train {p['train_pct']}% (n={p['train_n']})  "
              f"test {p['test_pct']}% (n={p['test_n']})   -> {p['verdict']}")

    print("\n  YEAR-BY-YEAR FILL RATE (headline gap types, % filled)\n")
    yb = r["year_by_year"]
    piv = yb.pivot(index="gap_bucket", columns="year", values="mean")
    print("  " + piv.to_string().replace("\n", "\n  "))
    print("\n" + "=" * W)
    print("  Read: an edge is tradeable only if it's STABLE and consistent across years.")
    print("=" * W + "\n")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Walk-forward validation of intel edges")
    ap.add_argument("symbol")
    ap.add_argument("--split-year", type=int, help="First year of the test set")
    args = ap.parse_args()
    print_validation(validate(args.symbol, args.split_year))
