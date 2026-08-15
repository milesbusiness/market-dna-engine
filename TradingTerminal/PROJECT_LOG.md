# Trading Terminal — Requirements & Change Log

A single reference document covering everything requested and everything built
for this project: the original vision, every requirement gathered along the
way, the full technical build, every real bug found and fixed, and what's
still open. Written so a new session (human or AI) can pick this up cold.

**Location:** `F:\Trade\TradingTerminal\` (backend + frontend)
**Status:** Working local POC, live Fyers data, single-user, single-machine.

---

## 1. Original Vision & Requirements (chronological)

### 1.1 The big vision
Build the best algo-trading platform in the world for Indian markets (NSE,
BSE, MCX) — explicitly **not** a TradingView clone, but something built
Indian-market-first: option chains, CPR, FVG, OI, footprint/order-flow,
broker integration, and strategy execution as first-class citizens, not
afterthoughts. Aspirational comparison set: Bloomberg Terminal + TradingView
+ Sierra Chart + Quantower + Bookmap + MetaTrader.

### 1.2 Scope rationalization (agreed early)
The full "hedge-fund-budget" spec (Kafka, Kubernetes, ClickHouse, multi-broker
day one, AI assistant, no-code strategy builder) was explicitly **descoped**
in favor of a lean, single-machine architecture:
- Redis Streams/ZeroMQ instead of Kafka (not yet needed at this scale)
- DuckDB + Parquet instead of TimescaleDB/ClickHouse (not yet wired)
- Docker Compose/systemd instead of Kubernetes (not yet needed)
- **Fyers only** for v1 — broker abstraction designed for later, not built yet
- No AI assistant, no no-code strategy builder in v1

### 1.3 Known constraints established up front (still true)
These are exchange/architecture-level facts, not bugs to "fix":
1. **No true Level-3/MBO order flow.** Indian retail broker APIs (Fyers,
   ICICI, all others) are capped at L2 (5-level depth) by exchange policy —
   this is true for every broker, not a Fyers limitation. True MBO/TBT
   requires NSE data-vendor relationships costing lakhs/year.
2. **Footprint is tick-rule classified, not exchange-tagged.** Trades are
   classified buy/sell by comparing print price to prevailing bid/ask (the
   standard technique every retail order-flow tool uses absent MBO data) —
   not ground truth.
3. **No real Greeks from the broker** — wait, correction: Fyers' `quotes()`
   /`optionchain()` DOES return real server-computed Greeks (`delta, gamma,
   theta, vega, iv`) — this turned out to be free, no Black-Scholes needed.
4. **No historical option-chain snapshots** — only live chain state; historical
   snapshots would require recording live chain state going forward.
5. **Broker order execution is not low-latency** (REST-based, 100–500ms+,
   rate-limited) — fine for discretionary/systematic, not scalping/arbitrage.
6. **No atomic multi-leg execution** — options spreads bear leg-risk.
7. **MCX depth/liquidity is thinner** than NSE — commodity module will
   realistically cover only the liquid names (crude, gold, silver, natgas).
8. **Rate limits shape the architecture** — Fyers caps intraday `history()` to
   a 100-day window per call, and enforces per-second/minute caps on quotes/
   orders — informed the "Active Strike Window" (ATM±15) and lazy-fetch design.

### 1.4 UI/UX requirements gathered over the session
- **"The UI is a mess"** → wanted a professional Indian-market dashboard:
  top index ticker strip (all major indices always visible), bottom status
  bar (VIX, market status, clock) — like Kite/Sensibull, not a generic dark
  dashboard.
- **Searchable Add-Symbol** — pull real symbols (equity, index, futures,
  options) from the Fyers master file, not free-typed text.
- **"Try to get all possible indicators"** — full professional TA library,
  not just a handful.
- **Footprint chart integrated into the price chart itself**, not just a
  separate strip — explicitly chose the harder option: real per-candle
  buy/sell price ladders replacing candlesticks (ATAS/Bookmap style), not a
  docked panel.
- **State must persist** — indicators/watchlist/active symbol must survive
  switching tabs and page reloads.
- **All chart/time displays must be IST**, regardless of viewing machine's
  local timezone.
- **Minimize API calls** — user flagged that historical data already sits on
  disk (`E:\TradeStore`) and shouldn't require hitting the Fyers API every
  time. (Investigated; see §6 "Explicitly deferred".)

### 1.5 Deployment questions asked (informational, not built)
- Asked about deploying to Milesweb shared hosting — concluded shared/cPanel
  hosting cannot reliably run the persistent WebSocket/footprint-engine
  process (Passenger recycles idle processes); REST-only parts could run
  there, but live ticks/footprint need a VPS or local machine.
- Cron-job workaround for live ticks was evaluated and rejected — cron's
  short-lived nature is fundamentally incompatible with holding a live
  connection open, and would break footprint entirely (no per-tick data).
- Running on a second local machine: needs three things copied verbatim —
  `TradingTerminal/`, `BrokerHistoricalData/` (shared auth/symbol-master
  code), and `F:\AlgoTrading\trade.yaml` (Fyers credentials) — plus matching
  Python 3.12 / Node 20 versions.

---

## 2. Architecture & Tech Stack

```
F:\Trade\TradingTerminal\
├── backend\   FastAPI (Python) — wraps Fyers, serves REST + WebSocket
│   └── app\
│       ├── main.py            FastAPI app, all routes, WS tick broadcast
│       ├── fyers_auth.py      reuses existing BrokerHistoricalData auth
│       ├── indicators.py      27 TA indicators (pandas/numpy)
│       ├── options_chain.py   option chain shaping (PCR, Max Pain, ATM window)
│       ├── footprint.py       tick-rule classifier + footprint engine
│       ├── symbols.py         searchable symbol universe (equity/index/F&O)
│       └── logging_setup.py   rotating file logs (backend.log, client.log)
└── frontend\  Next.js 16 (Turbopack) + TypeScript + TailwindCSS
    ├── app\page.tsx           top-level layout, tab switching, persisted state
    ├── components\
    │   ├── TradingChart.tsx   main price chart (lightweight-charts)
    │   ├── OptionChain.tsx    live option chain table
    │   ├── Footprint.tsx      standalone footprint strip tab
    │   ├── IndexTickerBar.tsx top ticker strip (6 indices, live)
    │   ├── StatusBar.tsx      bottom bar (VIX, market status, IST clock)
    │   ├── IndicatorPicker.tsx searchable indicator multi-select
    │   └── Watchlist.tsx      searchable add-symbol + list
    └── lib\
        ├── api.ts             typed fetch wrappers for every backend route
        ├── indicatorDefs.ts   declarative indicator registry (24 entries)
        ├── footprintSeries.ts custom lightweight-charts series (real footprint candles)
        ├── istTime.ts         IST-locked time formatters (chart + UI)
        ├── usePersistentState.ts  localStorage-backed useState
        └── logger.ts          client error logger → backend/logs/client.log
```

**Backend stack:** Python 3.12, FastAPI, `fyers-apiv3`, pandas/numpy, uvicorn.
**Frontend stack:** Next.js 16 (Turbopack), React, TypeScript, TailwindCSS,
`lightweight-charts` (TradingView's own OSS chart library, Apache-2.0).
**Data source:** Fyers REST + WebSocket, live only — no persistence layer yet
(Parquet/DuckDB wiring was explicitly deferred, see §6).

**Reused, not rebuilt:** `fyers_auth.py` wraps the existing headless-TOTP
login already built in `BrokerHistoricalData/fyers/fyers_historical.py`
rather than reimplementing broker auth. `symbols.py` reuses
`BrokerHistoricalData/get_symbols.py`'s scripmaster fetcher.

---

## 3. Features Built

### 3.1 Chart (`TradingChart.tsx`)
- Candlestick + volume, live tick updates via WebSocket
- Timeframes: 1m/5m/15m/1H/1D
- **24 indicators** across Moving Average / Momentum / Volatility / Trend /
  Support-Resistance / Price Action / Order Flow categories — see §3.2
- Searchable, categorized indicator picker (replaced an unscalable flat
  button row)
- **Footprint View toggle** — replaces candlesticks with real per-candle
  buy/sell price ladders, drawn via a custom `lightweight-charts` series
  (official Custom Series Plugin API, not a hack)
- Live tick reconciliation for the in-progress candle
- IST-locked axis/crosshair time formatting

### 3.2 Indicator library (`indicators.py` / `indicatorDefs.ts`)
SMA, EMA, WMA, HMA, VWAP, Bollinger Bands, Keltner Channel, Donchian
Channel, RSI, MACD, Stochastic, CCI, Williams %R, ROC, MFI, OBV, ATR, Std
Deviation, ADX/DMI, Aroon, Parabolic SAR, Ichimoku Cloud, Supertrend, CPR,
Pivot Points, Fair Value Gap (FVG), Cumulative Delta.

Config-driven rendering: adding indicator #28 is a two-file change (backend
calc + one `indicatorDefs.ts` entry), not a chart-component rewrite.

### 3.3 Options Chain (`OptionChain.tsx` / `options_chain.py`)
- NIFTY / BANKNIFTY / FINNIFTY, live expiry selector (all real expiries)
- Spot, ATM, PCR, Max Pain (computed), India VIX
- Full CE/PE ladder: LTP, OI (heat-barred), OI change, volume, Delta, IV —
  **real Greeks from Fyers' `optionchain(greeks=1)`**, no custom
  Black-Scholes needed
- ATM ± 15 strike window (bounded — matches the "Active Strike Window"
  design decision from the original architecture discussion)

### 3.4 Footprint / Order Flow (`footprint.py` / `Footprint.tsx` / `footprintSeries.ts`)
- Real tick-rule classifier (buy/sell vs. bid/ask) wired into the live
  WebSocket — genuine per-tick classification, not a poll
- **Per-tick chart updates**: backend pushes the exact updated (bucket,
  price, buy, sell) cell on every classified tick; frontend patches just
  that one candle via `series.update()` — no refetch, no full redraw
- **Backfill for session gaps**: the live engine is in-memory only and
  resets on backend restart. `/api/footprint/live` now backfills the portion
  of today's session before the live engine's earliest bar with
  approximated data (same source used when market is closed), tagging each
  bar's `source` (`live` / `demo_approximated`) so the display always covers
  the full session without a confusing gap. Response-level `source` is
  `live` / `demo_approximated` / `mixed`.
- Explicit, honest UI labeling: "LIVE (tick-classified)" / "LIVE +
  BACKFILLED" / "DEMO (approximated from OHLCV)" — never overstates data
  quality
- Sticky-scroll fix: auto-follows the latest bar only while already near the
  right edge; stops following once you scroll away to inspect history, with
  a "Jump to latest →" button to resume

### 3.5 Index Ticker Strip + Status Bar (new this session)
- `IndexTickerBar.tsx`: NIFTY, BANKNIFTY, FINNIFTY, MIDCPNIFTY, NIFTYNXT50,
  SENSEX — live LTP + color-coded change%, click any to jump the chart to it
- `StatusBar.tsx`: Market Open/Closed (pulsing live dot), India VIX +
  change%, live NSE clock (IST)
- Backend: `/api/indices/snapshot` — one batched Fyers `quotes()` call for
  all 6 indices + VIX + real market-status lookup (not guessed/hardcoded)
- Palette harmonized to a GitHub-dark-inspired scheme app-wide

### 3.6 Symbol Search (`symbols.py` / `Watchlist.tsx`)
- Searches the real Fyers scripmaster — NSE equities, indices, **and NFO
  futures/options contracts** (~76,400 contracts) — not a hardcoded list
- Debounced autocomplete, keyboard nav, prefix-match ranking
- Any resolved symbol (equity/index/futures/options) works correctly across
  history, indicators, footprint, and the live tick WebSocket

### 3.7 Persistence (`usePersistentState.ts`)
`localStorage`-backed: watchlist, active symbol, and active indicator
selection all survive tab switches (which previously unmounted and reset
`TradingChart`'s internal state) and full page reloads. Deliberately
excluded: `footprintMode` and chart `resolution` — treated as transient view
state, not "your setup."

### 3.8 Logging & Bug Tracking
- `backend/logs/backend.log` — rotating file log, all backend errors
  (previously several failed silently)
- `backend/logs/client.log` — frontend errors forwarded via `/api/log/client`
- `frontend/lib/logger.ts` — central `logError`/`logWarn`/`logInfo` +
  global `window.onerror`/`unhandledrejection` capture
- `BUGS.md` — running tracker (superseded/consolidated by this document's
  §5 for the full session; keep using `BUGS.md` for new entries going
  forward)

### 3.9 IST Time Correctness (`istTime.ts`)
Shared formatter utility (`formatISTTime`, `formatISTDate`,
`istTickMarkFormatter`, `istCrosshairTimeFormatter`) wired into the chart's
axis/crosshair AND the standalone Footprint tab, replacing ad-hoc
browser-local-timezone formatting that only looked correct by coincidence on
machines already set to IST.

---

## 4. Backend API Reference

| Route | Purpose |
|---|---|
| `GET /api/history` | OHLCV candles (Fyers, deduped/sorted, 100-day intraday clamp) |
| `GET /api/indicator` | Any of the 27 indicators for a symbol/resolution |
| `GET /api/optionchain` | Live option chain (Greeks, PCR, Max Pain, VIX) |
| `GET /api/footprint/live` | Tick-classified footprint, live + auto-backfilled |
| `GET /api/footprint/demo` | Pure approximated footprint (market-closed demo) |
| `GET /api/indices/snapshot` | Batched index quotes + VIX + market status |
| `GET /api/symbols/search` | Symbol search (equity/index/futures/options) |
| `WS /ws/ticks` | Live tick stream, one symbol per connection, server-side filtered |
| `POST /api/log/client` | Frontend error ingestion |
| `GET /api/health` | Liveness check |

---

## 5. Real Bugs Found & Fixed This Session

Each one: symptom → root cause → fix → how it was verified. (Superset of
`BUGS.md`; that file's earlier entries are repeated here for completeness.)

1. **Cross-symbol tick contamination** — viewing NIFTY then BANKNIFTY caused
   BANKNIFTY ticks to leak into a tab showing NIFTY. Root cause: the backend
   broadcast every subscribed symbol's ticks to every connected client, with
   no per-connection filtering (`_clients` was a flat set). Fixed by
   tracking `_clients: dict[WebSocket, str]` (connection → its one symbol)
   and filtering on every broadcast.

2. **Indicator toggle race condition** — toggling an indicator off
   sometimes left it on screen. Root cause: overlapping async `loadData()`
   calls could resolve out of order; an older call's stale closure could
   re-add a just-removed series. Fixed with a monotonic generation counter
   (`requestGenRef`) that discards superseded results.

3. **Supertrend backend crash** — `/api/indicator?name=supertrend` returned
   HTTP 500 (`ValueError: assignment destination is read-only`). Root
   cause: `.to_numpy()` on a pandas Series can return a read-only view;
   the algorithm mutates it in place. Fixed with `.to_numpy(copy=True)`.
   This silently broke Supertrend for an unknown span of the session
   (frontend logged, not surfaced) — likely most of what "indicators not
   working" meant.

4. **Footprint chart never updated after toggle-on** — looked "stuck."
   Root cause: the custom footprint series was populated once at
   toggle-time and never refreshed; unlike candles, nothing told it to
   redraw on new ticks. Fixed by pushing the exact (bucket, price, buy,
   sell) cell from the backend on every classified tick and patching just
   that one candle client-side (see §3.4).

5. **Footprint bars requested exceeding backend cap** — `bars=300`/`500`
   requests against an endpoint capped at `le=200` silently 422'd,
   falling through to demo mode unnecessarily. Fixed by raising the cap to
   1000 and aligning frontend requests to it.

6. **Footprint standalone tab loaded scrolled to the oldest bars** — 150
   columns rendered, viewport landed at the far left (least relevant, market
   open) instead of the current price action. Fixed: capped to 40 visible
   bars + auto-scroll-to-latest on load.

7. **Footprint sticky-scroll fought manual inspection** — auto-scroll ran
   on every 5s poll, yanking the view back to the right even if the user had
   scrolled left to study history. Fixed with edge-detection: only
   auto-follow while already near the right edge; "Jump to latest →" button
   to resume.

8. **Fyers non-ascending/duplicate candles** — `lightweight-charts` threw
   `Assertion failed: data must be asc ordered by time` on longer intraday
   ranges. Fixed: dedupe-by-timestamp + sort server-side in `/api/history`.

9. **Fyers undocumented 100-day intraday cap** — 180-day 1H requests
   returned `Invalid input`. Fixed: clamp `days` to 100 for non-daily
   resolutions, both backend and frontend default ranges.

10. **Chart canvas stuck at library default 300×150, nothing drawn** —
    (mostly a test-environment artifact, but the fix is real and worth
    keeping). Root cause candidates ruled out one by one: `autoSize: true`
    silently ignores manual `resize()` calls (confirmed via library
    warning); `ResizeObserver`/`requestAnimationFrame` never fired in the
    automated test browser session (confirmed — even a bare `rAF` timed out
    30s, meaning that tab wasn't compositing frames at all). Fixed
    regardless, defensively: removed the `autoSize` dependency, seed the
    chart with real measured dimensions at creation, and added **three**
    independent resize triggers (`ResizeObserver`, `window.resize`,
    `visibilitychange`) so a real browser tab has multiple chances to
    self-heal if it was backgrounded when the chart first mounted.

11. **Indicator selection lost on tab switch** — switching to Option
    Chain/Footprint and back reset indicators to the default
    `["ema20","vwap"]`. Root cause: `TradingChart` fully unmounts on tab
    switch (`page.tsx` renders it conditionally), destroying its internal
    `useState`. Fixed by lifting `activeIndicators` to `page.tsx` and
    persisting via `usePersistentState` (localStorage) — also applied to
    watchlist and active symbol for the same reason.

12. **Footprint "old data gone" after backend restarts** — the live
    engine is in-memory only; every restart during development wiped it,
    showing a hard, confusing cliff (e.g. footprint only going back to
    10:39 when market opened at 09:15). Fixed: `/api/footprint/live` now
    backfills the pre-live-engine portion of the session with approximated
    data, tagging bars/response with `live` / `demo_approximated` / `mixed`
    so it's never misrepresented as more real than it is.

13. **Futures/options symbols unresolvable** — search/history/indicators/
    footprint only ever guessed the `NSE:{SYM}-EQ` equity pattern; futures
    and options contracts (e.g. `NIFTY26AUGFUT`) couldn't be found or
    charted. Fixed: `symbols.py` now indexes the full NFO scripmaster
    (~76,400 contracts) and `fyers_symbol()` resolves any display symbol
    through that universe.

14. **Missing IST timezone handling** — `Footprint.tsx`'s time formatter
    omitted `timeZone: "Asia/Kolkata"` (browser-local by default); the main
    price chart had *no* timezone handling at all (library default = browser
    local). Both only "looked correct" on a machine already set to IST.
    Fixed with a shared `istTime.ts` utility wired into the chart's
    `tickMarkFormatter`/`localization.timeFormatter` and the Footprint tab.

15. **Market-status field names guessed wrong before shipping** — first
    pass at `/api/indices/snapshot`'s market-open lookup assumed field names
    (`market_status`, `s`) that don't exist in Fyers' actual
    `market_status()` response (real fields: `status`, `market_type`,
    `segment`, `exchange`). Caught and fixed before merging by inspecting
    the real API response first.

16. **Recurring stale Turbopack dev-server cache** — not a code bug, but
    hit repeatedly enough to document: after creating new files mid-session,
    Next.js/Turbopack would sometimes keep serving a stale bundle (missing
    imports, phantom "module not found" errors, event handlers silently not
    firing) until a full process restart (and occasionally a `.next` cache
    clear) was performed. If the UI ever seems to ignore a code change that
    should obviously have taken effect, this is the first thing to try.

---

## 6. Explicitly Deferred / Investigated-but-not-done

- **Reading historical data from `E:\TradeStore` instead of the live API
  every time** — investigated. Found that `E:\TradeStore\NSE\INDEX\minute\
  NIFTY\2026.parquet` contains only 103 sparse rows (one per day at 09:15,
  `source=YAHOO`) — not real minute bars. Wiring this in as a primary
  source would have silently served worse data than the live API. Paused
  pending a data-quality check of the equity/futures parquet files before
  deciding how (or whether) to use TradeStore as a cache layer.
- **Backend response caching** to reduce Fyers API call volume — proposed as
  the safer alternative to trusting TradeStore, not yet implemented.
- **Multi-broker abstraction** — designed for in the original architecture
  discussion, not built; Fyers only.
- **Persistence layer (Parquet/DuckDB)** — nothing is saved to disk; all
  state (footprint engine, ticks) is in-memory and lost on restart.
- **Backtesting / strategy engine, alerts, trade journal, paper trading,
  multi-chart layouts** — discussed as high-value next steps, not built.

---

## 7. How to Run

```powershell
# Backend
cd F:\Trade\TradingTerminal\backend
venv\Scripts\python -m uvicorn app.main:app --port 8000 --host 0.0.0.0

# Frontend
cd F:\Trade\TradingTerminal\frontend
npm run dev
```
Then open `http://localhost:3000`. First API call triggers Fyers' headless
TOTP login (reuses `BrokerHistoricalData/fyers/fyers_credentials.py` →
`F:\AlgoTrading\trade.yaml`); token caches ~23h after that.

**If the UI seems broken after an edit that should have worked:** kill both
`node`/`uvicorn` processes and restart fresh (see Bug #16 above) — this
resolved the large majority of "it's not working" reports this session that
turned out not to be code bugs.

---

## 8. Suggested Next Steps (not yet built, discussed as high-value)

Roughly in priority order for a real trader's day-to-day use:
1. **Alerts** (price/indicator/OI cross) — highest value-per-effort; closes
   the "can't watch the screen all day" gap.
2. **Backtesting** on the already-validated edges from `marketanalysis/`
   (gap-fill fade, pivot-reach) — connects this UI to the real research.
3. **Paper trading** — closes the loop from signal to reviewable outcome.
4. **Multi-chart/workspace layouts** — watch several symbols + footprint at once.
5. Persistence layer for the footprint engine (survive restarts without
   relying on the backfill workaround).
