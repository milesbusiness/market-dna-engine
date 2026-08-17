"""
Breakout scan across ALL NSE equity daily symbols (~5,000).

Definitions:
  Weekly breakout  = today's CLOSE > highest HIGH of the prior 5  trading days (excl. today)
  Monthly breakout = today's CLOSE > highest HIGH of the prior 21 trading days
  Yearly breakout  = today's CLOSE > highest HIGH of the prior 252 trading days
  Volume support   = today's VOLUME > 1.5x the trailing 20-day average volume

For each breakout type, this:
  1. Reports the LATEST-DATE breakout list (what's breaking out right now, with volume flag)
  2. Backtests forward 5-day return after every historical volume-confirmed breakout,
     vs. every historical breakout WITHOUT volume confirmation, to test whether volume
     confirmation actually adds predictive value (the user's real question).
"""
import duckdb
import pandas as pd
import os

con = duckdb.connect()

eq_daily_base = r'E:\TradeStore\NSE\EQ\daily'
symbols = sorted(os.listdir(eq_daily_base))
print(f"Universe: {len(symbols)} equity symbols")

frames = []
for i, sym in enumerate(symbols):
    glob = eq_daily_base.replace('\\','/') + f'/{sym}/*.parquet'
    try:
        q = f"""
        WITH d AS (
            SELECT date::DATE AS d, high, close, volume
            FROM read_parquet('{glob}', union_by_name=true)
            QUALIFY ROW_NUMBER() OVER (PARTITION BY date::DATE ORDER BY date) = 1
        ),
        w AS (
            SELECT d, high, close, volume,
                MAX(high) OVER (ORDER BY d ROWS BETWEEN 5   PRECEDING AND 1 PRECEDING) AS max_hi_5,
                MAX(high) OVER (ORDER BY d ROWS BETWEEN 21  PRECEDING AND 1 PRECEDING) AS max_hi_21,
                MAX(high) OVER (ORDER BY d ROWS BETWEEN 252 PRECEDING AND 1 PRECEDING) AS max_hi_252,
                AVG(volume) OVER (ORDER BY d ROWS BETWEEN 20 PRECEDING AND 1 PRECEDING) AS avg_vol_20,
                LEAD(close, 5) OVER (ORDER BY d) AS close_fwd5
            FROM d
        )
        SELECT d, close, volume, max_hi_5, max_hi_21, max_hi_252, avg_vol_20, close_fwd5
        FROM w
        WHERE max_hi_252 IS NOT NULL AND avg_vol_20 IS NOT NULL
        """
        df = con.execute(q).df()
        if len(df) == 0:
            continue
        df['symbol'] = sym
        frames.append(df)
    except Exception:
        continue
    if (i+1) % 500 == 0:
        print(f"  {i+1}/{len(symbols)} symbols processed")

all_df = pd.concat(frames, ignore_index=True)
print(f"Total rows: {len(all_df)}")

all_df['weekly_bo']  = all_df['close'] > all_df['max_hi_5']
all_df['monthly_bo'] = all_df['close'] > all_df['max_hi_21']
all_df['yearly_bo']  = all_df['close'] > all_df['max_hi_252']
all_df['vol_support'] = all_df['volume'] > 1.5 * all_df['avg_vol_20']
all_df['fwd5_ret'] = (all_df['close_fwd5'] - all_df['close']) / all_df['close'] * 100

out_path = r'C:\Users\Dilip\AppData\Local\Temp\claude\F--Trade\370014c6-f313-458c-bc9f-77090ee23270\scratchpad\breakout_base.parquet'
all_df.to_parquet(out_path)
print(f"Saved -> {out_path}")

latest_date = all_df['d'].max()
print(f"\nLatest date in data: {latest_date}")

for label, col in [('WEEKLY', 'weekly_bo'), ('MONTHLY', 'monthly_bo'), ('YEARLY', 'yearly_bo')]:
    today = all_df[(all_df['d']==latest_date) & (all_df[col])]
    today_vol = today[today['vol_support']]
    print(f"\n{label} breakouts on {latest_date}: {len(today)} total, {len(today_vol)} volume-confirmed")
    print(today_vol[['symbol','close','volume','avg_vol_20']].sort_values('volume', ascending=False).head(10).to_string(index=False))

print("\n=== FORWARD 5-DAY RETURN: volume-confirmed vs not, all history ===")
for label, col in [('WEEKLY', 'weekly_bo'), ('MONTHLY', 'monthly_bo'), ('YEARLY', 'yearly_bo')]:
    bo = all_df[all_df[col] & all_df['fwd5_ret'].notna()]
    with_vol = bo[bo['vol_support']]
    without_vol = bo[~bo['vol_support']]
    print(f"\n{label}:")
    print(f"  WITH  volume support: n={len(with_vol):7d}  avg_fwd5_ret={with_vol['fwd5_ret'].mean():+.3f}%  win_rate(>0)={100*(with_vol['fwd5_ret']>0).mean():.2f}%")
    print(f"  WITHOUT volume supp.: n={len(without_vol):7d}  avg_fwd5_ret={without_vol['fwd5_ret'].mean():+.3f}%  win_rate(>0)={100*(without_vol['fwd5_ret']>0).mean():.2f}%")
    baseline = all_df[all_df['fwd5_ret'].notna()]
    print(f"  BASELINE (any day, no breakout condition): n={len(baseline):7d}  avg_fwd5_ret={baseline['fwd5_ret'].mean():+.3f}%  win_rate(>0)={100*(baseline['fwd5_ret']>0).mean():.2f}%")
