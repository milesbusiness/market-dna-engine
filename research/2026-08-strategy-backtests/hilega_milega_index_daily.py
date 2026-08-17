"""
Hilega Milega (breakout-continuation) test, INDEX version.
Same logic as the stock breakout scan (weekly/monthly/yearly new-high breakout
+ volume support), but on NSE index minute data resampled to daily, since no
INDEX daily table exists.
"""
import duckdb
import pandas as pd
import os

con = duckdb.connect()

idx_base = r'E:\TradeStore\NSE\INDEX\minute'
indices = sorted(os.listdir(idx_base))
print("Indices found:", indices)

frames = []
for idx in indices:
    glob = idx_base.replace('\\','/') + f'/{idx}/*.parquet'
    try:
        q = f"""
        WITH m AS (
            SELECT date, open, high, low, close, volume
            FROM read_parquet('{glob}', union_by_name=true)
        ),
        daily AS (
            SELECT date::DATE AS d,
                   FIRST(open ORDER BY date) AS open,
                   MAX(high) AS high,
                   MIN(low) AS low,
                   LAST(close ORDER BY date) AS close,
                   SUM(volume) AS volume
            FROM m GROUP BY date::DATE
        ),
        w AS (
            SELECT d, high, close, volume,
                MAX(high) OVER (ORDER BY d ROWS BETWEEN 5   PRECEDING AND 1 PRECEDING) AS max_hi_5,
                MAX(high) OVER (ORDER BY d ROWS BETWEEN 21  PRECEDING AND 1 PRECEDING) AS max_hi_21,
                MAX(high) OVER (ORDER BY d ROWS BETWEEN 252 PRECEDING AND 1 PRECEDING) AS max_hi_252,
                AVG(volume) OVER (ORDER BY d ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING) AS avg_vol_20,
                LEAD(close, 5)  OVER (ORDER BY d) AS close_fwd5,
                LEAD(close, 10) OVER (ORDER BY d) AS close_fwd10,
                LEAD(close, 20) OVER (ORDER BY d) AS close_fwd20
            FROM daily
        )
        SELECT d, close, volume, max_hi_5, max_hi_21, max_hi_252, avg_vol_20,
               close_fwd5, close_fwd10, close_fwd20
        FROM w WHERE max_hi_252 IS NOT NULL AND avg_vol_20 IS NOT NULL
        """
        df = con.execute(q).df()
        if df.empty:
            continue
        df['index'] = idx
        frames.append(df)
    except Exception as e:
        print(f"  {idx}: error {e}")
        continue

all_df = pd.concat(frames, ignore_index=True)
all_df['weekly_bo']  = all_df['close'] > all_df['max_hi_5']
all_df['monthly_bo'] = all_df['close'] > all_df['max_hi_21']
all_df['yearly_bo']  = all_df['close'] > all_df['max_hi_252']
all_df['vol_support'] = all_df['volume'] > 1.5 * all_df['avg_vol_20']
for h in [5, 10, 20]:
    all_df[f'fwd{h}_ret'] = (all_df[f'close_fwd{h}'] - all_df['close']) / all_df['close'] * 100

all_df.to_parquet(r'C:\Users\Dilip\AppData\Local\Temp\claude\F--Trade\370014c6-f313-458c-bc9f-77090ee23270\scratchpad\hilega_index_daily_base.parquet')
print(f"\nTotal rows: {len(all_df)}")

print("\n=== INDEX breakout continuation, WITHOUT volume filter (per earlier finding this performs better) ===")
for label, col in [('WEEKLY','weekly_bo'), ('MONTHLY','monthly_bo'), ('YEARLY','yearly_bo')]:
    bo = all_df[all_df[col]]
    for h in [5, 10, 20]:
        sub = bo[bo[f'fwd{h}_ret'].notna()]
        if len(sub) < 20:
            continue
        print(f"{label:8s} fwd{h:2d}d: n={len(sub):6d}  avg_ret={sub[f'fwd{h}_ret'].mean():+.3f}%  win_rate={100*(sub[f'fwd{h}_ret']>0).mean():.2f}%")

print("\n=== Per-index breakout (yearly, fwd20) ===")
for idx in indices:
    sub = all_df[(all_df['index']==idx) & (all_df['yearly_bo']) & (all_df['fwd20_ret'].notna())]
    if len(sub) >= 10:
        print(f"{idx:20s} n={len(sub):4d}  avg_fwd20={sub['fwd20_ret'].mean():+.3f}%  win_rate={100*(sub['fwd20_ret']>0).mean():.2f}%")
