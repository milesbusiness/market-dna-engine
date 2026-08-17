"""
Daily-Heikin-Ashi-bias + 3-min EMA34(High)/EMA34(Low) band strategy, on NIFTY.

1. Bias: yesterday's DAILY Heikin-Ashi candle color.
   Red  -> today, look for SELL setups only.
   Green-> today, look for BUY setups only.
2. Execution (3-min candles, regular OHLC, NOT Heikin-Ashi):
   EMA34 of High and EMA34 of Low, both RESET at the start of each trading day.
   SELL bias: enter short when a 3-min candle CLOSES below EMA34(Low).
              exit when a 3-min candle CLOSES above EMA34(High).
   BUY bias:  enter long  when a 3-min candle CLOSES above EMA34(High).
              exit when a 3-min candle CLOSES below EMA34(Low).
   Multiple round-trips per day allowed if the signal re-fires after an exit.
3. Flat any open position at day end (15:29) if not already exited.
"""
import duckdb
import pandas as pd
import numpy as np

con = duckdb.connect()

# ---- 1. Daily bars + Heikin-Ashi ----
DATA_CUTOFF = '2023-01-11'  # NIFTY index minute data collapses to 1 bar/day after this -- confirmed 2026-08-17

daily = con.execute(f"""
    WITH m AS (
        SELECT date, open, high, low, close
        FROM read_parquet('E:/TradeStore/NSE/INDEX/minute/NIFTY/*.parquet', union_by_name=true)
        WHERE date::DATE <= '{DATA_CUTOFF}'
    )
    SELECT date::DATE AS d,
           FIRST(open ORDER BY date) AS open,
           MAX(high) AS high,
           MIN(low) AS low,
           LAST(close ORDER BY date) AS close
    FROM m GROUP BY date::DATE ORDER BY d
""").df()

ha_open = [ (daily['open'][0] + daily['close'][0]) / 2 ]
ha_close = [ (daily['open'][0]+daily['high'][0]+daily['low'][0]+daily['close'][0]) / 4 ]
for i in range(1, len(daily)):
    ha_c = (daily['open'][i] + daily['high'][i] + daily['low'][i] + daily['close'][i]) / 4
    ha_o = (ha_open[-1] + ha_close[-1]) / 2
    ha_open.append(ha_o)
    ha_close.append(ha_c)
daily['ha_open'] = ha_open
daily['ha_close'] = ha_close
daily['ha_color'] = np.where(daily['ha_close'] > daily['ha_open'], 'GREEN', 'RED')
daily['bias'] = daily['ha_color'].shift(1).map({'RED': 'SELL', 'GREEN': 'BUY'})
daily['d'] = pd.to_datetime(daily['d']).dt.date   # normalize to plain date -- duckdb ::DATE round-trips as Timestamp, not date

print(f"Daily bars: {len(daily)}  ({daily['d'].min()} -> {daily['d'].max()})")
print(daily['ha_color'].value_counts())
print(daily[['d','ha_color','bias']].tail(10).to_string())

# ---- 2. 3-min bars ----
m3 = con.execute(f"""
    WITH m AS (
        SELECT date, open, high, low, close FROM read_parquet('E:/TradeStore/NSE/INDEX/minute/NIFTY/*.parquet', union_by_name=true)
        WHERE date::DATE <= '{DATA_CUTOFF}'
    )
    SELECT time_bucket(INTERVAL '3 minutes', date) AS date,
           FIRST(open ORDER BY date) AS open,
           MAX(high) AS high,
           MIN(low) AS low,
           LAST(close ORDER BY date) AS close
    FROM m GROUP BY time_bucket(INTERVAL '3 minutes', date)
    ORDER BY date
""").df()
m3['d'] = m3['date'].dt.date

# EMA34(high) / EMA34(low), CONTINUOUS across days (no reset)
m3['ema_high'] = m3['high'].ewm(span=34, adjust=False).mean()
m3['ema_low']  = m3['low'].ewm(span=34, adjust=False).mean()

bias_map = dict(zip(daily['d'], daily['bias']))
m3['bias'] = m3['d'].map(bias_map)

# ---- 3. Trade simulation -- FIRST SIGNAL OF THE DAY ONLY, no re-entry after exit ----
trades = []
for d, grp in m3.groupby('d'):
    bias = bias_map.get(d)
    if bias not in ('BUY', 'SELL'):
        continue
    grp = grp.sort_values('date').reset_index(drop=True)
    position = None
    took_trade_today = False
    for _, row in grp.iterrows():
        close, ema_h, ema_l = row['close'], row['ema_high'], row['ema_low']
        if pd.isna(ema_h) or pd.isna(ema_l):
            continue
        if position is None:
            if took_trade_today:
                continue   # already had our one trade for the day
            if bias == 'SELL' and close < ema_l:
                position = {'side': 'SELL', 'entry_price': close, 'entry_time': row['date'],
                            'ema_low_at_entry': ema_l, 'ema_high_at_entry': ema_h}
            elif bias == 'BUY' and close > ema_h:
                position = {'side': 'BUY', 'entry_price': close, 'entry_time': row['date'],
                            'ema_low_at_entry': ema_l, 'ema_high_at_entry': ema_h}
        else:
            exit_now = (position['side'] == 'SELL' and close > ema_h) or \
                       (position['side'] == 'BUY' and close < ema_l)
            if exit_now:
                trades.append({**position, 'exit_price': close, 'exit_time': row['date'],
                               'exit_reason': 'signal'})
                position = None
                took_trade_today = True
    if position is not None:
        last = grp.iloc[-1]
        trades.append({**position, 'exit_price': last['close'], 'exit_time': last['date'],
                       'exit_reason': 'day_end_flatten'})
        took_trade_today = True

tdf = pd.DataFrame(trades)
tdf['pnl_pts'] = np.where(tdf['side']=='BUY', tdf['exit_price']-tdf['entry_price'], tdf['entry_price']-tdf['exit_price'])
tdf['pnl_pct'] = tdf['pnl_pts'] / tdf['entry_price'] * 100

print(f"\nTotal trades: {len(tdf)}")
print(f"Win rate: {(tdf['pnl_pts']>0).mean()*100:.2f}%")
print(f"Avg pnl (pts): {tdf['pnl_pts'].mean():+.2f}   Avg pnl (%): {tdf['pnl_pct'].mean():+.3f}%")
print(f"Total pnl (pts): {tdf['pnl_pts'].sum():+.1f}")
print(f"Avg winner: {tdf[tdf['pnl_pts']>0]['pnl_pts'].mean():+.2f} pts   Avg loser: {tdf[tdf['pnl_pts']<=0]['pnl_pts'].mean():+.2f} pts")
print(f"Profit factor: {tdf[tdf.pnl_pts>0]['pnl_pts'].sum() / -tdf[tdf.pnl_pts<=0]['pnl_pts'].sum():.2f}")

print("\nBy side:")
for s in ['BUY','SELL']:
    sub = tdf[tdf['side']==s]
    print(f"  {s}: n={len(sub)}  win_rate={(sub['pnl_pts']>0).mean()*100:.2f}%  avg_pnl={sub['pnl_pts'].mean():+.2f}pts")

# net of realistic cost
tdf['cost_pts'] = tdf['entry_price'] * 0.001
tdf['net_pnl_pts'] = tdf['pnl_pts'] - tdf['cost_pts']
print(f"\nNet of 0.10% round-trip cost: avg={tdf['net_pnl_pts'].mean():+.2f}pts  "
      f"win_rate={(tdf['net_pnl_pts']>0).mean()*100:.2f}%  total={tdf['net_pnl_pts'].sum():+.1f}pts")

# trading-day coverage (how many bias-days actually got a trade)
bias_days = daily[daily['bias'].isin(['BUY','SELL'])]['d']
n_bias_days = len(bias_days)
n_trade_days = tdf['entry_time'].dt.date.nunique()
print(f"\nBias days (had a BUY/SELL signal to look for): {n_bias_days}")
print(f"Days that actually took a trade: {n_trade_days}  ({100*n_trade_days/n_bias_days:.1f}% of bias days)")
print(f"Trades per trading day (on days a trade happened): 1.0 by construction (first-signal-only)")
print(f"Trades per bias day (including no-signal days): {len(tdf)/n_bias_days:.2f}")

tdf['entry_date'] = tdf['entry_time'].dt.date
tdf['year'] = tdf['entry_time'].dt.year
tdf['month'] = tdf['entry_time'].dt.to_period('M')

print("\n=== YEARLY ===")
yearly = tdf.groupby('year').agg(trades=('pnl_pts','count'), win_rate=('pnl_pts', lambda s: (s>0).mean()*100),
                                   avg_pnl=('pnl_pts','mean'), total_pnl=('pnl_pts','sum'),
                                   net_total=('net_pnl_pts','sum'))
print(yearly.round(2).to_string())

print("\n=== MONTHLY (last 12) ===")
monthly = tdf.groupby('month').agg(trades=('pnl_pts','count'), win_rate=('pnl_pts', lambda s: (s>0).mean()*100),
                                     avg_pnl=('pnl_pts','mean'), total_pnl=('pnl_pts','sum'),
                                     net_total=('net_pnl_pts','sum'))
print(monthly.round(2).tail(12).to_string())

print("\n=== LAST 10 TRADING DAYS (detailed, within valid data window) ===")
cols = ['entry_date','side','entry_time','entry_price','exit_time','exit_price','pnl_pts','net_pnl_pts','exit_reason']
print(tdf[cols].tail(10).to_string(index=False))

print("\n=== MOST RECENT FRIDAY IN VALID DATA (2023-01-06) ===")
friday = tdf[tdf['entry_date'] == pd.Timestamp('2023-01-06').date()]
if len(friday):
    print(friday[cols].to_string(index=False))
else:
    print("No trade fired that day (no bias-qualifying entry signal).")
    day_bias = bias_map.get(pd.Timestamp('2023-01-06').date())
    print(f"That day's bias was: {day_bias}")

tdf.to_parquet(r'C:\Users\Dilip\AppData\Local\Temp\claude\F--Trade\370014c6-f313-458c-bc9f-77090ee23270\scratchpad\heikin_ema_trades_firstsignal.parquet')
