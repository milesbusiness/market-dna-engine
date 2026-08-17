"""
Fade version + permutation sweep, built on the same (date,symbol) feature table
as backtest_top3_ranking.py (re-derived here so it's saved in full this time).

FADE strategy:
  SELL top-3 gainers (green 09:15 candle)  -> expect pullback: success = close_930 < open_916
  BUY  top-3 losers  (red   09:15 candle)  -> expect bounce:   success = close_930 > open_916

Then sweep permutations on the same base table:
  - top-N in {3, 5, 10}
  - candle-color confirmation: required / not required
  - minimum gap size: {none, 1%, 2%, 3%}
Entry = 09:16 open, Exit = 09:30 close, throughout.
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
    if (i+1) % 100 == 0:
        print(f"  {i+1}/{len(universe)} symbols loaded")

all_df = pd.concat(frames, ignore_index=True)
all_df['pct_change'] = (all_df['open_915'] - all_df['prev_close']) / all_df['prev_close'] * 100
all_df['red']   = all_df['close_915'] < all_df['open_915']
all_df['green'] = all_df['close_915'] > all_df['open_915']
all_df['rank_asc']  = all_df.groupby('d')['pct_change'].rank(method='first', ascending=True)
all_df['rank_desc'] = all_df.groupby('d')['pct_change'].rank(method='first', ascending=False)
all_df['abs_gap'] = all_df['pct_change'].abs()

out_path = r'C:\Users\Dilip\AppData\Local\Temp\claude\F--Trade\370014c6-f313-458c-bc9f-77090ee23270\scratchpad\all_signals_base.parquet'
all_df.to_parquet(out_path)
print(f"Saved base table: {len(all_df)} rows -> {out_path}")

def eval_side(df, side, top_n, require_candle, min_gap):
    if side == 'FADE_SELL_GAINER':   # short top gainers, expect pullback
        rank_col, cutoff = 'rank_desc', top_n
        cand = df[df[rank_col] <= cutoff]
        if require_candle: cand = cand[cand['green']]
        cand = cand[cand['pct_change'] >= min_gap]
        succ = cand['close_930'] < cand['open_916']
    elif side == 'FADE_BUY_LOSER':    # buy top losers, expect bounce
        rank_col, cutoff = 'rank_asc', top_n
        cand = df[df[rank_col] <= cutoff]
        if require_candle: cand = cand[cand['red']]
        cand = cand[-cand['pct_change'] >= min_gap]
        succ = cand['close_930'] > cand['open_916']
    return len(cand), succ.mean()*100 if len(cand) else None

print("\n=== FADE strategy base case (top-3, candle-confirmed, no gap min) ===")
for side in ['FADE_SELL_GAINER','FADE_BUY_LOSER']:
    n, sr = eval_side(all_df, side, 3, True, 0)
    print(f"{side}: n={n}  success={sr:.2f}%")

print("\n=== Permutation sweep ===")
rows = []
for side in ['FADE_SELL_GAINER','FADE_BUY_LOSER']:
    for top_n in [3, 5, 10]:
        for require_candle in [True, False]:
            for min_gap in [0, 1, 2, 3]:
                n, sr = eval_side(all_df, side, top_n, require_candle, min_gap)
                if n and n >= 100:
                    rows.append((side, top_n, require_candle, min_gap, n, sr))

perm_df = pd.DataFrame(rows, columns=['side','top_n','candle_confirmed','min_gap_pct','n','success_pct'])
perm_df = perm_df.sort_values('success_pct', ascending=False)
pd.set_option('display.max_rows', 200)
pd.set_option('display.width', 150)
print(perm_df.to_string(index=False))
perm_df.to_csv(r'C:\Users\Dilip\AppData\Local\Temp\claude\F--Trade\370014c6-f313-458c-bc9f-77090ee23270\scratchpad\permutation_results.csv', index=False)
