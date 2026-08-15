# Topic 1 — Brokers & Historical-Data Fetching

> **THIS is the single source of truth for broker/data-fetch. Last updated 2026-08-13. The "2026-08-13 UPDATE" section at the bottom is the CURRENT state — read it first.** (`BrokerHistoricalData/MODIFICATIONS.md` is the older code-architecture log through 06-07.)

All code: `F:\Trade\BrokerHistoricalData\` — **reorganized 2026-07-07**: each broker's
credentials + fetcher script now live in their own subfolder (`icici/`, `fyers/`,
`angelone/`, `shoonya/`, `fivepaisa/`, `nse_bhavcopy/`). Shared infrastructure
(`broker_base.py`, `get_symbols.py`, `broker_capabilities.py`, `futures_contracts.py`,
`options_band.py`, `fetch_historical.py`, `test_login.py`, `status.py`, `checkpoints/`,
`logs/`) stays at the `BrokerHistoricalData/` root. The commands below (via
`fetch_historical.py`) are unaffected by the move — always run from the root folder.

## Purpose
Fetch historical OHLCV (+OI) from six sources, normalise to the master schema, and
write to per-symbol CSVs with checkpoint/resume.

## The 6 sources & what each covers
| Broker | Script | Covers |
|---|---|---|
| Fyers | `fyers_historical.py` | NSE equity/index daily+minute, NFO futures, MCX futures |
| AngelOne | `angelone_historical.py` | NSE equity/index, NFO futures+options, MCX |
| ICICI (Breeze) | `icici_historical.py` | NSE equity, NFO futures+options (no MCX) |
| Shoonya (Finvasia) | `shoonya_historical.py` | NSE equity/index, NFO futures, MCX |
| 5Paisa | `fivepaisa_historical.py` | MCX futures only (reliable) |
| NSE Bhavcopy | `nse_bhavcopy_historical.py` | NFO F&O end-of-day (free, no login) |

## Shared infrastructure
- `broker_base.py` — `BrokerBase` (logging, checkpoint/resume, SIGINT-safe), `TokenStore` (per-broker token cache, ~23h), `write_csv` (union cols, dedup, sort), and the **master schemas** (`MASTER_EQUITY / MASTER_FUTURES / MASTER_OPTIONS`).
- `broker_capabilities.py` — per-broker API limits, chunk sizes (candles/request), and blocked combinations; `validate_request()` pre-flight + `get_chunk_days()`.
- `get_symbols.py` — scripmaster download per broker (20h cache).
- `fetch_historical.py` — one entry point to run any broker, including **all in parallel**.

## How to run
```powershell
cd F:\Trade\BrokerHistoricalData

# single broker
python fetch_historical.py --broker fyers --exchange NSE --segment equity --freq daily

# ALL brokers in parallel (one subprocess each)
python fetch_historical.py --broker all --parallel

# dry run (no API calls)
python fetch_historical.py --broker all --parallel --dry-run

# list symbols
python fetch_historical.py --broker fyers --exchange NSE --segment equity --list-symbols
```

## Connection tester (run BEFORE any fetch)
`test_login.py` — pick a broker (or `all`) and verify login works WITHOUT
fetching data. Catches dead tokens / wrong creds before a long run.
```powershell
python test_login.py --broker fyers          # test one broker
python test_login.py --broker fyers --fresh  # clear cached token, force fresh login
python test_login.py --broker all            # test every broker
```
For Fyers it does a real `get_profile()` liveness check (token-expired = FAIL, not PASS).

## Authentication summary
| Broker | Method | Manual step needed? |
|---|---|---|
| Fyers | 3-level: cached token → `access_token.txt` → headless TOTP login (each candidate now **validated** before trust) | No (auto) |
| AngelOne | TOTP, cached 23h | No (auto) |
| ICICI | Browser SESSION_TOKEN | **Yes — refresh daily** at the login URL |
| Shoonya | TOTP seed (`FACTOR2`) | One-time: set TOTP seed |
| 5Paisa | API login | No |
| NSE Bhavcopy | None | No |

## ✅ Fyers — RESOLVED (2026-06-22)
- **Fyers login now PASSES** (`test_login.py --broker fyers` → profile OK).
- Root cause of earlier failure: `fyers_credentials.py` had drifted from the working UI config — wrong **PIN** and a **deleted Fyers app** (`TGAOLE31HM`, API `code -16`). Active app is `40RVFLUEFC`.
- **Fix — single source of truth:** `fyers_credentials.py` now reads FY_ID/TOTP_KEY/PIN/CLIENT_ID/SECRET_KEY/REDIRECT_URI from `F:\AlgoTrading\trade.yaml` (the same file the backtest UI uses), with hardcoded fallback. **Rotate Fyers creds in `trade.yaml` only.**
- **Stale-token bug fixed** in `fyers_historical.py get_access_token()`: cached token / `access_token.txt` is now validated with a `get_profile()` call before trust; a dead token falls through to headless login instead of silently shadowing it.

## ⚠️ Blockers before a clean parallel run
1. ~~**Fyers**~~ — RESOLVED (see above).
2. **Shoonya** — `FACTOR2 = "OTP"` will HANG in parallel (it prompts via `input()`). Change to your TOTP **seed** string in `shoonya_credentials.py`.
3. **ICICI** — `SESSION_TOKEN` looks like a placeholder; refresh it daily via the browser login URL before running.
4. **5Paisa** — `MCX_SCRIP` codes are hardcoded and rotate on contract expiry; verify against a fresh scripmaster.

## "Static IP" note
There is no true static-IP requirement. The only IP-sensitivity is **Fyers headless login** can be server-blocked; fallback is a manual browser login writing `access_token.txt`.

## Output folders (per broker, under `F:\Trade\Data\`)
Equity files use `SYMBOL-EQ.csv` (Fyers/AngelOne/Shoonya); others `SYMBOL.csv`. Full
folder map is in `BrokerHistoricalData/HISTORICAL_DATA_PIPELINE.md`.

## Credentials
All in `BrokerHistoricalData/*_credentials.py` (git-ignored via the `BrokerHistoricalData/` rule). Contains REAL keys — never commit.
**Fyers exception:** `fyers_credentials.py` no longer stores live values directly — it sources them from `F:\AlgoTrading\trade.yaml`. Edit credentials there.

---

# 2026-07-03 UPDATE — CURRENT STATE (read this first)

## What's working & daily-runnable (correct, verified data)
- **NSE equity** (daily + minute), **NSE index spot** (daily + minute), **MCX futures** (minute) — from **Fyers + ICICI**.
- Fyers equity daily = complete (2,420 universe). ICICI equity daily = complete (2,237).
- Both minute backfills running (durable). Verified full coverage (~243 trading days/yr).

## Daily runners (this is how you run it now — 2 scripts)
```powershell
cd F:\Trade\BrokerHistoricalData
python run_fyers.py     # ALL Fyers (equity+index+mcx+deferred-new minute), auto-login, resume-safe
python run_icici.py     # ICICI (paste fresh apisession when prompted), equity daily+minute
python status.py        # health check: LIVE PROCESSES + progress
cd F:\Trade && python -u market_db.py --ingest   # periodic: CSV -> TradeStore parquet
```
Other tools: `daily_update.py`, `test_login.py`, `fetch_historical.py`, `fyers_backfill.py`, `scan_minute_gaps_v2.py`, `refetch_day.py`.
Never-fetch-today: runs cap at **yesterday** (today's incomplete bars never stored).

## CRITICAL bugs fixed this session (were "fetching but no data saved")
1. **Fyers minute `range_to`=midnight** → dropped ~50% of trading days. Fixed to end-of-day. (Daily was safe; ICICI minute safe.)
2. **ICICI daily UTC boundary** (`_iso` 00:01Z) dropped the latest daily bar → widened daily fetch to a 7-day window.
3. **Token-expiry corruption** (both brokers) → wrongly marked symbols "no data — skip". Fyers now **re-logs-in + retries (self-healing)**; ICICI **aborts cleanly** (no headless login → re-run with fresh token). Reset 27 ICICI + 30 Fyers wrong-skips.
4. **ICICI stock_code mapping** — `get_names()` unreliable (marked 2,118 active stocks delisted). Now uses the official **Security Master** (`NSEScripMaster.txt` ExchangeCode→ShortName). If map unavailable → ABORT.
5. **412 holey Fyers-minute** symbols deleted + re-fetching clean.
Plus: get_symbols headerless-scripmaster parse; `-EQ-EQ.csv` dedup; is_done daily-rerun; inception discovery; per-chunk retry + timeout watchdog.

## Durability (jobs kept dying)
- Bash background = session-scoped; `Start-Process` = console-tied; **Task Scheduler = Access Denied (no admin)**.
- **WORKING method = WMI** `Invoke-CimMethod Win32_Process Create` (survives session/console).
- **Startup-folder launcher** `resume_fyers_fetch.bat` → auto-resumes Fyers on logon (survives PC restart). Nothing survives power-off except that. `status.py` = health check.

## Coverage — what we are NOT fetching (the big gap)
From the broker masters: NSE has **640 futures** + **~81,000 options**; MCX **150 futures** + **15,650 options**.
- ❌ **NSE Futures** (index + stock) — NOT fetched.
- ❌ **NSE Options** (index + stock) — NOT fetched (Fyers has NO options code; ICICI has a partial `_run_options`).
- ❌ **MCX Options** — NOT fetched.
- Historical F&O IS in the TradeStore from the original 30 sources (to ~2023-24); ongoing broker F&O fetch is **not wired**.

## Key finding — gaps are cross-broker, not same-broker
Refetching the SAME broker returns identical data (it only HAS up to the gap). Gaps ARE fillable **cross-broker** (ICICI had minutes Fyers lacked). **The TradeStore multi-source priority-dedup fills these on ingest** — that is the real "no gaps" mechanism. Where neither broker has data = genuine illiquidity. → per-broker gap-refetch shelved.

## NEXT — F&O build (5 phases; daily run stays 2 scripts)
Locked decisions (for a high-probability system): band = future's daily range **± 5% of price (±7% near expiry)**, rounded to strike interval; **minute** for NIFTY/BANKNIFTY (+FINNIFTY, top-20 stocks), **daily** for all banded; priority **NIFTY/BANKNIFTY → top stocks → rest → MCX**; **both brokers** for NSE F&O, **Fyers only** for MCX.
- **Phase 1 Futures (START HERE):** enumerate contracts from masters; build Fyers NFO-futures path (`NSE:NIFTY25JANFUT`, daily+minute, capture `oi`+`expiry`); fix ICICI futures (`product_type="futures"`+expiry — currently uses `"cash"`, a bug); store `MASTER_FUTURES`. Test NIFTY/BANKNIFTY.
- **Phase 2 Banding:** `options_band.py` — future OHLC → strike band.
- **Phase 3 Options:** build Fyers options fetcher (none exists); extend ICICI `_run_options` (use master's `ExpiryDate`, not "every Thursday"; add banding).
- **Phase 4:** ingest futures+options → TradeStore.
Build while backfills run (code doesn't touch API); coordinate the RUN to avoid rate contention.

## Open items
- [ ] Let Fyers + ICICI minute backfills finish (running now, durable)
- [ ] Run `run_fyers.py` once for the existing-1,990 minute + index/mcx minute catch-up (were stale/holey)
- [ ] **TradeStore ingest** (`market_db.py --ingest`) — pending since 2026-06-16
- [ ] **Build F&O — Phase 1 (NIFTY/BANKNIFTY futures)** then banded options
- [ ] (legacy) Shoonya TOTP seed, 5Paisa MCX scrip codes if those brokers are used

## Security note (from earlier session)
`fyers_credentials.py` sources from `F:\AlgoTrading\trade.yaml`. FTP passwords + a GitHub PAT were exposed in `F:\TradeStore_git` git history and pushed — **assume compromised, rotate.** Broker credential files are git-ignored.

---

# 2026-07-07 UPDATE — F&O Phase 1-3 complete (Fyers), reorg, ICICI credentials lost

## F&O build — Fyers side is DONE for NIFTY/BANKNIFTY
- **Phase 1 (futures):** built `futures_contracts.py` — enumerates live NIFTY/BANKNIFTY contracts from the Fyers scripmaster with real expiry dates. Caught and fixed a real bug: `cont_flag="1"` silently returns a continuous/back-adjusted series regardless of the literal contract ticker — switched to `cont_flag="0"` + bounded the fetch window to each contract's real ~100-day life. Daily + minute both fetched and verified correct.
- **Phase 2 (banding):** `options_band.py` — daily strike band `[low×(1−pct), high×(1+pct)]` per contract-day, 7% only within 3 *real* trading days of actual expiry (bug caught: was originally measuring "near expiry" against the last row of *fetched* data, not the contract's real expiry — fixed). Strike interval derived from the live scripmaster's actual min-gap-near-money (confirms standard 50/NIFTY, 100/BANKNIFTY).
- **Phase 3 (options fetch, new code):** extended `fyers_historical.py` with `--segment options` for NFO — enumerates the banded contract list from Phase 2, fetches each bounded to its real life. **Daily: 792/1028 contracts have data** (rest are illiquid strikes, confirmed 0-volume days, not errors). **Minute: 725/1028 contracts, 4.8M rows** — completed after one transient auth hiccup mid-run (re-login failed once, but a manual fresh-login+profile-check succeeded immediately after; resumed cleanly via checkpoint, no data lost).
- **Still NOT reachable via Fyers:** minute data for **expired** contracts (NSE's live scripmaster has no record of them once they expire) — this is an architectural limit, not a bug. Gap: futures-minute 2024-01-25→2026-04-28 (~2.3yr), options-minute entirely pre-live-contract history. **ICICI was going to be tested for this** (Breeze takes an explicit `expiry_date` param, not a scripmaster lookup, so it might not have the same limit) — blocked by the credentials incident below.
- **NSE Bhavcopy backfill closed the two DAILY gaps** (2023-04-14→2026-07-03, 792 trading days): found+fixed a real bug where holidays were retried with the same 60s/300s/900s backoff as genuine failures (burned ~6min/holiday); found+fixed an Akamai TLS-fingerprint block (not IP-based — confirmed by testing 2 different public IPs, both blocked; a real browser worked fine) by swapping `requests` for `curl_cffi.requests.Session(impersonate=...)`.
- **`market_db.py` wired for Phase 4 ingest** (not yet run): added `NSE-Bhavcopy-FO-Options-2023on` / `-Futures-2023on` sources (splits FUT vs CE/PE rows from the normalized day-CSVs) and `Fyers-NFO-IndexFutures-Minute`. Fixed two real ingest bugs found while wiring this: (1) `_root()`/`_expiry()` regex parsers don't understand Fyers' year-first ticker format (`NIFTY26JULFUT`) and would silently collapse all 3 monthly contracts into one row — now a real `expiry` column from the file wins over the parsed fallback; (2) options ingest needed a way to derive `underlying` from a contract ticker like `NIFTY26JUL24500CE` (`underlying: "from_ticker"` config flag added).

## ⚠️ ICICI credentials LOST (2026-07-07 ~22:37)
`icici_credentials.py` was found completely empty (0 bytes) — not just an expired `SESSION_TOKEN`, but **`API_KEY` and `SECRET_KEY` are gone too**. No recovery path found: no `.bak`, not in git (file is git-ignored by design), `__pycache__` bytecode was already regenerated from the empty file, not in `F:\AlgoTrading\trade.yaml` (unlike Fyers). Likely cause: a race condition — the separately-running `run_icici.py` job was mid-refresh (log shows a session-refresh attempt logged at the *exact* same timestamp the file went empty) and something collided with a write. **ICICI is fully blocked until the user re-supplies `API_KEY`/`SECRET_KEY`** from ICICI's Breeze developer portal (not recoverable from any file on disk).

## Folder reorg (2026-07-07)
Per-broker code separated into subfolders (`icici/`, `fyers/`, `angelone/`, `shoonya/`, `fivepaisa/`, `nse_bhavcopy/`) — credentials, `*_historical.py`, and broker-only runner scripts moved; shared infra (`broker_base.py`, `get_symbols.py`, `broker_capabilities.py`, `futures_contracts.py`, `options_band.py`, `fetch_historical.py`, `test_login.py`, `status.py`, `checkpoints/`, `logs/`) stays at `BrokerHistoricalData/` root. Every hardcoded cross-file path fixed and verified (import tests, `fetch_historical.py --broker all --parallel --dry-run`, `test_login.py --broker fyers`, `status.py` all pass). Windows Startup launcher (`resume_fyers_fetch.bat`) updated to `cd` into `fyers/` before running `autostart_fyers.py`. See `BrokerHistoricalData/README.md` for the full new layout.

## Open items (superseded — see 2026-07-14 UPDATE below for current state)
- [x] **ICICI credentials** — user re-supplied API_KEY/SECRET_KEY; confirmed working
- [ ] **Phase 4 ingest** — `market_db.py --ingest` wired for the new sources but not yet run
- [ ] **Stock-level F&O** — not started (same Phase 1-3 code, swap underlying list; priority order was NIFTY/BANKNIFTY → top stocks → rest → MCX)
- [ ] **MCX options** — not started, zero code exists (15,650 contracts)
- [x] Futures/options minute for expired contracts — CONFIRMED FEASIBLE via ICICI Breeze (explicit `expiry_date` param works, unlike Fyers' scripmaster-only limit); backfill in progress, see below

---

# 2026-07-14 UPDATE — ICICI historical F&O backfill live; major data-contamination fix; circuit breaker built

## ICICI expired-contract historical F&O — CONFIRMED WORKING, backfill IN PROGRESS
Unlike Fyers (which can only enumerate currently-live contracts from its scripmaster),
**ICICI Breeze can serve historical/expired contract data directly** via an explicit
`expiry_date` param — confirmed empirically. This unblocks the 2024-01→2026-04 gap that
Fyers architecturally cannot fill.
- **Real expiry dates** are derived from the NSE bhavcopy archive, self-confirming: a file
  dated exactly the expiry date with a matching FUT row `expiry == that date` — NOT a union
  of every expiry label ever seen (NSE revises expiry dates mid-life, e.g. BANKNIFTY
  Mar-2024 changed `03-28 → 03-27`). See `icici/icici_expiry_calendar.py`.
- **Strike interval** derived from the MIN gap between strikes near the money (NIFTY=50,
  BANKNIFTY=100), not mode/average (far-OTM strikes have wider gaps).
- **Futures backfill: COMPLETE.** All real expiries fetched.
- **Options backfill: IN PROGRESS**, running in cycles (session degrades roughly every
  240–720 contracts, circuit breaker below catches it cleanly, user supplies a fresh
  token, job resumes from checkpoint). Progress: `ICICI-Option-Minute` folder at 2,680+
  files and climbing as of 2026-07-14 15:36. Resume command:
  ```powershell
  cd F:\Trade\BrokerHistoricalData
  python icici/icici_historical.py --exchange NFO --segment options --freq minute --historical --hist-from 2024-01-25 --hist-to 2026-04-28
  ```
  (edit `SESSION_TOKEN` in `icici/icici_credentials.py` with a fresh token first, then
  verify via `test_login.py --broker icici` before launching.)

## Circuit breaker for silent session degradation — BUILT, unit-tested, PROVEN IN PRODUCTION
A real incident during this work: ICICI's session silently degraded and returned clean
empty results for **40+ hours** with zero real writes and zero errors — undetected by the
existing SessionExpired text-pattern checks. Per explicit user direction ("stop the task
immediately and ask for the new token" — do NOT silently poll/retry), rebuilt the
degradation handling in `icici/icici_historical.py`:
- `_session_is_healthy(breeze)` — new staticmethod, makes a real API call
  (`get_customer_details`) rather than just checking for absence-of-exception.
- Circuit breakers on both historical loops: `MAX_CONSECUTIVE_EMPTY` (30 options / 10
  futures), `HEALTH_CHECK_EVERY` (40 options / 15 futures) proactive checks.
- `_wait_for_fresh_session()` rewritten from a silent-polling design to an immediate
  **hard stop** — always returns `None`, logs a clear "need fresh token" message, never
  auto-retries.
- Verified via unit test (mocked bad session + always-empty fetch): breaker fires within
  exactly 30 calls, PASS. Since deployment, has fired correctly on at least 2 real
  session-degradation events in production — job stopped cleanly, resumed instantly once
  a fresh token was supplied. **This is now the working pattern for any broker code that
  polls a session-based API.**

## Major data-contamination discovery and fix (Fyers + ICICI equity)
A significant fraction of historical equity CSVs were mixing raw broker-column rows
(`stock_code`/`exchange_code`, ICICI's native format) with correctly normalized
(`symbol`/`exchange`/`source`) rows in the **same file** — a symptom of `symbol` never
being backfilled onto older rows, leaving them permanently "orphaned" and un-mergeable
across broker sources.
- **Fyers:** 127 minute-equity files fixed.
- **ICICI:** ~4,700 files initially flagged; final verified fix = **462/462 remaining
  files fixed + independently verified, 0 errors** (daily was already 100% clean from a
  prior pass — 558 fixed there). Fix script: `_clean_icici_equity.py` (v3) —
  reconstructs `symbol`/`exchange`/`source` on orphan rows, drops genuine
  tagged-vs-orphan conflicts, resolves internal duplicate timestamps from overlapping
  fetch windows, **re-reads and independently verifies every written file** (row count,
  zero NaN symbols, zero duplicate datetimes, single symbol per file) rather than
  trusting a successful `.to_csv()` call.
- Confirmed via code review: TradeStore's `market_db.py` enforces one canonical schema
  (`MASTER_EQUITY/FUTURES/OPTIONS`) uniformly regardless of broker — each source's raw
  columns are normalized via its own `col_map` first, so this contamination was
  broker-CSV-layer only, not a TradeStore schema issue.

## Two disk-space emergencies during the cleanup — both resolved
- **F: drive hit 0.22GB free** — root cause: cumulative data growth + diagnostic backup
  copies of huge files made during investigation. Fixed by moving backups to E:.
- **E: drive then hit 0.00GB free** — backups had accumulated to 62.3GB. Fixed by
  deleting already-fully-verified Fyers + ICICI-Daily-EQ backups (zero risk — confirmed
  complete before deletion).
- The cleanup script (`_clean_icici_equity.py` v3) now checks **both** F: and E: free
  space every 5 files (was every 50 — too coarse, let space run out mid-batch on large
  files) with a 5GB safety margin on both drives, and halts immediately if breached.

## TradeStore wrong-symbol-name discovery — FLAGGED, EXPLICITLY DEFERRED
While tracing the contamination above, found that **TradeStore itself** (not just the
broker CSV staging area) has 2,101 daily + 2,117 minute symbol folders under **ICICI
isec codes** (e.g. `EVEKAN`) instead of real NSE symbols (`EKC`). User's explicit
instruction: **"First fix ICICI then we will think about tradestore"** — not touched
this session. Next session: needs a isec-code → NSE-symbol mapping (via the Security
Master, same source already used for `stock_code` normalization) and a folder
rename/merge pass, with the same independent-verification discipline as the equity fix
above.

## `E:\HistoricalData` (38.45GB zips + ingest scripts) — audited at a glance, DEFERRED
User surfaced a separate `E:\HistoricalData` folder (zip archives + `*_ingest.py`
scripts in the repo root — `angelone_indices_ingest.py`, `bhavcopy_ingest.py`,
`fivepaisa_ingest.py`, `hist_options_ingest.py`, etc.) as a possible additional/older
data source. Explicit instruction: **"for now lets keep it aside once ICICI and fyers
tasks are done. Then merge can happen anytime."** Not investigated in depth — no
overlap/dedup analysis done yet.

## Live status snapshot (2026-07-14 15:36)
- **ICICI options historical backfill:** RUNNING, healthy, `ICICI-Option-Minute` at
  2,680+ files and climbing, session token good, circuit breaker armed.
- **Fyers:** RUNNING, healthy, on minute-equity inception-discovery pass for newer
  listings (e.g. `GROWWSC250`); had one clean self-resolved auth abort/restart cycle
  overnight (2026-07-14 ~06:00) — no data lost, resumed via checkpoint.
- Both processes durable (WMI-launched / startup-folder-launched per the durability
  section above); `status.py` remains the fast way to check both.

## Open items (current, supersedes all earlier "Open items" blocks in this file)
- [ ] **ICICI options backfill** — let it keep running; supply a fresh `SESSION_TOKEN` in
      `icici/icici_credentials.py` whenever the circuit breaker stops it (expect this to
      happen periodically — it is the intended, correct behavior)
- [ ] **TradeStore wrong-symbol-folder fix** (2,101 daily + 2,117 minute, ICICI isec
      codes vs. real NSE symbols) — deferred, do after ICICI/Fyers backfills finish
- [ ] **`E:\HistoricalData` audit/merge** (38.45GB) — deferred, do after ICICI/Fyers
      backfills finish
- [ ] **Phase 4 ingest** — `market_db.py --ingest` wired for NFO sources but not yet run
- [ ] **Stock-level F&O** (beyond NIFTY/BANKNIFTY) — not started
- [ ] **MCX options** — not started, zero code exists
- [ ] Root-cause the recurring **log-file-freezing** anomaly (both ICICI and Fyers logs
      have periodically stopped updating while real file writes continued correctly —
      confirmed non-data-affecting via file timestamps each time, but reduces monitoring
      reliability; workaround = check file counts/timestamps directly, not just log tail)

---

# 2026-08-13 UPDATE — Fyers BSE/BFO/CDS build complete; ICICI BSE equity + stock-level F&O wired; concurrent-ICICI-session risk found

## Fyers — full BSE ecosystem + stock-level NFO/BFO + CDS futures, ALL BUILT and VERIFIED
Triggered by "are all brokers fetching all possible data?" audits. Everything below was
proven with a real API call before being wired into the daily `run_fyers.py` cycle, not
just code-reviewed:
- **BSE equity** (daily+minute) — group-suffix scheme (A/B/T/M/X/Z/TS/MT/ZP/XT/P/E) via
  new `get_symbols.fyers_bse_suffix_map()` (BSE has no single uniform suffix like NSE's
  `-EQ`).
- **BSE index** (SENSEX, BANKEX, daily+minute).
- **BFO futures + options** (SENSEX/BANKEX index + ~15 stocks, 17 underlyings total) —
  options use per-week banding (`build_bands_bfo()`) since BSE options are weekly, unlike
  NFO's static monthly bands.
- **NFO stock-level futures+options** — expanded from NIFTY/BANKNIFTY-only to the full
  live universe (208 underlyings, ~203 stocks), queried live from the scripmaster
  (`_nfo_full_underlyings()`) rather than a hardcoded list, so it self-updates as NSE
  adds/removes F&O eligibility.
- **CDS futures** (USDINR/EURINR/GBPINR/JPYINR, weekly+monthly). **CDS options explicitly
  NOT built** — same class of gap as BFO options originally were (weekly numeric expiry
  code needs its own banding work); documented as a follow-up in `run_fyers.py`'s
  docstring, not scheduled.
- `run_fyers.py` now runs 20 stages end-to-end (was ~10); confirmed a full cycle completes
  with all stages `OK`.
- Real bugs fixed along the way: `--symbol`/`--symbols-file` override skipping expiry-map
  build (hit 3x across BSE equity/BFO/NFO/MCX — fixed with unconditional rebuild guards);
  `fetch_candles()` hardcoded 6-column DataFrame crashing on BFO/CDS's real 7th (OI)
  column; `get_equity_symbols()` wrongly merging NSE-legacy folder into BSE stats.

## ICICI — BSE equity + stock-level NFO F&O wired (code done, verified via raw API, NOT YET FULLY RUN)
Same audit applied to ICICI, which found two matching gaps:
- **BSE equity** — confirmed via live test (`RELIANCE`/`RELIND` with `exchange_code='BSE'`)
  that Breeze accepts the **same isec stock_code** across NSE/BSE listings of one company
  (cross-checked via ISIN) — zero new stock-code infra needed, just a second pass with
  `exchange_code='BSE'`. Wired into `run_icici.py` (auto-runs after the NSE equity pass
  unless `--skip-bse`).
- **Stock-level NFO futures+options** — confirmed via live test (ONGC futures + ONGC 250 CE
  options, both returned real OHLCV+OI) that the existing expiry/banding infrastructure
  (`icici_expiry_calendar.py`) was already underlying-agnostic; only needed a
  stock→isec-code map, built from `FONSEScripMaster.txt` via new
  `full_underlying_code_map()` in `icici_historical.py` (214 underlyings vs. the old 2).
- Real bug fixed: `exch_for_api` was sending `exchange_code="NFO"` for ANY non-NSE equity
  call (should only apply to F&O segments) — fixed to key off `segment`, not `exchange`.

## ⚠️ NEW RISK — concurrent ICICI sessions, found this session
User flagged that ICICI/Breeze likely has a hard limit on simultaneous sessions per
`SESSION_TOKEN`. This had NOT been hit as a problem yet (both a `run_icici.py` equity/BSE
job and a separate `icici_historical.py --historical` F&O backfill job were briefly run
at the same time and both were writing real data with no visible errors), but given the
circuit-breaker precedent (ICICI degrades **silently**, not with a clean error — see
2026-07-14 section above), running two ICICI processes concurrently is not safe to rely
on just because it looked fine for a few minutes.
- **Action taken:** killed the concurrent F&O backfill process (PID 10056,
  `icici_historical.py --exchange NFO --segment options --freq minute --historical`),
  left only the single `run_icici.py` (equity+BSE) job running.
- **New standing rule: run only ONE ICICI process at a time.** `run_icici.py`'s equity+BSE
  pass will itself need to be followed by the stock-level F&O backfill sequentially, not
  in parallel — do not relaunch the historical F&O backfill until the equity/BSE pass now
  running has finished (or been intentionally stopped).
- Not yet verified: whether ICICI actually *rejects/errors* a second concurrent session,
  or silently corrupts/degrades one of the two (more consistent with the known
  silent-degradation pattern). Untested — the safe assumption until proven otherwise is
  the worse one (silent corruption), hence the one-process-at-a-time rule above.

## Live status snapshot (2026-08-13 ~14:40)
- **ICICI:** `run_icici.py` (PID 14772) running — NSE equity daily pass complete
  (3/2237 symbols had new rows, i.e. most already current), NSE equity minute pass now
  in progress (`symbols=2800`); BSE equity pass and the 214-underlying stock-level F&O
  backfill have NOT started yet (queued behind this run, or need a manual resume — check
  before assuming they're running).
- **Fyers:** last confirmed via a full `RUN FYERS DONE` cycle with all 20 (now more)
  stages `OK`, including live-tested 622 real NFO stock futures contracts enumerated.
  Not re-verified as still running in this update — check `status.py` / process list
  before relying on this.
- Session token in use: `56681615` (may need refreshing again soon per the ~daily
  ICICI expiry pattern).

## Carried-over deferred items (unchanged, still not started)
- [ ] **TradeStore wrong-symbol-folder fix** (2,101 daily + 2,117 minute, ICICI isec
      codes vs. real NSE symbols)
- [ ] **`E:\HistoricalData` audit/merge** (38.45GB zips + `*_ingest.py` scripts in repo
      root — `angelone_indices_ingest.py`, `bhavcopy_ingest.py`, `fivepaisa_ingest.py`,
      `hist_options_ingest.py`, etc. — possible older/additional data source, no
      overlap/dedup analysis done)
- [ ] **Phase 4 ingest** — `market_db.py --ingest` wired for NFO sources but not yet run

## Open items (current, supersedes all earlier "Open items" blocks in this file)
- [ ] **Run ICICI jobs ONE AT A TIME** — do not relaunch the stock-level F&O backfill
      until the currently-running equity+BSE pass finishes or is deliberately stopped
- [ ] Verify Fyers is still running its expanded 20-stage cycle (not confirmed live in
      this update)
- [ ] Continue supplying fresh ICICI `SESSION_TOKEN` on circuit-breaker stops (routine)
- [ ] CDS options for Fyers — deferred, not started
- [ ] TradeStore wrong-symbol-folder fix, `E:\HistoricalData` audit/merge, Phase 4
      ingest — all still deferred (see above)
