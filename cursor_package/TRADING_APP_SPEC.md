# Trading Application — Build Specification (for Cursor)

> Hand this file to Cursor as the source of truth. It describes a **single-file Python
> trading application** that runs in two modes — **BACKTEST** (on saved historical
> data) and **LIVE** (WebSocket from Dhan and Fyers) — with **all secrets/config in a
> separate secure file**. Build exactly to this spec. Default to PAPER trading; real
> order placement must be explicitly enabled by the user.

---

## 0. Goals & non-negotiables

1. **One deployable Python file** — `trading_app.py` contains the whole app (data, strategy, backtest engine, live engine, broker adapters, REST/dashboard). It must run on a plain Linux/Windows server with `python trading_app.py ...`.
2. **Secrets in a separate file** — `config_secret.py` (git-ignored) holds every credential, token, path, and tunable. `trading_app.py` imports from it and contains **no hard-coded secrets or magic numbers**.
3. **Two modes, same strategy code** — the exact same signal logic runs in backtest and live. Backtest feeds it historical bars; live feeds it WebSocket ticks aggregated into bars. This guarantees what you test is what you trade.
4. **Backtest first, then live** — workflow is: run backtest → review metrics → run live in PAPER → enable REAL only after sign-off.
5. **Safety by default** — `MODE=paper` default, hard daily loss limit, max positions, kill-switch. Real orders require `LIVE_TRADING_ENABLED=True` in the secret file.

---

## 1. File layout

```
trading_app.py          # the entire application (single file)
config_secret.py        # ALL secrets + config (git-ignored, chmod 600)
config_secret.example.py# committed template with blank values
requirements.txt
.gitignore              # MUST contain config_secret.py
README.md               # run instructions
runtime/                # created at runtime
  logs/                 # daily log files
  state/                # open positions, checkpoints (JSON)
  results/              # backtest reports (CSV/JSON/HTML)
```

`.gitignore` must include:
```
config_secret.py
runtime/
*.log
```

---

## 2. Secure config file — `config_secret.py`

Everything tunable or secret lives here. `trading_app.py` does `from config_secret import CFG`.
Provide `config_secret.example.py` (committed, blank) and the real `config_secret.py` (git-ignored).

```python
# config_secret.py  — NEVER commit this file
CFG = {
    # ── run mode ──────────────────────────────────────────────
    "MODE": "paper",            # "backtest" | "paper" | "live"
    "LIVE_TRADING_ENABLED": False,   # extra guard; real orders only if True AND MODE=="live"
    "BROKER": "fyers",          # "fyers" | "dhan"   (live data + order routing)

    # ── data (backtest) ───────────────────────────────────────
    "TRADESTORE_ROOT": r"E:\TradeStore",   # parquet store (see Data Layer)
    "BACKTEST_START": "2018-01-01",
    "BACKTEST_END":   "2024-12-31",

    # ── universe ──────────────────────────────────────────────
    "SYMBOLS": ["NIFTY", "BANKNIFTY"],     # what to trade/test
    "ASSET":   "INDEX",         # EQ | INDEX | FUTURES | OPTIONS
    "TIMEFRAME": "minute",      # bar size driver: "minute" | "daily"

    # ── strategy params (see Strategy section) ────────────────
    "STRATEGY": "gap_fill_fade",           # selectable strategy id
    "GAP_MIN_PCT": 0.15,        # ignore gaps smaller than this
    "ML_PROB_THRESHOLD": 0.65,  # only act when fill-prob >= this
    "ATR_STOP_MULT": 1.5,
    "RR_TARGET": 2.0,
    "TIME_STOP_BARS": 60,       # exit after N bars if neither hit
    "SESSION_START": "09:15",
    "SESSION_END":   "15:20",   # square off intraday before this

    # ── risk ──────────────────────────────────────────────────
    "CAPITAL": 500000,
    "RISK_PER_TRADE_PCT": 1.0,  # % of capital risked per trade
    "MAX_OPEN_POSITIONS": 2,
    "MAX_DAILY_LOSS_PCT": 3.0,  # kill-switch: stop trading for the day
    "LOT_SIZE": {"NIFTY": 75, "BANKNIFTY": 30},

    # ── Fyers credentials (broker = fyers) ────────────────────
    "FYERS": {
        "CLIENT_ID":    "XXXXXX-100",     # app_id
        "SECRET_KEY":   "",
        "REDIRECT_URI": "http://127.0.0.1:5000",
        "FY_ID":        "",               # for TOTP auto-login
        "TOTP_KEY":     "",
        "PIN":          "",
        "ACCESS_TOKEN": "",               # filled daily (or auto-generated)
    },

    # ── Dhan credentials (broker = dhan) ──────────────────────
    "DHAN": {
        "CLIENT_ID":    "",
        "ACCESS_TOKEN": "",               # from web.dhan.co -> DhanHQ -> Access Token
    },

    # ── server / dashboard ────────────────────────────────────
    "API_HOST": "0.0.0.0",
    "API_PORT": 8070,           # avoid Chrome-blocked ports (NOT 5060/6000/6666)

    # ── notifications (optional) ──────────────────────────────
    "TELEGRAM_BOT_TOKEN": "",
    "TELEGRAM_CHAT_ID":   "",
}
```

Rules for Cursor: read **every** runtime value from `CFG`. If a value isn't in `CFG`, add it there — do not inline it in `trading_app.py`.

---

## 3. Data layer (backtest source)

Historical data is pre-saved Parquet in `TRADESTORE_ROOT`. **Do not re-download.** Layout and schema (already standardised in this project — keep identical):

```
E:\TradeStore\
  NSE\EQ\daily\<SYMBOL>\<YEAR>.parquet
  NSE\EQ\minute\<SYMBOL>\<YEAR>.parquet
  NSE\INDEX\minute\<SYMBOL>\<YEAR>.parquet      # NIFTY, BANKNIFTY, FINNIFTY (2015→)
  NSE\NFO\FUTURES\{daily,minute}\<SYMBOL>\<YEAR>.parquet
  NSE\NFO\OPTIONS\{daily,minute}\<SYMBOL>\<YEAR>.parquet
  MCX\FUTURES\{minute,continuous}\<SYMBOL>\<YEAR>.parquet
```

Column schemas (every file conforms to one of these — column name is `date`, not `datetime`):

| Schema | Columns |
|---|---|
| Equity / Index | `date, open, high, low, close, volume, symbol, exchange, source` |
| Futures | `… , oi, expiry, settle, oi_change` added |
| Options | `… , strike, option_type` added |

- `date`: `YYYY-MM-DD HH:MM:SS`, IST, no tz suffix. Daily bars use `00:00:00`.
- `symbol`: root only (`RELIANCE`, `NIFTY`), no suffix.
- Loader: read with `pyarrow`; for speed on large scans, allow optional **DuckDB** (`read_parquet` glob) or **Polars**. Concatenate years, sort by `date`, dedup on the schema's identity key.

**Loader function** (in `trading_app.py`):
```python
def load_history(symbol, asset, timeframe, start, end) -> pd.DataFrame
```
Resamples minute→daily in-code when daily features are needed (no separate daily index files exist).

---

## 4. Strategy layer (the brain — identical in backtest & live)

Implement a **Strategy interface** so multiple strategies plug in:

```python
class Strategy:
    def warmup_bars(self) -> int: ...        # bars of history needed before first signal
    def on_bar(self, ctx) -> Signal | None:  # called per closed bar
        ...
```
`ctx` exposes the rolling bar DataFrame + precomputed features. `Signal` = `{side: LONG/SHORT, entry, stop, target, reason, confidence}`.

### 4.1 Feature engine (compute once per bar/day)
Port these from this project's `market_intel.py` (they are validated — see §4.4):

- **Regime** — 14-period ADX on daily candles → `TREND_UP / TREND_DOWN / RANGE / TRANSITION` (ADX>25 trend, <20 range).
- **Volatility** — daily ATR vs its 50-day average → `HIGH_VOL / LOW_VOL`.
- **Gap** — `gap_pct = (open/prev_close - 1)*100`; bucket → `FLAT / SMALL / MEDIUM / LARGE` × `UP/DOWN`.
- **Pivots** (from previous day H/L/C): `P=(H+L+C)/3, R1=2P-L, S1=2P-H, R2=P+(H-L), S2=P-(H-L)`.
- **PDH / PDL** — previous day high/low; **liquidity sweep** = price pokes beyond PDH/PDL then closes back inside.
- **Volume** — relative volume vs 20-day avg; volume spike flag (>2×).
- **Momentum** — RSI(14), MACD; simple divergence flags.

### 4.2 Default strategy: `gap_fill_fade` (the proven edge)
Logic:
1. At session open, compute today's gap and regime.
2. If `|gap_pct| >= GAP_MIN_PCT` **and** the gap-fill probability (historical table or ML, §4.4) `>= ML_PROB_THRESHOLD`:
   - **Gap up → SHORT** toward `prev_close` (target = prev_close, stop = entry + `ATR_STOP_MULT`×ATR or above R1).
   - **Gap down → LONG** toward `prev_close` (target = prev_close, stop below S1).
3. Exit on target / stop / `TIME_STOP_BARS` / `SESSION_END` (square off).
4. If gap is `LARGE` (historically runs, doesn't fill) → **skip or trade with the gap**, never fade.

### 4.3 Second strategy: `pivot_reach`
Open above pivot → bias long toward R1 (≈78% historical reach); open below pivot → bias short toward S1. Use as confirmation/filter for `gap_fill_fade`.

### 4.4 Conditional-probability + ML scoring
- Build the **gap-fill probability table** keyed by `(gap_bucket, regime)` from history at startup (backtest: from train window only; live: from the saved table — never recompute on future data).
- Optional **ML model** (XGBoost) predicting `prob_gap_fill` from features (gap_pct, regime, ATR, rel_volume, RSI, distance-to-pivot, weekday). Use `predict_proba`, time-series split, persist the trained model to `runtime/state/model_<symbol>.json`. Act only when prob ≥ threshold.

### 4.5 VALIDATED FINDINGS to encode as defaults (from this project's walk-forward, NIFTY 2015–2026)
| Edge | Result | Use |
|---|---|---|
| Open **above pivot → reaches R1** | 79% train / 78% test (STABLE) | strong, tradeable |
| Open **below pivot → reaches S1** | 77% / 81% (STABLE) | strong, tradeable |
| **SMALL_UP gap fades** | 60–74%, stable every year | core of `gap_fill_fade` |
| **LARGE gaps fill** | only 4–33% | do NOT fade large gaps |
| ML gap-fill predictor | AUC 0.728, 66.5% vs 53% base, calibrated | the probability gate |

---

## 5. Backtest engine

```python
def run_backtest(cfg) -> dict   # returns metrics + trade log; writes runtime/results/
```
- Iterate bars chronologically; call `strategy.on_bar` only on **closed** bars (no lookahead).
- Simulate entry at **next bar open** after a signal; check stop/target on each bar's high/low (assume stop-first if both hit in one bar — conservative).
- One position per symbol unless `MAX_OPEN_POSITIONS` allows more.
- Apply **costs**: brokerage + slippage (configurable bps) so results are realistic.
- **Walk-forward**: train probabilities/ML on `[start … split]`, test on `[split … end]`; report both. Reject edges that don't hold out-of-sample.

**Trade log columns**: `entry_date, exit_date, symbol, side, reason, entry, stop, target, exit, exit_reason(TARGET/STOP/TIME/EOD), qty, pnl, pnl_pct, R`.

**Metrics**: trades, win-rate, avg win/loss, expectancy, profit factor, total return, CAGR, annualised Sharpe, max drawdown, exposure, max consecutive losses — plus equity curve. Compare vs buy-&-hold and a random baseline. Output: CSV trade log + JSON summary + an HTML equity-curve chart in `runtime/results/`.

---

## 6. Live engine (WebSocket)

Same strategy, fed by live ticks aggregated into bars.

### 6.1 Flow
1. Authenticate broker (§7). Load instrument master / symbol→token map.
2. Subscribe to WebSocket for `CFG["SYMBOLS"]`.
3. **Tick → bar aggregator**: build `TIMEFRAME` bars (e.g. 1-min) from ticks (OHLCV per bucket). On each bar close, call `strategy.on_bar`.
4. On a `Signal`: size position (§8), then:
   - `MODE=="paper"` → record a simulated fill in `runtime/state/`, log it, notify.
   - `MODE=="live"` and `LIVE_TRADING_ENABLED` → place a real order via broker adapter; track it; manage stop/target with the broker (bracket/cover order or local monitoring).
5. Manage exits (target/stop/time/EOD square-off). Persist open positions to `runtime/state/positions.json` so a restart recovers state.
6. Enforce risk limits continuously (daily loss kill-switch → flatten + stop).

### 6.2 Robustness
- Auto-reconnect WebSocket with backoff; resubscribe on reconnect.
- Heartbeat / staleness check (no tick for N seconds → alert).
- Idempotent order handling (client order IDs) to avoid duplicates on reconnect.
- All times in IST; ignore ticks outside `SESSION_START..SESSION_END`.

---

## 7. Broker adapters (abstract interface, two implementations)

Define one interface, implement Fyers and Dhan:
```python
class Broker:
    def login(self): ...
    def instrument_token(self, symbol, asset) -> str: ...
    def stream(self, symbols, on_tick): ...          # opens websocket, calls on_tick(tick)
    def place_order(self, symbol, side, qty, order_type, price=None, sl=None, tp=None) -> order_id: ...
    def modify_order(self, order_id, **kw): ...
    def cancel_order(self, order_id): ...
    def positions(self) -> list: ...
```

### 7.1 Fyers (API v3) — `pip install fyers-apiv3`
- **Auth**: app_id (`CLIENT_ID`), `SECRET_KEY`, `REDIRECT_URI`; daily `ACCESS_TOKEN`. This project already has a TOTP headless-login flow (FY_ID + TOTP_KEY + PIN) — reuse it to auto-refresh `ACCESS_TOKEN` and cache for ~24h.
- **Data WebSocket**: `from fyers_apiv3.FyersWebsocket import data_ws` → `FyersDataSocket(access_token=f"{CLIENT_ID}:{ACCESS_TOKEN}", ...)`. Subscribe symbols like `NSE:NIFTY50-INDEX`, `NSE:SBIN-EQ`, `NFO:...`. Data types: `SymbolUpdate` (LTP/quote), `DepthUpdate`.
- **Orders**: `from fyers_apiv3 import fyersModel`; `fyers.place_order({...})` with `symbol, qty, type(1=limit,2=market), side(1=buy,-1=sell), productType(INTRADAY/MARGIN), limitPrice, stopLoss, takeProfit}`. Bracket orders supported.
- Verify exact field names/enums against current Fyers v3 docs (myapi.fyers.in/docsv3) — APIs change.

### 7.2 Dhan (DhanHQ v2) — `pip install dhanhq`
- **Auth**: `CLIENT_ID` + `ACCESS_TOKEN` (generate at web.dhan.co → DhanHQ APIs → Access Token; long-lived). `dhan = dhanhq(CLIENT_ID, ACCESS_TOKEN)`.
- **Instrument master**: download Dhan scrip master CSV → map `symbol`→`security_id` + `exchange_segment` (e.g. `NSE_EQ`, `NSE_FNO`, `IDX_I`).
- **Live feed**: `from dhanhq import marketfeed` → `marketfeed.DhanFeed(CLIENT_ID, ACCESS_TOKEN, instruments, subscription_code)`. Packet types: Ticker (LTP), Quote, Full (with depth). Instruments = list of `(exchange_segment, security_id, feed_type)`.
- **Orders**: `dhan.place_order(security_id, exchange_segment, transaction_type=dhan.BUY, quantity, order_type=dhan.MARKET, product_type=dhan.INTRA, price=0)`. Supports super/bracket orders.
- Verify field names/enums against current DhanHQ docs (dhanhq.co/docs) — APIs change.

> Cursor: keep all broker-specific symbol strings and enums in small mapping dicts at the top of each adapter, so switching brokers is config-only.

---

## 8. Risk & position sizing

- Position size = floor( (CAPITAL × RISK_PER_TRADE_PCT/100) / (per-unit stop distance) ), rounded to `LOT_SIZE` multiples.
- Block new entries when: open positions ≥ `MAX_OPEN_POSITIONS`, or day P&L ≤ −`MAX_DAILY_LOSS_PCT`×CAPITAL (kill-switch: flatten all, stop for the day).
- Hard square-off all intraday positions at `SESSION_END`.
- Never exceed available margin (query broker before placing live orders).

---

## 9. Dashboard / REST API (FastAPI, same single file)

Expose on `API_PORT` (use **8070**, not a Chrome-blocked port like 5060/6000):
- `GET /` → minimal HTML dashboard: mode, P&L today, open positions, recent signals, equity curve.
- `GET /status` → JSON: mode, broker, connected, day P&L, positions, kill-switch state.
- `GET /signals` → recent signals/trades.
- `POST /flatten` → emergency square-off (auth-guarded).
- `POST /backtest` → run a backtest with given params, return metrics.
- `GET /predict?symbol=NIFTY` → today's setup + gap-fill probability + recommended action (port from this project's `market_api.py`).

Serve the dashboard HTML **from the server** (so users open `http://host:8070`, never a `file://` path).

---

## 10. Logging, state, observability

- Daily rotating log file in `runtime/logs/` (file + console). Log every signal, order, fill, exit, error, and risk event.
- Persist open positions + day P&L to `runtime/state/` on every change; reload on startup (crash recovery).
- Optional Telegram push on entry/exit/kill-switch (`TELEGRAM_*` in CFG).

---

## 11. CLI

```bash
python trading_app.py backtest                 # uses CFG dates/symbols
python trading_app.py backtest --symbol NIFTY --start 2020-01-01 --end 2023-12-31
python trading_app.py paper                    # live data, simulated orders
python trading_app.py live                     # real orders (only if LIVE_TRADING_ENABLED)
python trading_app.py serve                    # dashboard/API only
```
`MODE` in CFG is the default; the CLI verb overrides it.

---

## 12. requirements.txt

```
pandas
numpy
pyarrow
duckdb
polars
scikit-learn
xgboost
fastapi
uvicorn
fyers-apiv3
dhanhq
websocket-client
python-dateutil
pytz
requests
```

---

## 13. Single-file structure (sections inside `trading_app.py`)

```
1.  imports + load CFG from config_secret
2.  logging / paths setup
3.  DATA LAYER        — load_history(), resample, feature engine
4.  STRATEGY LAYER    — Strategy base + gap_fill_fade + pivot_reach + prob table + ML
5.  BACKTEST ENGINE   — run_backtest(), metrics, walk-forward, report writers
6.  BROKER ADAPTERS   — Broker base, FyersBroker, DhanBroker
7.  LIVE ENGINE       — tick→bar aggregator, event loop, risk manager, order mgmt
8.  RISK MANAGER      — sizing, limits, kill-switch
9.  REST/DASHBOARD    — FastAPI app + HTML
10. CLI main()        — dispatch backtest/paper/live/serve
```
Keep it one file, but clearly sectioned with comment banners. It must be importable (`if __name__ == "__main__"`).

---

## 14. Build & go-live checklist (for Cursor to follow + user to verify)

1. Generate `trading_app.py` + `config_secret.example.py` + `requirements.txt` + `.gitignore` + `README.md`.
2. `pip install -r requirements.txt`.
3. Fill `config_secret.py` from the example (never commit it).
4. **Backtest** `gap_fill_fade` on NIFTY/BankNifty; confirm metrics match the validated edges (§4.5) and beat costs.
5. Run **walk-forward**; only keep strategies/params that are STABLE out-of-sample.
6. Run **paper** for ≥1–2 weeks; confirm live signals match backtest logic and fills are realistic.
7. Only then set `MODE="live"` + `LIVE_TRADING_ENABLED=True`, start with **1 lot** and a tight `MAX_DAILY_LOSS_PCT`.
8. Monitor via dashboard; keep `/flatten` reachable.

---

## 15. Security requirements (strict)

- All credentials/tokens/paths live **only** in `config_secret.py`; it is git-ignored and should be `chmod 600`.
- No secrets in logs, in the dashboard, in URLs, or in committed code.
- `LIVE_TRADING_ENABLED` is a second switch beyond `MODE`; real money never trades unless both are set.
- Validate broker tokens at startup; fail safe (refuse to start live) if missing/expired.
- The dashboard's `POST /flatten` and `/backtest` should require a token (also in CFG).

---

## 16. Notes / honesty for the implementer

- The **edge is in the gap-fill fade + pivot reach with the probability gate**, validated out-of-sample. Naive next-bar direction prediction did **not** work (AUC ≈ 0.50) — do not build the strategy around that.
- Broker SDK signatures change; treat §7 as guidance and verify enums/fields against the **current** Fyers v3 and DhanHQ docs before live use.
- Keep backtest and live signal code literally the same function — divergence between them is the #1 cause of "works in backtest, fails live".
```
