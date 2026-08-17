"""
Portfolio-level layer on top of the SMA+RSI mean-reversion trade list:
  - Max 5 concurrent positions, equal-weight 20% of CURRENT equity each (compounding)
  - Event-driven equity curve (marked at each entry/exit event -- trade-level,
    not full daily mark-to-market, since only entry/exit prices were captured)
  - Sharpe, Sortino (annualized using trade-return volatility scaled by trades/year)
  - Max drawdown on the event-driven equity curve
  - Benchmark: Nifty (index) buy-and-hold over the same period, from minute data
    resampled to daily close
"""
import duckdb
import pandas as pd
import numpy as np

con = duckdb.connect()

trades = pd.read_parquet(
    r'C:\Users\Dilip\AppData\Local\Temp\claude\F--Trade\370014c6-f313-458c-bc9f-77090ee23270\scratchpad\sma_rsi_trades.parquet'
).sort_values('entry_date').reset_index(drop=True)

STARTING_CAPITAL = 1_000_000.0
MAX_CONCURRENT = 5
ALLOC_PCT = 0.20

equity = STARTING_CAPITAL
open_positions = []   # list of dicts: {exit_date, pnl_pct, capital}
events = [{'date': trades['entry_date'].min(), 'equity': equity}]
rejected = 0

for _, t in trades.iterrows():
    # close out any positions that have already exited by this entry date
    still_open = []
    for p in open_positions:
        if p['exit_date'] <= t['entry_date']:
            pnl_amt = p['capital'] * (p['pnl_pct'] / 100.0)
            equity += pnl_amt
            events.append({'date': p['exit_date'], 'equity': equity})
        else:
            still_open.append(p)
    open_positions = still_open

    if len(open_positions) < MAX_CONCURRENT:
        cap = equity * ALLOC_PCT
        open_positions.append({'exit_date': t['exit_date'], 'pnl_pct': t['pnl_pct'], 'capital': cap})
    else:
        rejected += 1

# close remaining open positions at their exit dates
for p in sorted(open_positions, key=lambda x: x['exit_date']):
    pnl_amt = p['capital'] * (p['pnl_pct'] / 100.0)
    equity += pnl_amt
    events.append({'date': p['exit_date'], 'equity': equity})

eq_curve = pd.DataFrame(events).sort_values('date').reset_index(drop=True)
eq_curve['date'] = pd.to_datetime(eq_curve['date'])

print(f"Trades taken: {len(trades) - rejected} / {len(trades)}  (rejected for lack of capacity: {rejected})")
print(f"Starting capital: {STARTING_CAPITAL:,.0f}")
print(f"Ending equity:    {equity:,.0f}")
total_return_pct = (equity / STARTING_CAPITAL - 1) * 100
years = (eq_curve['date'].max() - eq_curve['date'].min()).days / 365.25
cagr = ((equity / STARTING_CAPITAL) ** (1/years) - 1) * 100
print(f"Total return: {total_return_pct:+.2f}%  over {years:.1f} years  -> CAGR {cagr:+.2f}%")

# event-level returns for Sharpe/Sortino
eq_curve['ret'] = eq_curve['equity'].pct_change()
rets = eq_curve['ret'].dropna()
events_per_year = len(rets) / years
mean_ret = rets.mean()
std_ret = rets.std()
downside_std = rets[rets < 0].std()
sharpe = (mean_ret / std_ret) * np.sqrt(events_per_year) if std_ret > 0 else np.nan
sortino = (mean_ret / downside_std) * np.sqrt(events_per_year) if downside_std > 0 else np.nan
print(f"\nSharpe ratio (event-driven, annualized): {sharpe:.2f}")
print(f"Sortino ratio (event-driven, annualized): {sortino:.2f}")

# max drawdown
eq_curve['cummax'] = eq_curve['equity'].cummax()
eq_curve['dd'] = (eq_curve['equity'] - eq_curve['cummax']) / eq_curve['cummax'] * 100
max_dd = eq_curve['dd'].min()
print(f"Max drawdown: {max_dd:.2f}%")

# benchmark: Nifty buy-and-hold over same window
start_d, end_d = eq_curve['date'].min(), eq_curve['date'].max()
nifty = con.execute(f"""
    SELECT date::DATE AS d, close
    FROM read_parquet('E:/TradeStore/NSE/INDEX/minute/NIFTY/*.parquet', union_by_name=true)
    WHERE strftime(date,'%H:%M') = '15:29'
      AND date::DATE BETWEEN '{start_d.date()}' AND '{end_d.date()}'
    ORDER BY d
""").df()
nifty_start = nifty['close'].iloc[0]
nifty_end = nifty['close'].iloc[-1]
nifty_start_d = pd.Timestamp(nifty['d'].iloc[0])
nifty_end_d = pd.Timestamp(nifty['d'].iloc[-1])
nifty_years = (nifty_end_d - nifty_start_d).days / 365.25
nifty_ret = (nifty_end/nifty_start - 1) * 100
nifty_cagr = ((nifty_end/nifty_start) ** (1/nifty_years) - 1) * 100
print(f"\nNote: Nifty index minute data only covers {nifty_start_d.date()} -> {nifty_end_d.date()} "
      f"({nifty_years:.1f} yrs) -- shorter than the full strategy backtest window "
      f"({start_d.date()} -> {end_d.date()}, {years:.1f} yrs), since equity data goes back further "
      f"than index minute data. Benchmark below uses ITS OWN actual window, not the strategy's.")
print(f"Benchmark (Nifty buy-and-hold, {nifty_start_d.date()} -> {nifty_end_d.date()}): "
      f"{nifty_start:.1f} -> {nifty_end:.1f}  return={nifty_ret:+.2f}%  CAGR={nifty_cagr:+.2f}%")

# apples-to-apples: strategy CAGR over the SAME nifty-covered window
eq_sub = eq_curve[(eq_curve['date']>=nifty_start_d) & (eq_curve['date']<=nifty_end_d)]
if len(eq_sub) >= 2:
    strat_sub_ret = eq_sub['equity'].iloc[-1] / eq_sub['equity'].iloc[0] - 1
    strat_sub_cagr = ((1+strat_sub_ret) ** (1/nifty_years) - 1) * 100
    print(f"Strategy CAGR over that SAME window: {strat_sub_cagr:+.2f}%")

print(f"\n=== SUMMARY ===")
print(f"Strategy: CAGR {cagr:+.2f}%, Sharpe {sharpe:.2f}, Sortino {sortino:.2f}, MaxDD {max_dd:.2f}%")
print(f"Nifty B&H: CAGR {nifty_cagr:+.2f}%")
