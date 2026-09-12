# Topic 1 — Brokers & Historical-Data Fetching

> **THIS is the single source of truth for broker/data-fetch. Last updated 2026-09-12. The "2026-09-12 UPDATE" section at the bottom is the CURRENT state — read it first.** (`BrokerHistoricalData/MODIFICATIONS.md` is the older code-architecture log through 06-07.)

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

## Open items (superseded by 2026-08-20 UPDATE below — kept for history)
- [x] **Run ICICI jobs ONE AT A TIME** — still the standing rule, now battle-tested
      across a full session of repeated token expiries (see below)
- [x] Verify Fyers is still running its expanded cycle — confirmed live 2026-08-18/19/20
- [ ] CDS options for Fyers — deferred, not started
- [ ] TradeStore wrong-symbol-folder fix, `E:\HistoricalData` audit/merge, Phase 4
      ingest — all still deferred

---

# 2026-08-18 to 2026-08-20 UPDATE — market_db.py bugs found+fixed, backfill priority reordering, ongoing max-history fetch for NIFTY/BANKNIFTY futures+options

Context: this stretch of sessions covered two threads that turned out to intersect
heavily with broker/data-fetch — extensive strategy backtesting (see
[[backtest-session-findings]] for the strategy results themselves) kept surfacing real
TradeStore/ingestion bugs, which led into a sustained push to maximize ICICI/Fyers
historical depth for NIFTY/BANKNIFTY futures+options specifically (the gamma-blast/
hero-zero backtest thread needed real intraday options data beyond the existing
2021-2022 VEGE-sourced window).

## Two real market_db.py bugs found and fixed (full detail: market_db_CHANGES.md / [[market-db-changes]])

1. **Intraday-collapse bug in `_validate()`** (2026-08-18) — a blanket rule written for
   legacy ICICI daily-mislabeled-as-intraday sources was firing on ANY options source
   with intraday timestamps, silently collapsing real per-minute data down to 1 row/day.
   Caught when a newly-wired `ICICI-NFO-Options-Minute-NIFTY` source's ingested rows all
   showed `00:00:00` instead of real times. Fixed by gating the collapse behind
   `freq != "minute"`. 111,408 corrupted rows purged and re-ingested clean.

2. **Symbol-suffix-split bug in `_read_csv()`** (2026-08-19) — suffix-stripping (`-EQ`/
   `_EQ`) was only wired for `symbol_from: "filename"` sources; any `symbol_from: "col"`
   source (e.g. `Fyers-Daily-EQ-Current`) skipped it, silently creating a SECOND
   TradeStore folder per stock (`TRENT-EQ` alongside `TRENT`) holding all the current
   2024-2026 data invisibly. Affected 190 equity symbols. Fixed in `_read_csv()`; all
   190 already-split folders repaired via a one-off merge script
   (`F:\Trade\research\repair_eq_suffix_split_20260819.py`, 0 errors);
   `master_eq_daily.parquet` rebuilt. New standing rule saved:
   [[tradestore-single-symbol-convention]] — **one canonical symbol folder per stock,
   always; check for this failure mode before trusting any new `symbol_from: "col"`
   source at scale.**

## ICICI/Fyers priority reordering — NIFTY/BANKNIFTY were being fetched LAST

Found two separate "wrong order" bugs, both fixed:
- **Fyers** (`run_fyers.py`): NFO/BFO options band+minute+daily was ~15th of 20 pipeline
  stages, behind equity/index/futures. Reordered to run FIRST.
- **ICICI** (`icici_historical.py --historical`, both futures and options segments):
  `full_underlying_code_map()`'s natural iteration order put NIFTY/BANKNIFTY at
  positions 214-215 of 216 underlyings — dead last, would have delayed index-level
  history by a week+. Fixed via a wrapper,
  `F:\Trade\BrokerHistoricalData\icici\run_futures_index_first.py`, which
  monkey-patches the map to put NIFTY/BANKNIFTY/FINNIFTY/MIDCPNIFTY first (Python
  resolves the module-global lookup inside `_run_historical_index_futures`/
  `_run_historical_index_options` at call time, so an external monkey-patch takes
  effect). **Apply the same wrapper to the options-historical run too, not just
  futures — same underlying-ordering bug applies there and hasn't been separately
  verified fixed.**

## ICICI session-token instability — confirmed, worse than "expires ~daily"

Across this session the ICICI futures backfill died on session expiry **5 separate
times** (2026-08-18 evening through 2026-08-20 early morning), with gaps between
deaths ranging from ~20 minutes to ~10+ hours — not a clean "once a day" pattern.
Every death was silent/clean (no auto-retry, explicit instructions printed, matches
the existing circuit-breaker design from 2026-07-11) — never a silent-corruption case,
which is reassuring re: the concurrent-session risk flagged 2026-08-13, but the
refresh cadence needs to be treated as "could happen anytime," not "once a day." One
of these overlapped with a genuine machine reboot (2026-08-19 19:49:48) that killed
ICICI futures, the ICICI local re-ingestion, AND Fyers simultaneously — not a broker
issue, just worth remembering a full-system restart takes out all three at once with
no error trail (all three logs just stop mid-line, no exception).

**Routine now well-established**: user does the manual browser login (Breeze has no
headless option), pastes `apisession` into `SESSION_TOKEN` in `icici_credentials.py`
(line 15) — **Claude cannot and will not do this step itself, even given the raw
token value, per a hard policy boundary** — then Claude verifies via `test_login.py
--broker icici` before relaunching the exact same checkpoint-safe command.

## Live status snapshot (2026-08-20 ~01:35)
- **ICICI futures backfill** (`run_futures_index_first.py --segment futures
  --hist-from 2011-01-01`): running (relaunched ~01:32 after the most recent token
  refresh), 0 errors this run. NIFTY+BANKNIFTY confirmed fully backfilled 2011→2026
  (reached SHRIRAMFIN, far past both alphabetically-reordered index underlyings)
  before earlier deaths; currently cycling back through recent-year gaps for
  further-alphabet stock underlyings (SHRIRAMFIN at expiry 2026-05-26 as of this
  snapshot). Full 216-underlying universe completion is a multi-day project at
  observed per-contract rate (~1.5-2 min/contract, 6,321 total expiries) — not
  expected to finish unattended given the token-refresh cadence above.
- **ICICI options-minute re-ingestion** (LOCAL — reads already-downloaded CSVs into
  TradeStore, no broker session involved, unaffected by ICICI token deaths):
  NIFTY at ~2,830/4,414 files (~64%) as of this snapshot, 0 errors. BANKNIFTY not yet
  started (processes after NIFTY completes).
- **Fyers** (`run_fyers.py`, reordered): running, actively fetching real NFO
  options-minute contracts (~5,066 files, up from a pre-session baseline of 3,601).
  BFO options-minute unchanged at 358 files — still queued behind NFO in the cycle,
  not yet reached in any observed run this session.
- **ICICI options historical fetch** (broker-side, the counterpart to the local
  re-ingestion above): was paused mid-session in favor of running futures-max-history
  first (smaller combinatorial space, actually completable) — **not currently
  running**, needs to be explicitly relaunched (with the same index-first wrapper,
  currently only built for the futures segment invocation) once futures reaches a
  natural stopping point or the user wants to prioritize it instead.

## New standing rules from this stretch
- [[tradestore-single-symbol-convention]] — one canonical symbol folder per stock,
  always; check any new `symbol_from: "col"` source for suffix leakage before trusting
  it at scale.
- Before promising a stock-universe backtest, verify actual per-symbol date coverage
  in `master_eq_daily.parquet` rather than assuming full history — most of the
  4,222-symbol panel only has continuous data to ~mid-2023; real NSE equity bhavcopy
  (not yet fetched — see [[backtest-session-findings]] "scope out" discussion) would
  be the correct long-term fix, not broker feeds.
- A full machine reboot silently kills every background broker/ingestion process at
  once with no error trail in their logs — check `LastBootUpTime` via
  `(Get-CimInstance Win32_OperatingSystem).LastBootUpTime` if multiple independent
  jobs appear dead simultaneously with no errors logged.

## Open items (current, supersedes all earlier "Open items" blocks in this file)
- [ ] **CONFIRMED PLAN (2026-08-21): once the ICICI futures backfill finishes, switch
      immediately to the ICICI options historical fetch**, scoped to close the real
      gap between the existing 2021-2022 (VEGE/NSE) and 2024-2026 (ICICI) NIFTY/
      BANKNIFTY options-minute eras — i.e. `--segment options --hist-from 2022-11-01
      --hist-to <today>` (VEGE/NSE coverage ends 2022-11-24; slight overlap for
      safety). Use the SAME wrapper as futures
      (`icici/run_futures_index_first.py` — it's segment-agnostic despite the
      filename, works for `--segment options` too via the same monkey-patched
      `full_underlying_code_map()`) so NIFTY/BANKNIFTY still go first. This closes
      the item below about applying the reordering wrapper to options.
- [ ] Continue supplying fresh ICICI `SESSION_TOKEN` on circuit-breaker stops — happens
      unpredictably, budget for it every check-in, not just "once a day"
- [ ] NSE equity bhavcopy — scoped but not started (fixes the real ~4,032-symbol
      coverage gap in `master_eq_daily.parquet`); needs confirming NSE's current
      equity-bhavcopy URL/format before building the fetcher (existing F&O bhavcopy
      fetcher's Akamai-bypass infra is reusable, URL/schema are not)
- [ ] CDS options for Fyers — deferred, not started
- [ ] TradeStore wrong-symbol-folder fix (the OLD ICICI isec-code one from 2026-07-07,
      distinct from the -EQ suffix bug fixed this session), `E:\HistoricalData`
      audit/merge, Phase 4 ingest — all still deferred

---

# 2026-08-21 UPDATE — real root cause of the "fake fully backfilled" claim found + fixed; Q:\HistoricalData archive discovered and used to close 5 of 6 partial/missing futures years

## The actual root cause of every "2011→2026 backfill" claim this session being wrong

Traced fully: `icici_expiry_calendar.py`'s `historical_futures_expiries()` AND
`historical_band_strikes()` (the functions that hand ICICI's historical fetcher
which expiry dates to even attempt) both read EXCLUSIVELY from
`F:\Trade\Data\NSE-Bhavcopy-FO-CSV`, which only has data from **2023-04-14
onward** (confirmed via that file's own docstring). Passing `--hist-from
2011-01-01` on the CLI has been silently ineffective all session — the
calendar generator had zero expiries to return before that date, for ANY
underlying, no matter how long the backfill ran. This is why NIFTY/BANKNIFTY
were never actually "fully backfilled 2011→2026" despite being reported as
such earlier — that claim was inferred from watching the process move past
them alphabetically, not from checking real per-year date coverage. **Lesson:
always verify with a per-year `COUNT(DISTINCT date::DATE)` query, never infer
completeness from process order.**

Fixed for 2010-2019: extended `historical_futures_expiries()` in
`icici_expiry_calendar.py` to also merge expiries from
`E:\python\4.Fyers\Data-HistoricalBulk\NSE F&O Bhavcopies 2010-2019` (10
yearly folders, real FUT rows, same self-confirmation logic). This fix does
NOT need a separate change for `historical_band_strikes()` — that function
already reads the same `NSE-Bhavcopy-FO-CSV` folder that the new NSE
bhavcopy fetch (see below) writes into directly, so it inherits new date
coverage automatically once files land there.

## Verified Breeze genuinely serves old expired-contract minute data (2019) — the gap IS fillable, just needed the calendar fix

Live-tested `fetch_futures()` directly against a real NIFTY contract expiring
2019-10-31 (expiry date sourced from the 2010-2019 bulk archive) — **1,000
real per-minute rows came back**, plausible Oct-2019 NIFTY levels. Confirms
there is no broker-side depth limit blocking 2019-2020 — the only blocker was
ever the empty expiry calendar. Once a data source hands ICICI a real expiry
date for an old contract, it returns real data.

## NSE bhavcopy fetch for 2019→2023-04-13 (daily calendar coverage) — LAUNCHED, then STALLED on external NSE outage

Launched `nse_bhavcopy_historical.py --from-date 2019-01-01 --to-date
2023-04-16` (1,119 missing trading days) to populate the same
`NSE-Bhavcopy-FO-CSV` folder both expiry-calendar functions read, closing the
2020→2023-04-13 window they still can't see. **Killed after ~15 minutes** —
every single date was timing out, traced to `nsearchives.nseindia.com` (the
archive CDN) being unreachable while `www.nseindia.com` (main site) responded
fine — confirmed via a direct `curl_cffi` test against a URL we KNOW worked
before (one of the 808 already-downloaded dates). This is an NSE-side issue,
not a bug in our fetcher or a rate-limit from our side. **NOT relaunched by
end of session — needs a connectivity check before retrying** (test
`nsearchives.nseindia.com` reachability first; if still down, wait and retry
rather than burn hours on repeated 30s timeouts × 3 URL patterns × 3 retries
per date).

## MAJOR DISCOVERY: `Q:\HistoricalData` — a large, previously-flagged-but-never-audited archive, genuinely closes most of the remaining futures gaps

This is the same folder referenced in the 2026-07-14 update as `E:\HistoricalData`
(deferred, "keep it aside... merge can happen anytime") — it had actually
moved to the `Q:` drive at some point and was never re-located/checked. Found
by directly asking to check `Q:\`. Contents (partial inventory, not
exhaustive):

- **`NSE_Equity_Futures_iEOD.zip` (3.5GB)** — same source as the already-wired
  `NSE-iEOD-Futures` config, but this COPY has more complete date coverage
  than whatever got ingested originally. Real NIFTY/BANKNIFTY (+ index,
  + F1/F2 continuous futures) minute data, years 2012-2023 present.
  **This is what closed the gaps below.**
- **`NSE_Historical_Data_2015_2022.zip` (7.2GB)** — real per-stock equity
  minute data 2015-2022 (verified ZOMATO from its actual 2021 IPO listing
  date). NOT used yet this session — this is the candidate fix for the
  SEPARATE equity-coverage gap (~4,032 symbols stuck at mid-2023, see
  [[backtest-session-findings]] VCP test) — bigger and faster than building
  an NSE equity-bhavcopy fetcher from scratch. Not yet extracted/ingested.
- `Historical Options Data - Nifty and BankNifty.zip` — checked, all
  VEGE-branded 2021-2022 files, duplicate of data already in TradeStore, not
  useful.
- **Not yet checked**: `Data.zip` (6.9GB), `Sttocks-Data.zip` (6.9GB, note
  the typo in the actual filename), `minute-002.zip` (2.9GB),
  `Nse_Historical_Data-main.zip` (4.6GB), `Nse_Historical_Data_2026-main.zip`.

### Extraction/ingestion method used (repeatable pattern for future gap-fills)
1. Identify the archive's internal structure per year (varies: 2019/2020/2018
   use per-day nested zips `YEAR/MON/DDMONbhav.zip`; 2015/2016 use flat
   per-month files `YEAR/MON/SYMBOL.txt` — check both patterns, don't assume).
2. Extract ONLY the `_F1`/`_F2` continuous-futures files (skip bare
   `NIFTY.txt`/`BANKNIFTY.txt` — those are the INDEX/spot series, a different
   instrument, already fully covered by Fyers 2017-2026 with no gap).
3. **Relabel** — the files' own symbol column literally says `NIFTY_F1`/
   `BANKNIFTY_F1`, which would create SEPARATE symbol folders in TradeStore
   instead of merging into the canonical `NIFTY`/`BANKNIFTY` series everyone
   queries. Byte-mode string replace `NIFTY_F1,`→`NIFTY,` and
   `BANKNIFTY_F1,`→`BANKNIFTY,` in every extracted file before ingesting
   (byte-mode, not text-mode — some files have non-UTF8 stray bytes that
   crash a text-mode read).
4. Add a new `market_db.py` SOURCES entry (`asset: "futures", freq: "minute",
   format: "ieod"`, same as the existing `NSE-iEOD-Futures` config) pointing
   at a dedicated staging folder — keep it a SEPARATE source name per
   gap-fill batch, don't reuse/overwrite the original `NSE-iEOD-Futures`
   entry or its checkpoint.
5. Ingest via direct `ingest_source(cfg)` call (not `--ingest --source`,
   which only filters by asset-class keyword, not source name — see
   2026-08-19 UPDATE for why).
6. Verify with a real per-year `COUNT(DISTINCT date::DATE)` query — don't
   trust file counts or process-order inference.

### Results — real, verified via query, not inferred
| Year | Before | After |
|---|---|---|
| 2015 | 166 days | 226 days (improved, source itself likely partial-month — not an ingestion gap on our end) |
| 2016 | 104 days | 247 days (essentially complete) |
| 2018 | 186 days | 246 days (essentially complete) |
| 2019 | 0 days | 245 days (fully closed) |
| 2020 | 0 days | 252 days (fully closed) |
| 2023 | 43 days | unchanged — still needs the stalled NSE bhavcopy fetch above |

Scripts (kept for reference/reuse): `F:\Trade\research\extract_ieod_2019_2020.py`,
`F:\Trade\research\extract_ieod_2015_2016_2018.py`. New SOURCES entries:
`NSE-iEOD-Futures-2019-2020-gapfill`, `NSE-iEOD-Futures-2015-2016-2018-gapfill`.

## Live status snapshot (2026-08-21 ~23:39)
- **ICICI futures backfill** (`run_futures_index_first.py --segment futures`,
  running since ~10:07 same-day session, 0 errors all run): on underlying
  `IDEA`, expiry 2025-05-29. Still a long way through the 216-underlying
  universe — this is separate from (and does not overlap with) the
  Q:\HistoricalData gap-fill above, which only targeted NIFTY/BANKNIFTY.
- **ICICI options-minute local re-ingestion** (reads already-downloaded
  CSVs, no broker session, unaffected by ICICI token deaths): **NIFTY
  reached 100%**, now on BANKNIFTY, 260/6,099 files (4%), 0 errors.
- **Fyers**: 7,638 NFO options-minute files (was 3,601 at session start),
  358 BFO (still unchanged/unreached all session).
- **NSE bhavcopy fetch**: NOT running (killed, blocked on
  `nsearchives.nseindia.com` outage — see above).
- A proactive monitoring loop (ScheduleWakeup, ~20min cadence) was run
  for large stretches of this session to catch ICICI token deaths/stalls
  without the user needing to ask — note this does NOT persist
  automatically into a new session; re-establish it if wanted.

---

# 2026-08-22/23 UPDATE — NSE bhavcopy fetch completed, BUT missing a required step; a second reboot killed everything again

## NSE bhavcopy fetch finished successfully — 1,115/1,119 dates, 4 failed (real network issues, not the earlier outage)

The `nsearchives.nseindia.com` outage from 2026-08-21 cleared on its own
sometime overnight — the fetch that was killed and left for a manual
connectivity check instead just kept succeeding once retried (looks like
it was relaunched, not by this session's Claude — check with the user if
unclear who/what relaunched it). Finished at 02:06:10 on 08-22, well before
the second reboot (below). 4 failed dates saved to
`F:\Trade\Data\NSE-Bhavcopy-FO\failed_dates.txt` — retry with
`--retry-failed` when convenient, low priority (4 out of 1,119).

## IMPORTANT — the fetch's raw output was never normalized into the folder the expiry calendar actually reads

`nse_bhavcopy_historical.py` writes to TWO locations per its own docstring:
raw parquet → `F:\Trade\Data\NSE-Bhavcopy-FO\{date}.parquet`, standard CSV →
`F:\Trade\Data\NSE-Bhavcopy-FO-CSV\{date}.csv`. **Only the raw parquet
folder actually got the new 2019-2023 dates** (confirmed: 1,859 files now,
up from ~740 before, includes e.g. `2019-01-08.parquet`). **The CSV folder
— the one `icici_expiry_calendar.py`'s `historical_futures_expiries()` and
`historical_band_strikes()` actually scan — is STILL STUCK AT 808 FILES,
still starting 2023-04-17.** The new dates are on disk but invisible to
the expiry-calendar functions until normalized.

**Fix, NOT YET RUN (user interrupted before this executed — asked to
document first instead)**:
```powershell
cd F:\Trade\BrokerHistoricalData\nse_bhavcopy
python nse_bhavcopy_historical.py --normalize
```
This converts existing raw parquets to the standard CSV format, no new
downloads. Should be fast (local conversion only). **Do this before
relaunching the ICICI options/futures historical fetch for 2020-2023** —
otherwise it'll silently see the same empty calendar as before, exactly
the mistake that caused the original false "fully backfilled" claim.

## SECOND reboot this session — killed everything again, ~12 hour silent gap

`(Get-CimInstance Win32_OperatingSystem).LastBootUpTime` = **2026-08-22
12:19:02**, exactly matching when all background job logs stopped
(12:17-12:20). Nothing was running for ~12 hours until the user asked for
a status check at 2026-08-23 00:03. Same pattern as the first reboot
(2026-08-19 19:49) — no error trail in any log, all jobs just stop
mid-line. **Two reboots in one extended session now** — if this keeps
happening, worth asking the user whether Windows Update or a sleep/power
setting is causing it, rather than treating each one as a one-off.

Last known-good progress before this reboot (all need relaunching):
- ICICI options-minute local re-ingestion: BANKNIFTY 1,330/6,099 (21%)
- Fyers: 8,237 NFO options-minute files
- ICICI futures backfill: already dead from a separate token expiry
  BEFORE the reboot even hit (died ~01:07 on 08-22)

## Open items (current, supersedes all earlier "Open items" blocks in this file)
- [ ] **Run `nse_bhavcopy_historical.py --normalize`** (see above) — blocks
      everything else in this list, not yet executed
- [ ] Relaunch ICICI options-minute local re-ingestion (BANKNIFTY, was 21%)
- [ ] Relaunch Fyers (has its own autostart, likely self-resumes)
- [ ] Fresh ICICI `SESSION_TOKEN` needed, then relaunch ICICI futures
      backfill (216-underlying universe, was mid-alphabet)
- [ ] AFTER normalize completes: relaunch the ICICI options historical
      fetch (`--segment options --hist-from 2022-11-01`, same index-first
      wrapper) to close the Nov2022→Jan2024 options gap — this was the
      original plan from the 2026-08-20 update, still valid
- [ ] AFTER normalize completes: also consider re-running the ICICI
      FUTURES historical fetch specifically for 2020→2023-04-13 (the one
      remaining real gap year, currently 43/250 days) now that the
      expiry calendar will finally have real dates for that window
- [ ] `Q:\HistoricalData\NSE_Historical_Data_2015_2022.zip` — real per-stock
      equity minute data 2015-2022, NOT yet extracted/ingested; likely the
      fastest fix for the separate equity-coverage gap (~4,032 symbols
      stuck at mid-2023) vs. building an NSE equity-bhavcopy fetcher
- [ ] `Q:\HistoricalData`'s remaining unchecked archives (`Data.zip`,
      `Sttocks-Data.zip`, `minute-002.zip`, `Nse_Historical_Data-main.zip`,
      `Nse_Historical_Data_2026-main.zip`) — not inventoried yet
- [ ] Continue ICICI futures backfill (216-underlying universe, currently
      mid-alphabet at IDEA) — supply fresh `SESSION_TOKEN` whenever it dies
      (happens unpredictably, budget for it every check-in)
      — NOTE: also apply the `Q:\HistoricalData` gap-fill technique to any
      OTHER underlying found to have partial 2015/2016/2018/2019/2020
      coverage, not just NIFTY/BANKNIFTY, if this matters for future work
- [ ] ICICI options-minute local re-ingestion — continue through BANKNIFTY
      (4% done)
- [ ] 2015's remaining shortfall (226/250 days) — check if the source
      archive's flat monthly files are genuinely partial-month, or if a
      different extraction approach could recover more
- [ ] CDS options for Fyers — deferred, not started
- [ ] TradeStore wrong-symbol-folder fix (the OLD ICICI isec-code one from
      2026-07-07), Phase 4 ingest — still deferred

## 2026-09-04 UPDATE — two hollow-done bugs fixed, ICICI futures ~21.5% done, Claude-crash/reboot root cause found

**Standing rules in effect since 08-28, unchanged**: Fyers + ICICI only (AngelOne/Shoonya/5Paisa on hold), `AngelOne-NFO-StockFutures` permanently skipped by user decision (Fyers+ICICI cover it), ICICI-Minute-EQ paused until futures backfill finishes.

### Two real "hollow done" bugs found and fixed (both in `market_db.py`, git-ignored)
1. **AngelOne-Minute-EQ trailing-comma bug**: raw CSVs had an extra trailing comma per data row, silently shifting columns via pandas' implicit unnamed index and corrupting `date`→`NaT` on every row. Files got counted toward progress but the checkpoint-add-file call (only reached inside the buffer-write path) never fired on a 0-row file, so the source looked done with zero real ingestion. Fixed via `pd.read_csv(path, low_memory=False, index_col=False)`. Re-ingested clean: 536/536 files, 105.5M rows, 0 errors, checkpoint 63→592. **This closes the checkpoint-discrepancy mystery left open at the end of the 2026-08-27 entry above** — the 63-vs-598 gap was this bug, not a second process touching the checkpoint files.
2. **ICICI-Daily-EQ / ICICI-Minute-EQ symbol-column bug**: raw CSVs already had a `symbol` column, but `_read_csv()`'s `col_map` only recognized ICICI's original Breeze API name (`stock_code`), so `symbol` was silently dropped from the kept-columns list, causing a hard `KeyError('symbol')` on every file. Fixed by adding a passthrough for `symbol`/`exchange`/`source` when already present in raw data. Both sources had been marked "done" in `ingest_sources_done.json` with **zero actual TradeStore rows** — found via direct spot-check (20MICRONS had no ICICI-sourced rows at all). `ICICI-Daily-EQ` re-ingested clean (2,237/2,237, 0 errors); `ICICI-Minute-EQ` reached 61% (1,512/2,488) before being deliberately paused per user instruction to prioritize the futures backfill.

**Lesson reinforced**: a "done" flag in `ingest_sources_done.json` is not proof of real ingestion — both bugs above passed as "done" with zero real data. Spot-check TradeStore directly when re-verifying old sources.

### ICICI futures backfill — steady progress, no data-corruption issues
21,643 expiries / 218 underlyings, NFO futures minute, 2011-01-01→2026-08-31, via `run_futures_index_first.py`. As of 2026-09-04: **~4,655/21,643 expiries done (~21.5%)**, currently mid-alphabet (T-names: TATAPOWER→TATASTEEL→TECHM→TVSMOTOR). Rate holds steady at ~1.5 min/expiry (~427h / ~18 days of active runtime remaining). Fully checkpoint-safe across every relaunch — no re-fetching observed.

One scare, resolved: hit a new "10 consecutive zero-data expiries → silently-degraded session" health check at POWERGRID 2013-12→2014-09 on 2026-09-01. Confirmed on resume with a fresh token that this was the expired-session health check working correctly, **not** a real data gap — POWERGRID's real F&O data (+7-8k rows/expiry) came back immediately once resumed. Same health check tripped again cleanly at SBILIFE and TATASTEEL on later token expiries — behaving as designed each time.

### Root cause found for a chunk of the recurring "mystery reboot" pattern (see 08-22 SECOND-reboot entry above, and `market_db_CHANGES.md`)
User confirmed (2026-09-03, again 2026-09-04): several of these are **not** Windows Update — Claude Code itself sometimes crashes and won't reopen ("used by other process"), and the user's workaround is a full system reboot, which kills Fyers/ICICI/OI-scanner right along with it. Confirmed recurring (2+ times). **Untried fix for next occurrence**: before rebooting, run `tasklist | findstr /i node` in a terminal and kill any stale `node.exe` left over from the crashed session with `taskkill /F /PID <pid>` — likely avoids the reboot (and the pipeline outage) entirely if the cause is a lock held by a zombie process. Full detail in memory `claude_code_stuck_reboot_workaround.md`.

**Recovery pattern confirmed across 4 reboots this stretch (08-29, 09-02, 09-03, 09-04)**: OI scanner (`daily_scheduler.py`) self-recovers via its own Startup-folder watchdog every time — no action needed. Fyers does **not** reliably self-recover (0/4 successful auto-restarts) — `autostart_fyers.py`'s Startup-folder trigger keeps failing to fire even though it was converted to a persistent self-healing loop specifically to survive a missed one-shot trigger; root cause still not found, manual relaunch (`python -u autostart_fyers.py`, backgrounded) required every time. ICICI just needs a token-validity check post-reboot (`get_customer_details` call) — the session token itself often survives a reboot fine, only the process dies.

### Code changes this session — none committed to git
`market_db.py` (both bug fixes above) and `watchdog_ingest.py` (fixed a dormant `UnicodeEncodeError` that had silently killed it since 07-07, plus a duplicate-launch guard) are both `.gitignore`-excluded. `BrokerHistoricalData/fyers/autostart_fyers.py` (converted to the persistent self-healing loop) is excluded via the whole-folder `BrokerHistoricalData/` ignore rule. `relaunch_angelone_eq_solo.py` and `relaunch_icici_eq_daily_minute.py` are untracked, never committed. None of this is backed up by git — worth knowing if disk is ever lost.

### Open items, current
- [ ] Continue ICICI futures backfill — supply a fresh `SESSION_TOKEN` whenever it dies (happens roughly daily, budget for it every check-in), ~18 days of active runtime remaining
- [ ] Resume `ICICI-Minute-EQ` (paused at 61%, 1,512/2,488) once futures backfill has progressed enough / user gives go-ahead
- [ ] Run `ICICI-NFO-Futures-Minute` ingestion (277/3,044, ~9%) once safe alongside the live futures backfill (same destination folder — avoid the cross-process collision risk documented earlier in this file)
- [ ] Investigate why Fyers' Startup-folder trigger specifically fails to fire on reboot while the OI-scanner's identical pattern succeeds every time (0/4 vs 4/4) — not yet investigated, only worked around
- [ ] Try the `tasklist`/`taskkill` fix next time Claude Code crashes, before rebooting — unverified, could eliminate the pipeline-outage side effect of this recurring issue entirely
- [ ] Everything from the 2026-08-21 open-items list above not superseded here (nse_bhavcopy normalize, `Q:\HistoricalData` archives, etc.) is still open, not re-verified this session

## 2026-09-12 UPDATE — node.exe fix was WRONG, real crash cause still unknown; unified tracking system built; 67-day-dead ingest watchdog found and fixed; Fyers-NFO-Options-Minute gap found (18,765 raw files, 0 ingested)

**STANDING RULE, effective now, overrides prior session behavior**: do NOT auto-relaunch any job (Fyers/ICICI/watchdogs) on a status check anymore. Only report what's running/down. Wait for the user's explicit "start"/"run" instruction before launching anything. See memory `feedback_no_proactive_background_launches.md`. Every launcher must remain fully detached from the Claude session (WMI `Win32_Process.Create` or `nohup ... &`) so a Claude crash never takes a job down with it — this part was already true throughout, just made explicit.

### The 2026-09-03 node.exe/taskkill fix was wrong — retracted
The Claude desktop app on this machine is the Electron app (`claude.exe`), not Node-based — `tasklist | findstr /i node` was never going to find anything, and the user confirmed it didn't work. **Do not re-suggest this.** No verified fix exists for why Claude Code crashes/won't reopen. Checked Crashpad's `reports` folder directly — it's empty, meaning no hard crash (segfault) is ever recorded, which is itself odd and unexplained. This remains a genuine open mystery — see `claude_code_stuck_reboot_workaround.md` (corrected).

### NEW, more serious finding 2026-09-12: mass process death WITHOUT a reboot
Around 21:08–21:10, five independent, WMI-detached background processes (Fyers watchdog+fetch, OI scanner, the ingest watchdog, `market_db.py --ingest`, and the pipeline alert watcher) all died within a ~2-minute window. **`LastBootUpTime` was unchanged** — this was confirmed NOT a Windows reboot. Mechanism unknown; this disproves the earlier assumption that WMI-detached jobs are automatically immune to whatever causes the Claude Code instability. Worth watching for a repeat — if it recurs, the pattern (simultaneous death of unrelated detached processes, no reboot) is the fingerprint to look for.

### General TradeStore ingest watchdog was completely dead for 67 days — found and fixed
Direct log evidence: `watchdog_ingest.log` shows a crash loop on 2026-07-07 (`UnicodeEncodeError`, exit code 1 every ~5 min) and then **nothing at all** until 2026-09-12 20:21 — not even the watchdog's own periodic heartbeat. The parent watchdog process itself died silently that day and nothing relaunched it for over two months. Root cause of the original crash was already fixed (`PYTHONIOENCODING=utf-8`) but the watchdog was never given a clean relaunch until now.

**Fixed the SAME reboot-reliability bug this watchdog had as Fyers did** (see 2026-09-05 entry below): it used to be the persistent loop itself, run directly by `IngestWatchdog.vbs` (Startup folder) — same structural risk that broke Fyers' auto-recovery. Split into `ingest_watchdog_loop.py` (the loop, run detached via WMI) + rewritten `watchdog_ingest.py` (one-shot launcher that spawns the loop then exits). `IngestWatchdog.vbs` needed no changes — it already just calls `watchdog_ingest.py`.

### Real TradeStore gap found: Fyers-NFO-Options-Minute never ingested
Direct verification (not a "done" flag check): **18,765 raw files on disk, 0 ingested into TradeStore.** This source sits at position 48 of 50 in `market_db.py`'s `SOURCES` list — a sequential sweep essentially never reaches it, especially given the watchdog was dead for 67 of the last ~70 days. Not a bug in the source's own config (verified normal). Fix: `relaunch_fyers_options_minute_solo.py` created (mirrors `relaunch_angelone_eq_solo.py`'s pattern) — ingests just this one source against the shared checkpoint, fully compatible with the full sweep (which will just `SKIP (checkpoint)` over it once done, same as it already does today for `ICICI-Daily-EQ`/`Shoonya-Daily-EQ`/`Fyers-Daily-EQ-Current`). **Created but NOT run** — awaiting the user's explicit go-ahead per the new standing rule.

Other partial gaps found in the same audit (44/50 sources marked done, 6 not):
| Source | Raw files | Ingested | Note |
|---|---|---|---|
| Fyers-NFO-Options-Minute | 18,765 | 0 | Real gap — see above |
| Fyers-Daily-Index | 17 | 0 | Real gap, small |
| Fyers-BFO-Options-Daily | 495 | 358 | Partial |
| Fyers-Daily-EQ-BSE | 5,077 | 5,025 | Nearly complete |
| ICICI-Minute-EQ | 2,488 | 1,708 (in progress) | Deliberately paused, resumed 2026-09-12, checkpoint-safe through the mass-death event |
| AngelOne-NFO-StockFutures | — | 250 (frozen) | Permanently skipped by user decision, not a bug |

### Unified pipeline tracking system built (batch files + alert watcher)
All in `F:\Trade\pipeline_batch_jobs\`: `00_run_all.bat` (runs everything in sequence) plus one `.bat` per task (`01_start_fyers`, `02_start_oi_scanner`, `03_start_pipeline_alert`, `04_start_icici_futures` — verifies token first, `05_start_ingest_watchdog`). Each is an exact hand-triggerable copy of what the Windows Startup folder already runs — confirmed by opening and reading all four Startup entries directly, nothing unexpected found there.

New unified alert watcher (`pipeline_alert_loop.py` + `autostart_pipeline_alert.py`, replaces an earlier ICICI-only version retired same day) checks every 5 min whether Fyers/OI-scanner/ICICI are actually running, logs every check to `pipeline_alert.log`, and pops a Windows MessageBox the instant any one dies (hourly reminder if still down). Uses a popup because `msg.exe` is confirmed NOT available on this Windows Home install, and email/Slack need an unauthorized OAuth connector. Verified working end-to-end multiple times: caught real session deaths, real reboots, and self-cleared on recovery.

**Caveat proven in practice**: this only helps if someone is at the screen. A 5-day gap occurred (2026-09-05 to 2026-09-10) where the alert fired repeatedly but nobody was there to see it — confirmed no remote-reach capability exists without an authorized connector.

### ICICI futures backfill — steady progress
As of 2026-09-12 ~22:00: ~7,241/21,643 expiries (~33.5%) done, past T-names and I-names, currently in the H/I range on the alphabetical underlying sweep. Same steady ~1.5 min/expiry rate. Roughly 15 days of active runtime remain; calendar estimate 3-4 weeks assuming reasonably prompt token refreshes, longer if multi-day gaps recur (one did, 2026-09-06 to 2026-09-10, ~5 days).

### Open items, current
- [ ] Run `relaunch_fyers_options_minute_solo.py` (created, not run) to close the 18,765-file gap without waiting for the sweep
- [ ] Investigate the 2026-09-12 mass-process-death-without-reboot event if it recurs — no lead yet on mechanism
- [ ] Continue ICICI futures backfill — supply fresh token on each expiry, per the new "wait for explicit start" rule (no longer auto-relaunched on status checks)
- [ ] Resume/finish ICICI-Minute-EQ (in progress, 1,708+/2,488)
- [ ] Fyers-Daily-Index (17 files) and Fyers-BFO-Options-Daily (137 files remaining) gaps — smaller, not yet addressed
- [ ] Still open from 2026-09-04: Fyers Startup-folder trigger unreliability investigation (now moot in the sense that BOTH Fyers and ingest watchdog were fixed with the same one-shot pattern — OI scanner's original script was the only one that never needed fixing)
- [ ] Everything else from the 2026-09-04 list not superseded here remains open
