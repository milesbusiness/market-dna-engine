# Topic 4 — Market Internals / Intelligence Engine

All code: `F:\Trade\marketanalysis\`. **This is where the real edge lives.**

## What it is
A market-STRUCTURE engine (not naive indicators). It tags every day with regime, gap,
pivots, sweeps, volume, and turns 10 years of history into **conditional probabilities**,
validated out-of-sample, served as a plain report + ML probability + REST API + dashboard.

## Modules
| File | Role |
|---|---|
| `market_intel.py` | Feature engine + conditional probability tables + plain morning report |
| `market_validate.py` | Walk-forward validation (train old years, test recent) → STABLE/DRIFTING/UNSTABLE |
| `market_ml.py` | XGBoost gap-fill predictor (`predict_proba`, time-series split, calibration) |
| `market_duck.py` | DuckDB SQL layer over the Parquet store (same stats in pure SQL) |
| `market_api.py` + `static/intel.html` | FastAPI server + clean dashboard (port 8060) |

## Features computed per day
- **Regime**: 14-ADX → TREND_UP / TREND_DOWN / RANGE / TRANSITION
- **Volatility**: ATR vs 50-day avg → HIGH_VOL / LOW_VOL
- **Gap**: gap% + bucket (SMALL/MEDIUM/LARGE × UP/DOWN); did it fill intraday
- **Pivots**: P, R1, R2, S1, S2 from previous day; reach probabilities
- **PDH/PDL liquidity sweeps**: poke beyond yesterday's high/low then close back inside
- **Volume**: relative volume vs 20-day avg, spike flag
- **Momentum**: RSI, simple divergence flags

## VALIDATED EDGES (NIFTY 2015–2026, walk-forward)
| Edge | Train | Test | Verdict |
|---|---|---|---|
| Open above pivot → reaches R1 | 79.1% | 78.3% | **STABLE** |
| Open below pivot → reaches S1 | 77.1% | 81.4% | **STABLE** |
| SMALL_UP gap fades | 67.5% | 61.0% | **STABLE** (every year 57–86%) |
| LARGE gaps fill | 4–33% | — | gaps RUN — never fade |
| ML gap-fill predictor | — | **AUC 0.728, 66.5% vs 53% base, calibrated** | **REAL EDGE** |

These are the opposite of indicator-chasing — they're structural and they hold up.

## How to run
```powershell
cd F:\Trade\marketanalysis
python market_intel.py NIFTY              # plain morning report
python market_intel.py NIFTY --tables     # full gap-fill probability table
python market_validate.py NIFTY           # which edges hold out-of-sample
python market_ml.py NIFTY --today         # ML gap-fill probability for latest day
python market_duck.py --gaps NIFTY        # same stats in pure SQL
python market_api.py                      # dashboard + API on port 8060
```

## Dashboard
`http://localhost:8060` (Chrome-safe port — note: 5060 is BLOCKED by Chrome, `ERR_UNSAFE_PORT`).
Shows: recommended action, gap-fill gauges (history vs ML), the setup in plain words,
pivot ladder, gap-fill bar chart, and a walk-forward "are these edges real?" table.
API: `/predict`, `/report`, `/validate`, `/tables`, `/docs`.

## Sample `/predict` output
```json
{ "symbol":"NIFTY","gap_pct":0.27,"regime":"TRANSITION",
  "prob_gap_fill_historical":0.687,"prob_gap_fill_ml":0.816,"ml_test_auc":0.728,
  "recommended_action":"fade the gap: short toward 23416.55, stop above R1 23505.47" }
```

## Data coverage
NIFTY minute 2015–2026, BankNifty/FinNifty 2015–2023 (index minute). No daily index
files — daily bars are resampled from minute in-code.

## Open items
- [ ] Extend to stocks (needs equity intraday in the store)
- [ ] Add PDH/PDL liquidity-sweep stats into the dashboard
- [ ] Add Monte-Carlo / more folds to validation
- [ ] Feed today's live data each morning for a real pre-market report
