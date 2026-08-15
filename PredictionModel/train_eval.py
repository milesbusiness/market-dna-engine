# -*- coding: utf-8 -*-
"""
Walk-forward training + evaluation for the opening-candle direction model,
across 3 horizons (15m, 30m, rest-of-session), for NIFTY and BANKNIFTY.

Validation discipline:
  - TimeSeriesSplit walk-forward CV (expanding window, chronological, no shuffle)
  - Baseline comparison: "continuation" (predict same direction as opening candle)
    and "majority class" (always predict the more common direction)
  - Final chronological holdout (last 20%) held out completely for an
    honest out-of-sample readout + feature importances
"""
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import accuracy_score, confusion_matrix, classification_report
from xgboost import XGBClassifier

from data_loader import load_continuous_minute, load_daily_from_minute
from features import build_dataset

HORIZONS = ["15m", "30m", "eod"]
N_SPLITS = 5
COST_PCT = 0.03  # round-trip cost + slippage assumption, in % of notional


def baseline_predictions(df: pd.DataFrame, horizon: str) -> pd.Series:
    """Continuation baseline: predict same direction as the opening candle move."""
    return (df["open_candle_ret_pct"] > 0).astype(int)


def walk_forward_cv(df: pd.DataFrame, feature_cols: list, horizon: str, symbol: str):
    y = df[f"dir_{horizon}"].values
    X = df[feature_cols].values
    baseline = baseline_predictions(df, horizon).values
    majority = int(pd.Series(y).mode()[0])

    tscv = TimeSeriesSplit(n_splits=N_SPLITS)
    fold_results = []
    for fold, (train_idx, test_idx) in enumerate(tscv.split(X)):
        X_train, X_test = X[train_idx], X[test_idx]
        y_train, y_test = y[train_idx], y[test_idx]

        model = XGBClassifier(
            n_estimators=100, max_depth=3, learning_rate=0.05,
            subsample=0.8, colsample_bytree=0.8, eval_metric="logloss",
        )
        model.fit(X_train, y_train)
        pred = model.predict(X_test)

        acc_model = accuracy_score(y_test, pred)
        acc_baseline = accuracy_score(y_test, baseline[test_idx])
        acc_majority = accuracy_score(y_test, np.full_like(y_test, majority))

        fold_results.append({
            "fold": fold, "n_test": len(test_idx),
            "acc_model": acc_model, "acc_continuation_baseline": acc_baseline,
            "acc_majority_baseline": acc_majority,
        })

    res = pd.DataFrame(fold_results)
    print(f"\n=== {symbol} | horizon={horizon} | walk-forward CV ({N_SPLITS} folds) ===")
    print(res.to_string(index=False))
    print(f"Mean: model={res['acc_model'].mean():.3f}  "
          f"continuation_baseline={res['acc_continuation_baseline'].mean():.3f}  "
          f"majority_baseline={res['acc_majority_baseline'].mean():.3f}")
    return res


def final_holdout_eval(df: pd.DataFrame, feature_cols: list, horizon: str, symbol: str):
    n = len(df)
    split = int(n * 0.8)
    train, test = df.iloc[:split], df.iloc[split:]

    y_train, y_test = train[f"dir_{horizon}"].values, test[f"dir_{horizon}"].values
    X_train, X_test = train[feature_cols].values, test[feature_cols].values
    ret_test = test[f"ret_{horizon}_pct"].values

    model = XGBClassifier(
        n_estimators=100, max_depth=3, learning_rate=0.05,
        subsample=0.8, colsample_bytree=0.8, eval_metric="logloss",
    )
    model.fit(X_train, y_train)
    pred = model.predict(X_test)
    proba = model.predict_proba(X_test)[:, 1]

    print(f"\n--- {symbol} | horizon={horizon} | FINAL HOLDOUT "
          f"(train={train['date'].min().date()}->{train['date'].max().date()}, "
          f"test={test['date'].min().date()}->{test['date'].max().date()}, n_test={len(test)}) ---")
    print("Accuracy:", round(accuracy_score(y_test, pred), 3))
    print("Confusion matrix [rows=actual, cols=pred] (0=down,1=up):")
    print(confusion_matrix(y_test, pred))
    print(classification_report(y_test, pred, digits=3))

    importances = pd.Series(model.feature_importances_, index=feature_cols).sort_values(ascending=False)
    print("Feature importances:")
    print(importances.to_string())

    # --- simple P&L backtest on the holdout ---
    direction = np.where(pred == 1, 1, -1)
    trade_ret = direction * ret_test - COST_PCT  # long/short signal x actual move, minus costs
    hit_rate = (trade_ret > 0).mean()
    mean_ret = trade_ret.mean()
    std_ret = trade_ret.std()
    sharpe = (mean_ret / std_ret * np.sqrt(252)) if std_ret > 0 else np.nan
    cum_ret = trade_ret.sum()

    print(f"\nBacktest (holdout, cost={COST_PCT}%/trade):")
    print(f"  hit_rate={hit_rate:.3f}  mean_ret/trade={mean_ret:.3f}%  "
          f"annualized_sharpe={sharpe:.2f}  cumulative_ret={cum_ret:.2f}%")

    return {
        "symbol": symbol, "horizon": horizon, "accuracy": accuracy_score(y_test, pred),
        "hit_rate": hit_rate, "mean_ret_pct": mean_ret, "sharpe": sharpe, "cum_ret_pct": cum_ret,
    }


def run_all():
    summary = []
    for symbol in ["NIFTY", "BANKNIFTY"]:
        minute = load_continuous_minute(symbol)
        daily = load_daily_from_minute(minute)
        df = build_dataset(minute, daily, symbol=symbol)
        feature_cols = df.attrs["feature_cols"]
        df = df.dropna(subset=feature_cols + [f"ret_{h}_pct" for h in HORIZONS]).reset_index(drop=True)

        for horizon in HORIZONS:
            walk_forward_cv(df, feature_cols, horizon, symbol)
            summary.append(final_holdout_eval(df, feature_cols, horizon, symbol))

    print("\n\n================ SUMMARY (final holdout, all symbols x horizons) ================")
    print(pd.DataFrame(summary).to_string(index=False))


if __name__ == "__main__":
    run_all()
