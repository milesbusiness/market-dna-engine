# Trading App — README

A single-file Python trading application that **backtests on saved historical data**
and **trades live via Dhan / Fyers WebSocket**. All secrets live in a separate,
git-ignored config file. Build spec: see `TRADING_APP_SPEC.md`.

> Default mode is **paper** (no real orders). Real trading needs two switches on.

---

## 1. Setup

```bash
pip install -r requirements.txt

cp config_secret.example.py config_secret.py      # Windows: copy ...
#   then edit config_secret.py with your real keys
```

`config_secret.py` is git-ignored. Never commit it. On Linux: `chmod 600 config_secret.py`.

---

## 2. Run

```bash
# Backtest on saved parquet history
python trading_app.py backtest
python trading_app.py backtest --symbol NIFTY --start 2020-01-01 --end 2023-12-31

# Paper trading — live data, simulated fills (safe)
python trading_app.py paper

# Live trading — REAL orders (requires MODE="live" AND LIVE_TRADING_ENABLED=True)
python trading_app.py live

# Dashboard / API only
python trading_app.py serve
# open http://<host>:8070
```

---

## 3. Go-live order (do not skip)

1. **Backtest** → review metrics in `runtime/results/`. Must beat costs.
2. **Walk-forward** → keep only edges stable out-of-sample.
3. **Paper** for 1–2 weeks → live signals must match backtest logic.
4. Flip `MODE="live"` + `LIVE_TRADING_ENABLED=True`, start with **1 lot**, tight daily loss cap.
5. Monitor the dashboard; keep `POST /flatten` reachable for emergency square-off.

---

## 4. Safety

- Two switches gate real money: `MODE=="live"` **and** `LIVE_TRADING_ENABLED==True`.
- Daily-loss kill-switch flattens and stops for the day at `MAX_DAILY_LOSS_PCT`.
- Intraday square-off at `SESSION_END`.
- No secrets in logs, URLs, or the dashboard.

---

## 5. Files

| File | Purpose |
|---|---|
| `trading_app.py` | The whole app (data, strategy, backtest, live, brokers, API) |
| `config_secret.py` | Your secrets + config (git-ignored) |
| `config_secret.example.py` | Blank template (committed) |
| `TRADING_APP_SPEC.md` | Full build specification |
| `requirements.txt` | Dependencies |
| `runtime/` | Logs, state, backtest results (created at runtime) |

---

## 6. The edge (validated on NIFTY 2015–2026, walk-forward)

- **Gap-fill fade** — small gaps fill 60–74% (stable every year); large gaps do NOT fade.
- **Pivot reach** — open above pivot reaches R1 ~78% out-of-sample; below pivot reaches S1 ~78%.
- **ML gap-fill gate** — AUC 0.728, calibrated; only act when fill-probability ≥ threshold.
- Naive next-bar direction prediction did **not** work — the strategy is built on structure, not indicators.
