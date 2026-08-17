"""
Backtest v2: cross-sectional ranking strategy.

Each trading day, among the F&O stock universe:
  - Rank all stocks by (09:15 open vs. previous day's close) % change.
  - Bottom 3 (biggest losers at the open) = SELL candidates,
    but only if the 09:15 candle itself is RED (close_915 < open_915).
  - Top 3 (biggest gainers at the open) = BUY candidates,
    but only if the 09:15 candle itself is GREEN (close_915 > open_915).
  - Outcome: does the move continue to 09:30?
      SELL success = close_930 < open_915
      BUY  success = close_930 > open_915

No fixed volume threshold this time -- "top 3" ranking replaces it.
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
print(f"Universe: {len(universe)} F&O symbols")

frames = []
for i, sym in enumerate(universe):
    min_glob = eq_min_base.replace('\\','/') + f'/{sym}/*.parquet'
    daily_glob = eq_daily_base.replace('\\','/') + f'/{sym}/*.parquet'
    try:
        q = f"""
        WITH m AS (
            SELECT date::DATE AS d, date, open, close FROM read_parquet('{min_glob}', union_by_name=true)
        ),
        o915 AS (SELECT d, open AS open_915, close AS close_915 FROM m WHERE strftime(date,'%H:%M')='09:15'),
        o916 AS (SELECT d, open AS open_916 FROM m WHERE strftime(date,'%H:%M')='09:16'),
        c930 AS (SELECT d, close AS close_930 FROM m WHERE strftime(date,'%H:%M')='09:30'),
        daily AS (SELECT date::DATE AS d, close AS c FROM read_parquet('{daily_glob}', union_by_name=true)),
        joined AS (
            SELECT o.d, o.open_915, o.close_915, o916.open_916, c.close_930,
                   LAG(dl.c) OVER (ORDER BY o.d) AS prev_close
            FROM o915 o JOIN o916 USING(d) JOIN c930 c USING(d) JOIN daily dl USING(d)
        )
        SELECT d, open_915, close_915, open_916, close_930, prev_close
        FROM joined WHERE prev_close IS NOT NULL
        """
        df = con.execute(q).df()
        if len(df) == 0:
            continue
        df['symbol'] = sym
        frames.append(df)
    except Exception:
        continue
    if (i+1) % 50 == 0:
        print(f"  {i+1}/{len(universe)} symbols loaded")

all_df = pd.concat(frames, ignore_index=True)
print(f"Total (date,symbol) rows: {len(all_df)}")

all_df['pct_change'] = (all_df['open_915'] - all_df['prev_close']) / all_df['prev_close'] * 100
all_df['red']   = all_df['close_915'] < all_df['open_915']
all_df['green'] = all_df['close_915'] > all_df['open_915']

# rank per day
all_df['rank_asc']  = all_df.groupby('d')['pct_change'].rank(method='first', ascending=True)   # 1=biggest loser
all_df['rank_desc'] = all_df.groupby('d')['pct_change'].rank(method='first', ascending=False)  # 1=biggest gainer

sell = all_df[(all_df['rank_asc'] <= 3) & (all_df['red'])].copy()
buy  = all_df[(all_df['rank_desc'] <= 3) & (all_df['green'])].copy()

sell['success'] = sell['close_930'] < sell['open_916']
buy['success']  = buy['close_930']  > buy['open_916']

print(f"\nSELL (top-3 loser + red candle): n={len(sell)}  success_rate={sell['success'].mean()*100:.2f}%")
print(f"BUY  (top-3 gainer + green candle): n={len(buy)}  success_rate={buy['success'].mean()*100:.2f}%")

combined = pd.concat([sell.assign(side='SELL'), buy.assign(side='BUY')])
print(f"\nCOMBINED: n={len(combined)}  success_rate={combined['success'].mean()*100:.2f}%")

sell.to_parquet(r'C:\Users\Dilip\AppData\Local\Temp\claude\F--Trade\370014c6-f313-458c-bc9f-77090ee23270\scratchpad\top3_sell_signals.parquet')
buy.to_parquet(r'C:\Users\Dilip\AppData\Local\Temp\claude\F--Trade\370014c6-f313-458c-bc9f-77090ee23270\scratchpad\top3_buy_signals.parquet')

# breakdown by rank (is rank #1 loser/gainer different from #2/#3?)
print("\n--- SELL by rank ---")
print(sell.groupby('rank_asc')['success'].agg(['count','mean']))
print("\n--- BUY by rank ---")
print(buy.groupby('rank_desc')['success'].agg(['count','mean']))
