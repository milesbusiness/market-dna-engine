# START HERE — Trading App build package (for Cursor)

This folder is a **complete, self-contained brief** to build one trading application.
Read the files in this order, then build.

## What to build
A **single Python file** `trading_app.py` that:
- **Backtests** a strategy on saved historical Parquet data, then
- **Trades live** via WebSocket from **Dhan** and **Fyers**,
- using the **same strategy code** in both modes,
- with **all secrets/config in a separate git-ignored file** (`config_secret.py`).

Default to **paper trading**. Real orders require two explicit switches (see spec).

## Read in this order
1. `TRADING_APP_SPEC.md` — the full build specification. This is the source of truth.
2. `DATA_MODEL.md` — exact Parquet schemas + folder layout the backtest reads.
3. `VALIDATED_EDGES.md` — the strategy logic that actually works (proven out-of-sample). Build the default strategy around this.
4. `reference/` — working Python that already implements the features, probabilities, validation, and backtest. **Port from this; don't reinvent.** See `reference/README.md`.
5. `config_secret.example.py` — the secrets/config template. App reads everything from here.
6. `requirements.txt` — dependencies.

## Deliverables Cursor should produce
- `trading_app.py` (single file, sectioned per spec §13)
- `config_secret.example.py` (copy/extend the one here)
- `requirements.txt`
- `.gitignore` (must ignore `config_secret.py`, `*_credentials.py`, `runtime/`, tokens)
- `README.md` (run + go-live instructions)

## Hard rules (from the spec, repeated because they matter)
- One deployable file. No hard-coded secrets or magic numbers — everything from `CFG`.
- Backtest signal code == live signal code (same function). Divergence here is the #1 failure mode.
- `MODE` defaults to `paper`; real money needs `MODE="live"` **and** `LIVE_TRADING_ENABLED=True`.
- Daily-loss kill-switch + intraday square-off + max-positions, all enforced.
- Broker SDK field names change — verify Fyers v3 and DhanHQ enums against current docs before live.

## The proven edge (build the default strategy on this)
- **Gap-fill fade**: small overnight gaps fill 60–74% of the time (stable every year) → fade them. Large gaps fill only 4–33% → never fade, trade with them or skip.
- **Pivot reach**: open above daily pivot reaches R1 ~78% (out-of-sample); below pivot reaches S1 ~78%.
- **ML gate**: XGBoost gap-fill probability (AUC 0.728, calibrated) — only act when probability ≥ threshold.
- Naive next-bar direction prediction does **not** work (AUC ≈ 0.50). Do not build on it.
