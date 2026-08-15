"""
config_secret.example.py  —  TEMPLATE (safe to commit; fill values in a real copy)

USAGE
-----
1. Copy this file to  config_secret.py   (that real file is git-ignored)
2. Fill in every value below
3. Never commit config_secret.py.  Keep it chmod 600.

The application does:  from config_secret import CFG
"""

CFG = {
    # ── run mode ──────────────────────────────────────────────
    "MODE": "paper",                 # "backtest" | "paper" | "live"
    "LIVE_TRADING_ENABLED": False,   # second guard; real orders only if True AND MODE=="live"
    "BROKER": "fyers",               # "fyers" | "dhan"

    # ── data (backtest source) ────────────────────────────────
    "TRADESTORE_ROOT": r"E:\TradeStore",
    "BACKTEST_START": "2018-01-01",
    "BACKTEST_END":   "2024-12-31",

    # ── universe ──────────────────────────────────────────────
    "SYMBOLS": ["NIFTY", "BANKNIFTY"],
    "ASSET":   "INDEX",              # EQ | INDEX | FUTURES | OPTIONS
    "TIMEFRAME": "minute",           # "minute" | "daily"

    # ── strategy params ───────────────────────────────────────
    "STRATEGY": "gap_fill_fade",
    "GAP_MIN_PCT": 0.15,
    "ML_PROB_THRESHOLD": 0.65,
    "ATR_STOP_MULT": 1.5,
    "RR_TARGET": 2.0,
    "TIME_STOP_BARS": 60,
    "SESSION_START": "09:15",
    "SESSION_END":   "15:20",

    # ── risk ──────────────────────────────────────────────────
    "CAPITAL": 500000,
    "RISK_PER_TRADE_PCT": 1.0,
    "MAX_OPEN_POSITIONS": 2,
    "MAX_DAILY_LOSS_PCT": 3.0,
    "LOT_SIZE": {"NIFTY": 75, "BANKNIFTY": 30},

    # ── Fyers credentials (broker = fyers) ────────────────────
    "FYERS": {
        "CLIENT_ID":    "",          # e.g. ABCD1234-100  (app_id)
        "SECRET_KEY":   "",
        "REDIRECT_URI": "http://127.0.0.1:5000",
        "FY_ID":        "",          # for TOTP headless auto-login
        "TOTP_KEY":     "",
        "PIN":          "",
        "ACCESS_TOKEN": "",          # refreshed daily / auto-generated
    },

    # ── Dhan credentials (broker = dhan) ──────────────────────
    "DHAN": {
        "CLIENT_ID":    "",
        "ACCESS_TOKEN": "",          # web.dhan.co -> DhanHQ APIs -> Access Token
    },

    # ── server / dashboard ────────────────────────────────────
    "API_HOST": "0.0.0.0",
    "API_PORT": 8070,                # avoid Chrome-blocked ports (NOT 5060/6000/6666)
    "API_TOKEN": "",                 # guards /flatten and /backtest

    # ── notifications (optional) ──────────────────────────────
    "TELEGRAM_BOT_TOKEN": "",
    "TELEGRAM_CHAT_ID":   "",
}
