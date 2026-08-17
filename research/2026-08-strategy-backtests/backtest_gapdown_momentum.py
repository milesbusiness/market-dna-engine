"""
Backtest: gap-down + high-volume open -> does the decline continue to 9:30?

Rule tested:
  1. "Weak opening" = today's 09:15 candle OPEN < yesterday's daily CLOSE (gap down)
  2. "High volume"   = today's 09:15 candle VOLUME > 2x the symbol's trailing
                       20-day average 09:15-candle volume
  3. Outcome tested  = does the down-move continue to 9:30?
                       success = 09:30 candle CLOSE < 09:15 candle OPEN

Universe: the 413 F&O-eligible stock tickers that have both options AND equity
minute data (same universe established earlier this session).
"""
import duckdb
import pandas as pd
import os

con = duckdb.connect()

opt_base = r'E:\TradeStore\NSE\NFO\OPTIONS\daily'
eq_min_base = r'E:\TradeStore\NSE\EQ\minute'
eq_daily_base = r'E:\TradeStore\NSE\EQ\daily'

idx_names = {'NIFTY','BANKNIFTY','FINNIFTY','MIDCPNIFTY','NIFTYWK','BANKNIFTYWK','SENSEX','BANKEX',
             'CNXINFRA','CNXIT','CNXPSE','FTSE100','MINIFTY','NFTYMCAP50','NIFTYCPSE','NIFTYFPI',
             'NIFTYINFRA','NIFTYIT','NIFTYMID50','NIFTYNXT50','NIFTYPSE','S&P500'}
opt_underlyings = set(d for d in os.listdir(opt_base) if os.path.isdir(os.path.join(opt_base,d)) and d not in idx_names)
eq_min_symbols = set(os.listdir(eq_min_base))
eq_daily_symbols = set(os.listdir(eq_daily_base))
universe = sorted(opt_underlyings & eq_min_symbols & eq_daily_symbols)
print(f"Universe: {len(universe)} symbols")

results = []
for i, sym in enumerate(universe):
    min_glob = eq_min_base.replace('\\','/') + f'/{sym}/*.parquet'
    daily_glob = eq_daily_base.replace('\\','/') + f'/{sym}/*.parquet'

    try:
        q = f"""
        WITH m AS (
            SELECT date::DATE AS d, date, open, close, volume
            FROM read_parquet('{min_glob}', union_by_name=true)
        ),
        o915 AS (
            SELECT d, open AS open_915, volume AS vol_915
            FROM m WHERE strftime(date,'%H:%M') = '09:15'
        ),
        c930 AS (
            SELECT d, close AS close_930
            FROM m WHERE strftime(date,'%H:%M') = '09:30'
        ),
        daily AS (
            SELECT date::DATE AS d, close AS prev_close_raw
            FROM read_parquet('{daily_glob}', union_by_name=true)
        ),
        joined AS (
            SELECT o.d, o.open_915, o.vol_915, c.close_930,
                   LAG(dl.prev_close_raw) OVER (ORDER BY o.d) AS prev_close,
                   AVG(o.vol_915) OVER (ORDER BY o.d ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING) AS avg_vol_20
            FROM o915 o
            JOIN c930 c USING(d)
            JOIN daily dl USING(d)
        )
        SELECT d, open_915, prev_close, vol_915, avg_vol_20, close_930
        FROM joined
        WHERE prev_close IS NOT NULL AND avg_vol_20 IS NOT NULL
          AND open_915 < prev_close                -- weak/gap-down open
          AND vol_915 > 2 * avg_vol_20              -- high volume
        """
        df = con.execute(q).df()
        if len(df) == 0:
            continue
        df['symbol'] = sym
        df['success'] = df['close_930'] < df['open_915']
        results.append(df)
    except Exception as e:
        continue

    if (i+1) % 50 == 0:
        print(f"  {i+1}/{len(universe)} symbols scanned, {sum(len(r) for r in results)} signals so far")

all_df = pd.concat(results, ignore_index=True) if results else pd.DataFrame()
print(f"\nTotal qualifying signals: {len(all_df)}")
if len(all_df):
    print(f"Success rate (down-continuation to 9:30): {all_df['success'].mean()*100:.2f}%")
    print(f"Symbols with at least one signal: {all_df['symbol'].nunique()}")
    all_df.to_parquet(r'C:\Users\Dilip\AppData\Local\Temp\claude\F--Trade\370014c6-f313-458c-bc9f-77090ee23270\scratchpad\gapdown_signals.parquet')
