"""
Hilega Milega, INTRADAY version: Opening-Range Breakout continuation.

Opening range (OR) = high/low of 09:15-09:29 (first 15 minutes).
Breakout = first candle after 09:30 whose CLOSE is outside the OR
  -> LONG if close > OR_high, SHORT if close < OR_low
Continuation test = does price keep moving in that direction to EOD (15:29 close)?
  LONG success  = close_1529 > breakout_close
  SHORT success = close_1529 < breakout_close

Tested on: (a) the 361-symbol F&O stock universe, (b) NIFTY + BANKNIFTY index.
"""
import duckdb
import pandas as pd
import os

con = duckdb.connect()

def orb_test(glob, label):
    q = f"""
    WITH m AS (
        SELECT date::DATE AS d, date, open, high, low, close FROM read_parquet('{glob}', union_by_name=true)
    ),
    orange AS (
        SELECT d, MAX(high) AS or_high, MIN(low) AS or_low
        FROM m WHERE strftime(date,'%H:%M') BETWEEN '09:15' AND '09:29'
        GROUP BY d
    ),
    after AS (
        SELECT m.d, m.date, m.close,
               orange.or_high, orange.or_low
        FROM m JOIN orange USING(d)
        WHERE strftime(m.date,'%H:%M') > '09:30'
    ),
    breakout AS (
        SELECT d, date AS bo_time, close AS bo_close,
               CASE WHEN close > or_high THEN 'LONG' WHEN close < or_low THEN 'SHORT' END AS direction,
               ROW_NUMBER() OVER (PARTITION BY d ORDER BY date) AS rn
        FROM after
        WHERE close > or_high OR close < or_low
    ),
    first_bo AS (
        SELECT * FROM breakout WHERE rn = 1
    ),
    eod AS (
        SELECT d, close AS close_1529
        FROM m WHERE strftime(date,'%H:%M') = '15:29'
    )
    SELECT f.d, f.direction, f.bo_close, e.close_1529
    FROM first_bo f JOIN eod e USING(d)
    """
    try:
        return con.execute(q).df()
    except Exception as e:
        return None

# --- Stock universe ---
opt_base = r'E:\TradeStore\NSE\NFO\OPTIONS\daily'
eq_min_base = r'E:\TradeStore\NSE\EQ\minute'
idx_names = {'NIFTY','BANKNIFTY','FINNIFTY','MIDCPNIFTY','NIFTYWK','BANKNIFTYWK','SENSEX','BANKEX',
             'CNXINFRA','CNXIT','CNXPSE','FTSE100','MINIFTY','NFTYMCAP50','NIFTYCPSE','NIFTYFPI',
             'NIFTYINFRA','NIFTYIT','NIFTYMID50','NIFTYNXT50','NIFTYPSE','S&P500'}
opt_underlyings = set(d for d in os.listdir(opt_base) if os.path.isdir(os.path.join(opt_base,d)) and d not in idx_names)
eq_min_symbols = set(os.listdir(eq_min_base))
universe = sorted(opt_underlyings & eq_min_symbols)
print(f"Stock universe: {len(universe)}")

all_res = []
for i, sym in enumerate(universe):
    glob = eq_min_base.replace('\\','/') + f'/{sym}/*.parquet'
    df = orb_test(glob, sym)
    if df is not None and len(df):
        df['symbol'] = sym
        all_res.append(df)
    if (i+1) % 100 == 0:
        print(f"  {i+1}/{len(universe)} symbols done")

stock_res = pd.concat(all_res, ignore_index=True)
stock_res['success'] = ((stock_res['direction']=='LONG') & (stock_res['close_1529']>stock_res['bo_close'])) | \
                        ((stock_res['direction']=='SHORT') & (stock_res['close_1529']<stock_res['bo_close']))
stock_res.to_parquet(r'C:\Users\Dilip\AppData\Local\Temp\claude\F--Trade\370014c6-f313-458c-bc9f-77090ee23270\scratchpad\orb_stock_results.parquet')

print(f"\n=== STOCK ORB results ===")
print(f"Total signals: {len(stock_res)}  overall success: {stock_res['success'].mean()*100:.2f}%")
for d in ['LONG','SHORT']:
    sub = stock_res[stock_res['direction']==d]
    print(f"  {d}: n={len(sub)}  success={sub['success'].mean()*100:.2f}%")

# --- Index ---
idx_res = []
for idx in ['NIFTY','BANKNIFTY']:
    glob = f'E:/TradeStore/NSE/INDEX/minute/{idx}/*.parquet'
    df = orb_test(glob, idx)
    if df is not None and len(df):
        df['symbol'] = idx
        idx_res.append(df)

if idx_res:
    idx_df = pd.concat(idx_res, ignore_index=True)
    idx_df['success'] = ((idx_df['direction']=='LONG') & (idx_df['close_1529']>idx_df['bo_close'])) | \
                         ((idx_df['direction']=='SHORT') & (idx_df['close_1529']<idx_df['bo_close']))
    idx_df.to_parquet(r'C:\Users\Dilip\AppData\Local\Temp\claude\F--Trade\370014c6-f313-458c-bc9f-77090ee23270\scratchpad\orb_index_results.parquet')
    print(f"\n=== INDEX ORB results ===")
    for idx in ['NIFTY','BANKNIFTY']:
        sub = idx_df[idx_df['symbol']==idx]
        if len(sub):
            print(f"{idx}: n={len(sub)}  success={sub['success'].mean()*100:.2f}%")
            for d in ['LONG','SHORT']:
                s2 = sub[sub['direction']==d]
                if len(s2):
                    print(f"   {d}: n={len(s2)}  success={s2['success'].mean()*100:.2f}%")
