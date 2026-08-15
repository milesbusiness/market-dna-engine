# -*- coding: utf-8 -*-
"""
Option 3: narrow the model to only fire on days where it has something to say,
instead of forcing a prediction every single day.

Two filters, tested independently:
  A) CONFIDENCE filter — only take the signal when the model's predicted
     probability is far from 50/50 (e.g. >0.60 or <0.40).
  B) VOLATILITY-REGIME filter — only take the signal on days where ATR14
     (yesterday's volatility) is elevated vs its own recent history, i.e.
     "trending/active" days rather than dead/choppy ones.

For each filter we report: how many days it actually fires on (coverage),
and accuracy/hit-rate/Sharpe on just that subset — compared to firing on
every day (the baseline from the previous run).

All predictions are out-of-fold (walk-forward TimeSeriesSplit), so this is
still an honest, no-lookahead evaluation, not a fit-on-the-test-set trick.
"""
import numpy as np
import pandas as pd
from sklearn.model_selection import TimeSeriesSplit
from xgboost import XGBClassifier

from data_loader import load_continuous_minute, load_daily_from_minute
from features import build_dataset

HORIZONS = ["15m", "30m", "eod"]
N_SPLITS = 5
COST_PCT = 0.03
CONF_THRESHOLD = 0.60  # only trade if predicted proba > 0.60 or < 0.40


def out_of_fold_predictions(df: pd.DataFrame, feature_cols: list, horizon: str) -> pd.DataFrame:
    """Walk-forward out-of-fold predicted probabilities for every day in the test folds."""
    y = df[f"dir_{horizon}"].values
    X = df[feature_cols].values
    ret = df[f"ret_{horizon}_pct"].values
    atr = df["atr14"].values
    dates = df["date"].values

    tscv = TimeSeriesSplit(n_splits=N_SPLITS)
    rows = []
    for train_idx, test_idx in tscv.split(X):
        model = XGBClassifier(
            n_estimators=100, max_depth=3, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, eval_metric="logloss",
        )
        model.fit(X[train_idx], y[train_idx])
        proba_up = model.predict_proba(X[test_idx])[:, 1]
        pred = (proba_up > 0.5).astype(int)
        for i, idx in enumerate(test_idx):
            rows.append({
                "date": dates[idx], "actual_dir": y[idx], "pred_dir": pred[i],
                "proba_up": proba_up[i], "ret_pct": ret[idx], "atr14": atr[idx],
            })
    return pd.DataFrame(rows)


def evaluate_subset(oof: pd.DataFrame, mask: pd.Series, label: str):
    sub = oof[mask]
    n_total = len(oof)
    n_sub = len(sub)
    if n_sub == 0:
        print(f"  [{label}] no days fired — skip")
        return None

    acc = (sub["pred_dir"] == sub["actual_dir"]).mean()
    direction = np.where(sub["pred_dir"] == 1, 1, -1)
    trade_ret = direction * sub["ret_pct"].values - COST_PCT
    hit_rate = (trade_ret > 0).mean()
    mean_ret = trade_ret.mean()
    std_ret = trade_ret.std()
    sharpe = (mean_ret / std_ret * np.sqrt(252)) if std_ret > 0 else np.nan
    cum_ret = trade_ret.sum()

    print(f"  [{label}] coverage={n_sub}/{n_total} ({n_sub/n_total:.0%})  "
          f"acc={acc:.3f}  hit_rate={hit_rate:.3f}  mean_ret/trade={mean_ret:.3f}%  "
          f"sharpe={sharpe:.2f}  cum_ret={cum_ret:.2f}%")
    return {"label": label, "coverage": n_sub, "coverage_pct": n_sub / n_total,
            "accuracy": acc, "hit_rate": hit_rate, "sharpe": sharpe, "cum_ret_pct": cum_ret}


def run():
    summary = []
    for symbol in ["NIFTY", "BANKNIFTY"]:
        minute = load_continuous_minute(symbol)
        daily = load_daily_from_minute(minute)
        df = build_dataset(minute, daily)
        feature_cols = df.attrs["feature_cols"]
        df = df.dropna(subset=feature_cols + [f"ret_{h}_pct" for h in HORIZONS]).reset_index(drop=True)

        for horizon in HORIZONS:
            print(f"\n=== {symbol} | horizon={horizon} ===")
            oof = out_of_fold_predictions(df, feature_cols, horizon)

            print(" Baseline (fire every day):")
            r0 = evaluate_subset(oof, pd.Series(True, index=oof.index), "all days")

            print(" Filter A: confidence > 0.60 / < 0.40")
            conf_mask = (oof["proba_up"] > CONF_THRESHOLD) | (oof["proba_up"] < (1 - CONF_THRESHOLD))
            r1 = evaluate_subset(oof, conf_mask, f"confidence>{CONF_THRESHOLD}")

            print(" Filter B: high-volatility regime (ATR14 above its own median)")
            vol_mask = oof["atr14"] > oof["atr14"].median()
            r2 = evaluate_subset(oof, vol_mask, "high-ATR regime")

            for r in (r0, r1, r2):
                if r:
                    r["symbol"] = symbol
                    r["horizon"] = horizon
                    summary.append(r)

    print("\n\n================ SUMMARY: does narrowing help? ================")
    print(pd.DataFrame(summary)[["symbol", "horizon", "label", "coverage", "coverage_pct",
                                  "accuracy", "hit_rate", "sharpe", "cum_ret_pct"]].to_string(index=False))


if __name__ == "__main__":
    run()
