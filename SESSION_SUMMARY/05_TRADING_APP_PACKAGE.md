# Topic 5 — Trading App Package (for Cursor)

Package folder: `F:\Trade\cursor_package\` — hand this whole folder to Cursor.

## Goal
A **single-file** Python trading app (`trading_app.py`) that **backtests** on saved
Parquet history then **trades live** via **Dhan + Fyers WebSocket**, with **all secrets
in a separate git-ignored file**. Same strategy code in both modes. Paper by default.

## Package contents
```
cursor_package/
├── 00_START_HERE.md          # build brief + reading order for Cursor
├── TRADING_APP_SPEC.md       # full specification (source of truth)
├── DATA_MODEL.md             # Parquet schemas + folder layout
├── VALIDATED_EDGES.md        # the strategy logic that works
├── config_secret.example.py  # secrets/config template
├── requirements.txt
└── reference/                # WORKING code to port (not reinvent)
    ├── README.md             # maps each file to spec sections
    ├── market_intel.py       # feature engine + probabilities (the heart)
    ├── market_validate.py    # walk-forward validation
    ├── market_ml.py          # XGBoost gap-fill predictor
    ├── market_backtest.py    # backtest loop + metrics
    ├── market_trades.py      # trade simulator / trade log
    └── market_analysis.py    # indicator library
```
121 KB, verified no real secrets inside.

## Architecture the spec mandates
- **One file** `trading_app.py`, sectioned: data → strategy → backtest → brokers → live → risk → API → CLI.
- **`config_secret.py`** holds every credential + tunable (git-ignored). App reads `CFG` only; no hard-coded values.
- **Modes**: `backtest` | `paper` | `live`. CLI: `python trading_app.py {verb}`.
- **Two safety switches**: real orders need `MODE="live"` AND `LIVE_TRADING_ENABLED=True`.
- **Risk**: position sizing, daily-loss kill-switch, max positions, intraday square-off.
- **Brokers**: abstract `Broker` interface; `FyersBroker` (fyers-apiv3) + `DhanBroker` (dhanhq) with WebSocket feed + order routing.
- **Dashboard/API**: FastAPI on port 8070 (not a Chrome-blocked port).

## Default strategy (built on validated edges)
`gap_fill_fade` — fade small overnight gaps toward prev close, gated by the ML
gap-fill probability (≥ threshold), never fade LARGE gaps. `pivot_reach` as filter/target.

## Broker integration notes (verify against current docs)
- **Fyers v3** (`fyers-apiv3`): app_id + secret + daily access token (TOTP auto-login already exists in this project). Data WebSocket `FyersDataSocket`; orders via `fyersModel.place_order`.
- **Dhan** (`dhanhq`): client_id + access token (from web.dhan.co). Live `marketfeed.DhanFeed` by security_id + exchange_segment; orders via `dhan.place_order`. Needs Dhan scrip master for symbol→security_id.

## Go-live order (in the spec + README)
backtest → walk-forward → paper (1–2 weeks) → live with 1 lot + tight daily loss cap → monitor dashboard, keep `/flatten` reachable.

## Related committed-safe files in repo root
- `TRADING_APP_SPEC.md`, `TRADING_APP_README.md`, `config_secret.example.py`
- `.gitignore` updated to ignore `config_secret.py`, `*_credentials.py`, `runtime/`, tokens

## Open items
- [ ] Open `cursor_package/` in Cursor; instruct: "Read 00_START_HERE.md, build trading_app.py per spec"
- [ ] After Cursor builds it: fill `config_secret.py`, run backtest, then paper, then live
- [ ] Confirm Fyers v3 + DhanHQ field names/enums against current docs before live
