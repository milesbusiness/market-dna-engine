# Session Handoff — 2026-09-04

Covers this session's work on the TradeStore broker data-fetch pipeline (Fyers + ICICI). Read this first if resuming monitoring or backfill work.

## 1. Current pipeline status (as of 2026-09-04 ~19:16)

| Job | Status |
|---|---|
| Fyers watchdog (`autostart_fyers.py`) | Running — relaunched manually after last reboot |
| Fyers fetch (all segments) | Running |
| OI scanner (`daily_scheduler.py`) | Running — self-recovers on reboot |
| ICICI futures backfill | Running — connecting, resuming from TVSMOTOR 2017-11-30 checkpoint |
| ICICI-Minute-EQ | Paused — deliberate, per standing user instruction, until futures backfill finishes |
| ICICI-Daily-EQ | Complete (2,237/2,237, 0 errors) |
| AngelOne (all sources) | On hold — standing rule, Fyers+ICICI only |

RAM: 48.7%, healthy.

## 2. ICICI futures backfill — progress and ETA

- **Scope:** 21,643 expiries across 218 underlyings, NFO futures minute data, 2011-01-01 → 2026-08-31
- **Done so far:** ~4,655 expiries (~21.5%) as of last count (2026-09-04 morning)
- **Rate:** ~1.5 min/expiry, steady across all sessions
- **Remaining active runtime:** ~427 hours (~17.8 days) of continuous fetching
- **Calendar estimate:** ~3-5 weeks at current refresh cadence (session expires roughly once a day, needs manual browser login to refresh — no headless option exists for ICICI)
- **Resumability:** fully checkpoint-safe — each relaunch picks up exactly where it left off, no re-fetching

**Your part in this loop:** when the run stops with an `ICICI SESSION PROBLEM` error in the log, log in at the URL it prints, copy the `apisession` value, paste into `SESSION_TOKEN` in `icici_credentials.py`, and tell me — I verify and relaunch.

## 3. Two real data bugs found and fixed this session

Both live in `market_db.py` (git-ignored — see section 5):

1. **AngelOne-Minute-EQ trailing-comma bug**: raw CSVs had an extra trailing comma per row, silently shifting columns via pandas' implicit index and corrupting every `date` field. Files were being counted as "processed" but never actually checkpointed. Fixed with `index_col=False` in `pd.read_csv()`. Re-ingested clean: 536/536 files, 105.5M rows, 0 errors.
2. **ICICI-Daily-EQ / ICICI-Minute-EQ symbol-column bug**: raw CSVs already had a `symbol` column, but the column-mapping only recognized ICICI's original API name (`stock_code`), so `symbol` was silently dropped — causing a hard `KeyError` on every file. Fixed by adding an explicit passthrough for pre-existing `symbol`/`exchange`/`source` columns. `ICICI-Daily-EQ` re-ingested clean (2,237/2,237); `ICICI-Minute-EQ` reached 61% before being deliberately paused.

Both sources had been silently marked "done" in `ingest_sources_done.json` with **zero actual data** in TradeStore before these fixes — worth remembering that a "done" flag alone isn't proof of real ingestion; spot-check TradeStore directly when in doubt.

## 4. Recurring operational issue: Claude Code crash → forced reboot → pipeline outage

**Root cause (confirmed by you, twice — 2026-09-03 and 2026-09-04):** Claude Code itself sometimes crashes and then refuses to reopen ("used by other process"). Your current workaround is a full system reboot, which also kills Fyers, the ICICI backfill, and (partially) the OI scanner, forcing a manual recovery cycle each time. This happened **4 times** between 2026-08-29 and 2026-09-04 — likely explains most of the "mystery" reboots seen during monitoring, not Windows Update as originally suspected.

**Better fix to try next time** (before rebooting): in a plain terminal, run
```
tasklist | findstr /i node
```
and kill any stale `node.exe` left over from the crashed session with `taskkill /F /PID <pid>`, then try reopening Claude Code. This should avoid the reboot — and the resulting outage — entirely, if the cause is a lock held by a zombie process (most likely explanation, unconfirmed since Claude can't inspect its own lock from inside a running session).

**Recovery pattern when a reboot does happen** (for reference):
1. OI scanner (`daily_scheduler.py`) self-recovers via its own Startup-folder watchdog — no action needed.
2. Fyers does **not** reliably self-recover (0/4 successful auto-restarts observed) — manually run:
   ```
   cd F:\Trade\BrokerHistoricalData\fyers
   python -u autostart_fyers.py
   ```
   (run detached/backgrounded; it self-heals every 15 min after that).
3. ICICI needs a token-validity check (`get_customer_details` call) — if still valid, just relaunch `run_futures_index_first.py` with the args in section 2; if expired, ask for a fresh token first.

**Open, not yet fixed:** why the Fyers Startup-folder trigger specifically fails to fire on reboot while the OI-scanner's identical pattern succeeds. Not investigated this session — worth a look if the manual-relaunch cost becomes annoying enough.

## 5. Where this session's code changes actually live

None of it is committed to git. Breakdown:

| File | Git status |
|---|---|
| `market_db.py` (both bug fixes + checkpoint logging) | Ignored — explicit `.gitignore` rule |
| `watchdog_ingest.py` (Unicode crash fix + dup-launch guard) | Ignored — `watchdog_*.py` pattern |
| `BrokerHistoricalData/fyers/autostart_fyers.py` (persistent-loop conversion) | Ignored — whole `BrokerHistoricalData/` folder excluded |
| `relaunch_angelone_eq_solo.py` | Untracked, never committed |
| `relaunch_icici_eq_daily_minute.py` | Untracked, never committed |

The `.gitignore` exclusions look deliberate (likely to keep credentials/logs mixed into those folders out of git) — flagging so nothing is assumed backed-up that isn't. If you want the two untracked `relaunch_*.py` scripts committed, say so; the ignored files would need a `.gitignore` policy change first.

## 6. Standing rules still in effect

- Fyers + ICICI only — no AngelOne/Shoonya/5Paisa work until further notice
- AngelOne-NFO-StockFutures backfill permanently skipped by your decision (Fyers+ICICI cover it)
- ICICI-Minute-EQ paused until the futures backfill finishes
- Use `/compact` proactively to manage context across sessions

## 7. Memory files backing this handoff

- `claude_code_stuck_reboot_workaround.md` — updated this session, now flags the crash/reboot cycle as recurring (2+ confirmed) rather than one-off
- `brokers_restricted_fyers_icici_only.md`, `angelone_stockfutures_skipped.md` — unchanged, still current
- `MEMORY.md` index reflects all of the above
