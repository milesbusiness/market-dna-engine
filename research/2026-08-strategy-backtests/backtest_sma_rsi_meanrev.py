"""
Prompt 6: 200 SMA + RSI(14) Mean Reversion, Nifty50 stocks, daily, cash equity.

Entry: close > 200 SMA (uptrend filter) AND RSI(14) crosses back above 30
       (was <30 yesterday, >=30 today) -> buy next-day open.
Exit:  RSI >= 60 (target) OR -5% stop-loss OR 15-trading-day time stop,
       whichever comes first, using close-to-close (next available trading day's
       close after the trigger bar, evaluated day by day).
Universe: Nifty50 (approximate current-ish list -- exact constituents may have
          drifted since this list was authored; using well-known standard set).
Period: full available equity daily history per symbol.
"""
import duckdb
import pandas as pd
import numpy as np
import os

NIFTY50 = ["ADANIENT","ADANIPORTS","APOLLOHOSP","ASIANPAINT","AXISBANK","BAJAJ-AUTO",
"BAJFINANCE","BAJAJFINSV","BEL","BHARTIARTL","CIPLA","COALINDIA","DRREDDY","EICHERMOT",
"GRASIM","HCLTECH","HDFCBANK","HDFCLIFE","HEROMOTOCO","HINDALCO","HINDUNILVR","ICICIBANK",
"ITC","INDUSINDBK","INFY","JSWSTEEL","KOTAKBANK","LT","M&M","MARUTI","NTPC","NESTLEIND",
"ONGC","POWERGRID","RELIANCE","SBILIFE","SHRIRAMFIN","SBIN","SUNPHARMA","TCS","TATACONSUM",
"TATAMOTORS","TATASTEEL","TECHM","TITAN","TRENT","ULTRACEMCO","WIPRO","LTIM","BRITANNIA"]

eq_base = r'E:\TradeStore\NSE\EQ\daily'
avail = os.listdir(eq_base)
universe = [s for s in NIFTY50 if s in avail]
print(f"Universe: {len(universe)}/{len(NIFTY50)} Nifty50 symbols found in store")
missing = [s for s in NIFTY50 if s not in avail]
if missing:
    print("Not found (possibly under a different ticker):", missing)

con = duckdb.connect()

def rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1/period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

all_trades = []
for sym in universe:
    glob = eq_base.replace('\\','/') + f'/{sym}/*.parquet'
    df = con.execute(f"""
        SELECT date::DATE AS d, open, high, low, close
        FROM read_parquet('{glob}', union_by_name=true)
        QUALIFY ROW_NUMBER() OVER (PARTITION BY date::DATE ORDER BY date) = 1
        ORDER BY d
    """).df()
    if len(df) < 220:
        continue
    df['sma200'] = df['close'].rolling(200).mean()
    df['rsi14'] = rsi(df['close'], 14)
    df['rsi_prev'] = df['rsi14'].shift(1)
    df['signal'] = (df['close'] > df['sma200']) & (df['rsi_prev'] < 30) & (df['rsi14'] >= 30)

    closes = df['close'].values
    opens = df['open'].values
    lows = df['low'].values
    dates = df['d'].values
    sig_idx = np.where(df['signal'].values)[0]

    for i in sig_idx:
        entry_i = i + 1
        if entry_i >= len(df):
            continue
        entry_price = opens[entry_i]
        stop_price = entry_price * 0.95
        exit_price, exit_reason, exit_i = None, None, None
        for j in range(entry_i, min(entry_i + 15, len(df))):
            rsi_j = df['rsi14'].values[j]
            # intraday stop: if the day's LOW breached the stop, assume filled
            # at the stop price (not the close) -- catches gap-through-stop
            # days that a close-only check would miss entirely.
            if lows[j] <= stop_price:
                exit_price, exit_reason, exit_i = stop_price, 'SL', j
                break
            if rsi_j >= 60:
                exit_price, exit_reason, exit_i = closes[j], 'TARGET', j
                break
        if exit_price is None:
            exit_i = min(entry_i + 14, len(df) - 1)
            exit_price, exit_reason = closes[exit_i], 'TIME'
        pnl_pct = (exit_price - entry_price) / entry_price * 100
        all_trades.append((sym, dates[entry_i], dates[exit_i], entry_price, exit_price, pnl_pct, exit_reason))

trades = pd.DataFrame(all_trades, columns=['symbol','entry_date','exit_date','entry_price','exit_price','pnl_pct','exit_reason'])
print(f"\nTotal trades: {len(trades)}")
print(f"Win rate: {(trades['pnl_pct']>0).mean()*100:.2f}%")
print(f"Avg P&L per trade: {trades['pnl_pct'].mean():+.2f}%")
print(f"Avg winner: {trades[trades['pnl_pct']>0]['pnl_pct'].mean():+.2f}%")
print(f"Avg loser:  {trades[trades['pnl_pct']<=0]['pnl_pct'].mean():+.2f}%")
print(f"Profit factor: {trades[trades['pnl_pct']>0]['pnl_pct'].sum() / -trades[trades['pnl_pct']<=0]['pnl_pct'].sum():.2f}")
print(f"\nExit reason breakdown:")
print(trades.groupby('exit_reason')['pnl_pct'].agg(['count','mean']))

trades.to_parquet(r'C:\Users\Dilip\AppData\Local\Temp\claude\F--Trade\370014c6-f313-458c-bc9f-77090ee23270\scratchpad\sma_rsi_trades.parquet')
