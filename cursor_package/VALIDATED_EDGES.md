# Validated Edges — the strategy logic that actually works

These were measured on NIFTY/BankNifty, 2015–2026, with **walk-forward validation**
(train on early years, test on recent years). Build the default strategy on the
STABLE edges below. The reference code (`reference/market_validate.py`,
`reference/market_ml.py`) reproduces every number here.

## 1. Gap-fill fade (core strategy)
Overnight gap = `(open / prev_close - 1) × 100`. "Fill" = price returns to prev close intraday.

| Gap bucket | Fill rate | Verdict |
|---|---|---|
| SMALL_UP (0.15–0.5%) | 60–74% (stable every year) | **fade** (short toward prev close) |
| SMALL_DOWN | 55–62% | fade (long toward prev close) |
| MEDIUM | ~37–47% | weak — skip or require ML gate |
| LARGE (>1%) | **4–33%** | **do NOT fade** — gaps run; trade with them or skip |

Regime matters: fill rate shifts with ADX regime (TREND/RANGE/TRANSITION) — condition on it.

## 2. Pivot reach (filter / secondary strategy)
Classic pivots from previous day: `P=(H+L+C)/3, R1=2P-L, S1=2P-H, R2=P+(H-L), S2=P-(H-L)`.

| Setup | Reach rate (train → test) | Verdict |
|---|---|---|
| Open **above** pivot → price reaches **R1** | 79% → 78% | **STABLE** |
| Open **below** pivot → price reaches **S1** | 77% → 81% | **STABLE** |

These are the strongest, most reliable edges. Use as confirmation for gap fades and as targets.

## 3. ML gap-fill gate
XGBoost predicting `prob_gap_fill` from structure features
(gap_pct, regime, ADX, ATR, rel_volume, RSI, distance-to-pivot, weekday):

- **AUC 0.728**, out-of-sample accuracy **66.5%** vs 53% base rate.
- **Well-calibrated**: predicts 87% → fills 78%; predicts 26% → fills 23%.
- Use `predict_proba`; only act when prob ≥ `ML_PROB_THRESHOLD` (default 0.65).
- Time-series split (train old, test recent) — never fit on future data.

## 4. What does NOT work (don't build on it)
- Predicting next-bar **direction** from indicators: AUC ≈ 0.50 (coin flip).
- Chasing high win-rate: focus on **expectancy** and **profit factor**, not win %.

## Default strategy summary (`gap_fill_fade`)
1. At open, compute gap + regime + pivots + ML fill-probability.
2. If `|gap| ≥ GAP_MIN_PCT` and fill-prob ≥ threshold and bucket ≠ LARGE:
   - gap up → SHORT toward prev_close; gap down → LONG toward prev_close.
   - stop = entry ± ATR×`ATR_STOP_MULT` (or beyond R1/S1); target = prev_close.
3. Exit on target / stop / time-stop / session square-off.
4. Skip or trade-with-trend on LARGE gaps.
