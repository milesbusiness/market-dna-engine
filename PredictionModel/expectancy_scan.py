# -*- coding: utf-8 -*-
"""
Hunt for the high-expectancy subset.

Baseline finding this builds on: the plain "opening 5-min candle direction
continues" rule is genuinely 53.8% accurate on NIFTY 15m over 598 days and has
GROSS expectancy of about +2 basis points per trade -- real, but below the ~3bp
round-trip cost. So the question is no longer "is there signal" but:

    on WHICH days is gross expectancy large enough to clear costs?

Method, and why it is built this way:

  DISCOVERY on the first 70% of days only. For every feature we bin into
  quintiles and measure the continuation rule's gross expectancy inside each
  bin. Positive expectancy = continuation pays there; strongly negative =
  fading the open pays there. Both are tradeable, so we rank on |expectancy|.

  MULTIPLE COMPARISONS are the main danger. Scanning ~30 features x 5 bins is
  ~150 tests; at p<0.05 roughly 7 will look great by pure chance. Two guards:
    1. a t-stat threshold set by Bonferroni (0.05/n_tests), not the naive 0.05
    2. every surviving condition is then re-measured on the held-out final 30%,
       which was never looked at during discovery

  A condition is only interesting if it survives BOTH. Anything that looks
  great in discovery and dies out-of-sample was noise, and is reported as such
  rather than quietly dropped.
"""
import numpy as np
import pandas as pd
from scipy import stats

from data_loader import load_continuous_minute, load_daily_from_minute
from features import build_dataset

HORIZONS = ["15m", "30m", "eod"]
COST_PCT = 0.03      # round-trip cost + slippage
TRAIN_FRAC = 0.70
MIN_N = 40           # a bin thinner than this is not worth believing
N_QUANTILES = 5


def continuation_pnl(df: pd.DataFrame, horizon: str) -> np.ndarray:
    """Gross (pre-cost) return of the continuation rule, per day."""
    sig = np.where(df["open_candle_ret_pct"] > 0, 1, -1)
    return sig * df[f"ret_{horizon}_pct"].values


def scan_conditions(train: pd.DataFrame, feature_cols: list, horizon: str) -> pd.DataFrame:
    """Quintile-bin every feature; measure gross expectancy of the rule per bin."""
    pnl = continuation_pnl(train, horizon)
    rows = []
    for col in feature_cols:
        v = train[col].values
        if np.all(np.isnan(v)) or np.nanstd(v) == 0:
            continue
        try:
            edges = np.nanquantile(v, np.linspace(0, 1, N_QUANTILES + 1))
            edges = np.unique(edges)
            if len(edges) < 3:
                continue
            bins = np.digitize(v, edges[1:-1])
        except (ValueError, IndexError):
            continue

        for b in range(len(edges) - 1):
            mask = (bins == b) & ~np.isnan(v)
            n = mask.sum()
            if n < MIN_N:
                continue
            x = pnl[mask]
            mean, sd = x.mean(), x.std(ddof=1)
            if sd == 0:
                continue
            t = mean / (sd / np.sqrt(n))
            rows.append({
                "feature": col, "bin": b, "n": n,
                "lo": edges[b], "hi": edges[b + 1],
                "gross_exp_pct": mean, "t_stat": t,
            })
    return pd.DataFrame(rows)


def evaluate_condition(df: pd.DataFrame, col: str, lo: float, hi: float,
                       horizon: str, sign: int) -> dict:
    """Re-measure one condition on an arbitrary slice (used for the holdout)."""
    v = df[col].values
    mask = (v >= lo) & (v <= hi) & ~np.isnan(v)
    n = int(mask.sum())
    if n < 10:
        return {"n": n, "gross_exp_pct": np.nan, "net_exp_pct": np.nan,
                "t_stat": np.nan, "hit_rate": np.nan}
    x = continuation_pnl(df, horizon)[mask] * sign
    mean, sd = x.mean(), x.std(ddof=1)
    return {
        "n": n,
        "gross_exp_pct": mean,
        "net_exp_pct": mean - COST_PCT,
        "t_stat": mean / (sd / np.sqrt(n)) if sd > 0 else np.nan,
        "hit_rate": float((x > 0).mean()),
    }


def run_symbol(symbol: str) -> pd.DataFrame:
    minute = load_continuous_minute(symbol)
    daily = load_daily_from_minute(minute)
    df = build_dataset(minute, daily, symbol=symbol)
    feature_cols = list(df.attrs["feature_cols"])

    # magnitude of the opening move matters independently of its direction
    df["abs_open_candle_ret"] = df["open_candle_ret_pct"].abs()
    df["abs_gap"] = df["gap_pct"].abs()
    feature_cols += ["abs_open_candle_ret", "abs_gap"]

    df = df.dropna(subset=[f"ret_{h}_pct" for h in HORIZONS]).reset_index(drop=True)
    split = int(len(df) * TRAIN_FRAC)
    train, test = df.iloc[:split], df.iloc[split:]

    print(f"\n{'='*78}\n{symbol}: discovery on {train['date'].min().date()}->{train['date'].max().date()} "
          f"(n={len(train)}), holdout {test['date'].min().date()}->{test['date'].max().date()} (n={len(test)})\n{'='*78}")

    results = []
    for horizon in HORIZONS:
        scan = scan_conditions(train, feature_cols, horizon)
        if scan.empty:
            continue
        n_tests = len(scan)
        # Bonferroni-corrected two-sided threshold
        t_crit = stats.norm.ppf(1 - 0.05 / (2 * n_tests))

        survivors = scan[scan["t_stat"].abs() >= t_crit].copy()
        print(f"\n--- {symbol} | {horizon} | {n_tests} conditions tested | "
              f"Bonferroni |t| threshold = {t_crit:.2f} | {len(survivors)} survived discovery ---")

        if survivors.empty:
            best = scan.reindex(scan["t_stat"].abs().sort_values(ascending=False).index).head(3)
            print("  none. strongest (still not significant):")
            for _, r in best.iterrows():
                print(f"    {r['feature']:<26} bin{int(r['bin'])} n={int(r['n']):<4} "
                      f"gross={r['gross_exp_pct']:+.4f}% t={r['t_stat']:+.2f}")
            continue

        for _, r in survivors.iterrows():
            sign = 1 if r["gross_exp_pct"] > 0 else -1
            direction = "continuation" if sign > 0 else "fade"
            oos = evaluate_condition(test, r["feature"], r["lo"], r["hi"], horizon, sign)
            print(f"  {r['feature']:<26} bin{int(r['bin'])} [{r['lo']:.3f},{r['hi']:.3f}] {direction}")
            print(f"     discovery: n={int(r['n']):<4} gross={abs(r['gross_exp_pct']):+.4f}% t={r['t_stat']:+.2f}")
            print(f"     HOLDOUT  : n={oos['n']:<4} gross={oos['gross_exp_pct']:+.4f}% "
                  f"net={oos['net_exp_pct']:+.4f}% t={oos['t_stat']:+.2f} hit={oos['hit_rate']:.3f}")
            results.append({
                "symbol": symbol, "horizon": horizon, "feature": r["feature"],
                "direction": direction, "n_train": int(r["n"]),
                "gross_train": abs(r["gross_exp_pct"]),
                "n_test": oos["n"], "gross_test": oos["gross_exp_pct"],
                "net_test": oos["net_exp_pct"], "t_test": oos["t_stat"],
            })
    return pd.DataFrame(results)


if __name__ == "__main__":
    all_res = [run_symbol(s) for s in ["NIFTY", "BANKNIFTY"]]
    res = pd.concat([r for r in all_res if not r.empty], ignore_index=True) if any(not r.empty for r in all_res) else pd.DataFrame()

    print(f"\n\n{'='*78}\nCONDITIONS SURVIVING DISCOVERY, WITH HONEST OUT-OF-SAMPLE RESULT\n{'='*78}")
    if res.empty:
        print("Nothing survived the Bonferroni threshold in discovery on any symbol/horizon.")
    else:
        print(res.to_string(index=False))
        confirmed = res[(res["net_test"] > 0) & (res["t_test"] > 1.5)]
        print(f"\nOf {len(res)} discovery survivors, {len(confirmed)} are still net-positive "
              f"out-of-sample with t>1.5:")
        print(confirmed.to_string(index=False) if not confirmed.empty
              else "  NONE. Every discovery survivor failed out-of-sample.")
