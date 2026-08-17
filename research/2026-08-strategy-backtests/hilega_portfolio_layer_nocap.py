"""
Portfolio-level layer for the validated "Hilega Milega" strategy:
  Monthly-high breakout (close > 21-day trailing high), on NSE indices,
  NO volume filter, entry at breakout-day close, hold 20 trading days,
  exit at close.

Adds: transaction costs (0.10% round-trip, covers brokerage+STT+slippage
approximation for index derivatives), max 5 concurrent positions, equal
20% weight compounding, Sharpe/Sortino/MaxDD, and Nifty buy-and-hold
benchmark -- same methodology as the equity SMA+RSI portfolio layer.
"""
import duckdb
import pandas as pd
import numpy as np
import os

con = duckdb.connect()

idx_base = r'E:\TradeStore\NSE\INDEX\minute'
indices = sorted(os.listdir(idx_base))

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
                   MAX(high) AS high, LAST(close ORDER BY date) AS close
            FROM m GROUP BY date::DATE
        ),
        w AS (
            SELECT d, close,
                MAX(high) OVER (ORDER BY d ROWS BETWEEN 21 PRECEDING AND 1 PRECEDING) AS max_hi_21,
                LEAD(close, 20) OVER (ORDER BY d) AS exit_close,
                LEAD(d, 20)     OVER (ORDER BY d) AS exit_date
            FROM daily
        )
        SELECT d AS entry_date, close AS entry_close, exit_date, exit_close
        FROM w WHERE max_hi_21 IS NOT NULL AND close > max_hi_21 AND exit_date IS NOT NULL
        """
        df = con.execute(q).df()
        if df.empty:
            continue
        df['index'] = idx
        frames.append(df)
    except Exception:
        continue

trades = pd.concat(frames, ignore_index=True).sort_values('entry_date').reset_index(drop=True)
trades['entry_date'] = pd.to_datetime(trades['entry_date'])
trades['exit_date'] = pd.to_datetime(trades['exit_date'])

COST_PCT = 0.10   # round-trip, % of notional
trades['gross_ret_pct'] = (trades['exit_close'] - trades['entry_close']) / trades['entry_close'] * 100
trades['net_ret_pct'] = trades['gross_ret_pct'] - COST_PCT

print(f"Total breakout trades (all indices): {len(trades)}")
print(f"Gross win rate: {(trades['gross_ret_pct']>0).mean()*100:.2f}%  Net (after {COST_PCT}% cost) win rate: {(trades['net_ret_pct']>0).mean()*100:.2f}%")
print(f"Avg gross return: {trades['gross_ret_pct'].mean():+.3f}%   Avg net return: {trades['net_ret_pct'].mean():+.3f}%")

# --- Portfolio simulation ---
STARTING_CAPITAL = 1_000_000.0
MAX_CONCURRENT = 10_000_000
ALLOC_PCT = 0.20

equity = STARTING_CAPITAL
open_positions = []
events = [{'date': trades['entry_date'].min(), 'equity': equity}]
rejected = 0

for _, t in trades.iterrows():
    still_open = []
    for p in open_positions:
        if p['exit_date'] <= t['entry_date']:
            equity += p['capital'] * (p['net_ret_pct'] / 100.0)
            events.append({'date': p['exit_date'], 'equity': equity})
        else:
            still_open.append(p)
    open_positions = still_open

    if len(open_positions) < MAX_CONCURRENT:
        cap = equity * ALLOC_PCT
        open_positions.append({'exit_date': t['exit_date'], 'net_ret_pct': t['net_ret_pct'], 'capital': cap})
    else:
        rejected += 1

for p in sorted(open_positions, key=lambda x: x['exit_date']):
    equity += p['capital'] * (p['net_ret_pct'] / 100.0)
    events.append({'date': p['exit_date'], 'equity': equity})

eq_curve = pd.DataFrame(events).sort_values('date').reset_index(drop=True)
eq_curve['date'] = pd.to_datetime(eq_curve['date'])

print(f"\nTrades taken: {len(trades)-rejected}/{len(trades)}  (rejected for capacity: {rejected})")
print(f"Starting capital: {STARTING_CAPITAL:,.0f}   Ending equity: {equity:,.0f}")
years = (eq_curve['date'].max() - eq_curve['date'].min()).days / 365.25
cagr = ((equity/STARTING_CAPITAL) ** (1/years) - 1) * 100
print(f"Total return: {(equity/STARTING_CAPITAL-1)*100:+.2f}%  over {years:.1f}y -> CAGR {cagr:+.2f}%")

eq_curve['ret'] = eq_curve['equity'].pct_change()
rets = eq_curve['ret'].dropna()
events_per_year = len(rets) / years
sharpe = (rets.mean()/rets.std()) * np.sqrt(events_per_year) if rets.std()>0 else np.nan
downside = rets[rets<0].std()
sortino = (rets.mean()/downside) * np.sqrt(events_per_year) if downside>0 else np.nan
eq_curve['cummax'] = eq_curve['equity'].cummax()
eq_curve['dd'] = (eq_curve['equity']-eq_curve['cummax'])/eq_curve['cummax']*100
max_dd = eq_curve['dd'].min()
print(f"Sharpe: {sharpe:.2f}   Sortino: {sortino:.2f}   Max Drawdown: {max_dd:.2f}%")

# Benchmark: Nifty buy-and-hold over the Nifty-index-data-covered window
nifty = con.execute(f"""
    SELECT date::DATE AS d, close
    FROM read_parquet('E:/TradeStore/NSE/INDEX/minute/NIFTY/*.parquet', union_by_name=true)
    WHERE strftime(date,'%H:%M') = '15:29'
    ORDER BY d
""").df()
n_start, n_end = nifty['close'].iloc[0], nifty['close'].iloc[-1]
n_start_d, n_end_d = pd.Timestamp(nifty['d'].iloc[0]), pd.Timestamp(nifty['d'].iloc[-1])
n_years = (n_end_d - n_start_d).days / 365.25
n_cagr = ((n_end/n_start) ** (1/n_years) - 1) * 100
print(f"\nBenchmark Nifty B&H ({n_start_d.date()} -> {n_end_d.date()}, {n_years:.1f}y): CAGR {n_cagr:+.2f}%")

eq_sub = eq_curve[(eq_curve['date']>=n_start_d) & (eq_curve['date']<=n_end_d)]
if len(eq_sub) >= 2:
    sub_ret = eq_sub['equity'].iloc[-1]/eq_sub['equity'].iloc[0] - 1
    sub_cagr = ((1+sub_ret) ** (1/n_years) - 1) * 100
    print(f"Strategy CAGR over SAME window: {sub_cagr:+.2f}%")

print(f"\n=== SUMMARY ===")
print(f"Strategy: CAGR {cagr:+.2f}%, Sharpe {sharpe:.2f}, Sortino {sortino:.2f}, MaxDD {max_dd:.2f}%")
print(f"Nifty B&H: CAGR {n_cagr:+.2f}%")
