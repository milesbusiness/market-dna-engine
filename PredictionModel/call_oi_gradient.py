# -*- coding: utf-8 -*-
"""
Focused test of ONE pre-specified hypothesis, surfaced by expectancy_scan.py:

    Fresh call writing predicts whether the opening move continues or fades.

    Economic story: bh_call_oi_chg is the day-over-day change in total call
    open interest (from the NSE bhavcopy, known before today's open). A large
    increase means option writers piled into calls overnight -- sellers
    building resistance overhead -- so the opening push should struggle and
    fade. Light or negative call writing leaves the path open, so the opening
    move should continue.

Why this is worth a separate test rather than another scan row: in discovery it
showed a MONOTONIC, SIGN-FLIPPING gradient across bins, consistent across the
15m and 30m horizons. A single lucky bin is cheap to produce by chance; an
ordered gradient across the whole range of one feature, repeated on two
horizons, is not. Bonferroni assumes 143 independent tests and cannot see that
structure, so it rejects this along with everything else.

Honesty caveat that belongs in the output, not a footnote: this hypothesis was
SUGGESTED BY the discovery data. The holdout below is untouched for this
specific test, so it is a fair out-of-sample check -- but it is still weaker
evidence than a hypothesis specified before looking at any data. Confirmation
here means "worth more data", not "proven".
"""
import numpy as np
import pandas as pd
from scipy import stats

from data_loader import load_continuous_minute, load_daily_from_minute
from features import build_dataset

FEATURE = "bh_call_oi_chg_pct"
HORIZONS = ["15m", "30m"]
COST_PCT = 0.03
TRAIN_FRAC = 0.70
N_BINS = 5


def continuation_pnl(df, horizon):
    sig = np.where(df["open_candle_ret_pct"] > 0, 1, -1)
    return sig * df[f"ret_{horizon}_pct"].values


def bin_table(df, edges, horizon, label):
    """Gross expectancy of the continuation rule per call-OI bin."""
    v = df[FEATURE].values
    bins = np.digitize(v, edges[1:-1])
    pnl = continuation_pnl(df, horizon)
    rows = []
    for b in range(len(edges) - 1):
        m = (bins == b) & ~np.isnan(v)
        if m.sum() < 5:
            continue
        x = pnl[m]
        sd = x.std(ddof=1)
        rows.append({
            "bin": b, "n": int(m.sum()),
            "gross_exp_pct": x.mean(),
            "t": x.mean() / (sd / np.sqrt(m.sum())) if sd > 0 else np.nan,
        })
    t = pd.DataFrame(rows)
    t.insert(0, "slice", label)
    return t


def run(symbol):
    minute = load_continuous_minute(symbol)
    daily = load_daily_from_minute(minute)
    df = build_dataset(minute, daily, symbol=symbol)
    df = df.dropna(subset=[FEATURE] + [f"ret_{h}_pct" for h in HORIZONS]).reset_index(drop=True)

    split = int(len(df) * TRAIN_FRAC)
    train, test = df.iloc[:split], df.iloc[split:]
    # bin edges from TRAIN ONLY -- using holdout data to set them would leak
    edges = np.unique(np.nanquantile(train[FEATURE].values, np.linspace(0, 1, N_BINS + 1)))

    print(f"\n{'='*80}\n{symbol}  (train n={len(train)}, holdout n={len(test)})\n{'='*80}")

    for horizon in HORIZONS:
        tr = bin_table(train, edges, horizon, "discovery")
        te = bin_table(test, edges, horizon, "HOLDOUT")
        print(f"\n--- {symbol} | {horizon} | gross expectancy by call-OI-change bin ---")
        print(pd.concat([tr, te]).to_string(index=False,
              formatters={"gross_exp_pct": lambda x: f"{x:+.4f}", "t": lambda x: f"{x:+.2f}"}))

        # monotonicity: does expectancy fall as call writing rises?
        for name, tbl in [("discovery", tr), ("HOLDOUT", te)]:
            if len(tbl) >= 3:
                rho, p = stats.spearmanr(tbl["bin"], tbl["gross_exp_pct"])
                print(f"    {name}: Spearman(bin, expectancy) rho={rho:+.2f} p={p:.3f}"
                      f"   {'monotonic decreasing as predicted' if rho < -0.5 else 'NOT monotonic'}")

        # the actual tradeable form: long-continuation in low bin, fade in high bin
        v_te = test[FEATURE].values
        b_te = np.digitize(v_te, edges[1:-1])
        pnl_te = continuation_pnl(test, horizon)
        lo = pnl_te[b_te == 0]
        hi = -pnl_te[b_te == len(edges) - 2]
        combo = np.concatenate([lo, hi])
        if len(combo) > 10:
            sd = combo.std(ddof=1)
            t = combo.mean() / (sd / np.sqrt(len(combo))) if sd > 0 else np.nan
            print(f"    TRADEABLE (holdout): continue in bin0 + fade in top bin")
            print(f"      n={len(combo)}  gross={combo.mean():+.4f}%  "
                  f"net_after_cost={combo.mean()-COST_PCT:+.4f}%  t={t:+.2f}  "
                  f"hit={(combo>0).mean():.3f}")
            ex5 = combo.sum() - pd.Series(combo).nlargest(5).sum()
            print(f"      total={combo.sum():+.2f}%   excluding top-5 trades={ex5:+.2f}%")


if __name__ == "__main__":
    for s in ["BANKNIFTY", "NIFTY"]:
        run(s)
