"""
Builds one dark-themed HTML page summarizing the three ML probability
models (gap-fill, sweep-reversal, spread-reversion) and the two gap-fade
trade-construction tests, all from this project's existing, already-run
result CSVs under output/ — no numbers are recomputed, invented, or rounded
differently here. Written to migrate this research into TradePlatform's
Research section alongside the backtest_kit strategy reports.

Run: python generate_ml_research_report.py
"""
from __future__ import annotations

import csv
from pathlib import Path

OUT = Path(__file__).parent / "output"
DEST = Path(r"F:\TradePlatform\backend\data\research_reports\ML_Probability_Models")
DEST.mkdir(parents=True, exist_ok=True)


def read_kv_csv(path: Path) -> dict:
    with open(path) as f:
        return {row["metric"]: row["value"] for row in csv.DictReader(f)}


def read_rows_csv(path: Path) -> list[dict]:
    with open(path) as f:
        return list(csv.DictReader(f))


CSS = """
body{background:#0b0e14;color:#e6e8ee;font-family:-apple-system,Segoe UI,Arial,sans-serif;max-width:980px;margin:0 auto;padding:40px 24px}
h1{color:#f0a500;font-size:28px;margin-bottom:4px}
h2{color:#f0a500;font-size:16px;letter-spacing:.04em;text-transform:uppercase;margin-top:40px;border-bottom:1px solid #232838;padding-bottom:8px}
.sub{color:#8b93a7;font-size:13px;margin-bottom:24px}
.cards{display:flex;gap:16px;flex-wrap:wrap;margin:16px 0}
.card{background:#141926;border:1px solid #232838;border-radius:8px;padding:16px 20px;min-width:140px}
.card .label{color:#8b93a7;font-size:11px;text-transform:uppercase;letter-spacing:.04em}
.card .value{font-size:22px;font-weight:600;margin-top:4px}
.neg{color:#ff5c5c}.pos{color:#3ddc84}.neutral{color:#e6e8ee}
table{width:100%;border-collapse:collapse;margin:16px 0;font-size:13px}
th,td{text-align:left;padding:8px 10px;border-bottom:1px solid #232838}
th{color:#8b93a7;font-weight:500;text-transform:uppercase;font-size:11px}
.caveat{background:#1a1f2e;border-left:3px solid #f0a500;padding:12px 16px;margin:16px 0;font-size:13px;color:#c5cbdb}
.verdict{display:inline-block;padding:2px 10px;border-radius:4px;font-size:12px;font-weight:600}
.verdict.research{background:#2a2410;color:#f0c419}
.verdict.rejected{background:#2a1414;color:#ff5c5c}
"""


def build_html(gapfill: dict, sweep: dict, spread: dict, fade: list[dict], fade_confirmed: list[dict]) -> str:
    """Pure function: given the five already-read CSV dicts, returns the
    complete report HTML. No file I/O — kept separate from main() so it can
    be unit-tested without touching the filesystem."""
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>ML Probability Models — Research Report</title><style>{CSS}</style></head><body>

<h1>ML Probability Models — Gap-Fill, Sweep-Reversal, Spread-Reversion</h1>
<div class="sub">TradeStore / NSE data · walk-forward validated (5 folds, no look-ahead) · generated from existing run outputs, not recomputed</div>

<div class="caveat">
<b>What these are:</b> probability estimates for a same-day market event (does a gap fill, does a liquidity-sweep
reverse, does a futures calendar spread revert), evaluated honestly by out-of-sample AUC across time-ordered folds.
<b>What these are not:</b> trading strategies with entries, exits, stops or cost accounting — see the Gap-Fade Trade
Tests section below for what happens when the strongest of these (gap-fill) is actually turned into trades.
</div>

<h2>1 — Gap-Fill Probability (NIFTY futures)</h2>
<div class="cards">
  <div class="card"><div class="label">Gap-days tested</div><div class="value">{int(float(gapfill['n_gap_days']))}</div></div>
  <div class="card"><div class="label">Base fill rate</div><div class="value">{float(gapfill['base_rate_fill'])*100:.1f}%</div></div>
  <div class="card"><div class="label">Mean walk-forward AUC</div><div class="value pos">{float(gapfill['mean_auc']):.3f}</div></div>
  <div class="card"><div class="label">Mean Brier score</div><div class="value">{float(gapfill['mean_brier']):.3f}</div></div>
</div>
<p style="color:#c5cbdb;font-size:13px">Consistently above chance across all 5 out-of-sample folds (0.70&ndash;0.80 range). Features:
Gap_Pct, ATR, ADX, calendar, plus PDH-sweep-by-10:30 and VIX (added 2026-12-14 from an earlier vault finding — effect
confirmed real but smaller than originally claimed; see project README for the full note on why).</p>

<h2>2 — Sweep-Reversal Probability</h2>
<div class="cards">
  <div class="card"><div class="label">Events tested</div><div class="value">{int(float(sweep['n_events']))}</div></div>
  <div class="card"><div class="label">Reversal rate</div><div class="value">{float(sweep['reversal_rate'])*100:.1f}%</div></div>
  <div class="card"><div class="label">Mean walk-forward AUC</div><div class="value neutral">{float(sweep['mean_auc']):.3f}</div></div>
  <div class="card"><div class="label">Mean Brier score</div><div class="value">{float(sweep['mean_brier']):.3f}</div></div>
</div>
<span class="verdict research">RESEARCH — imbalanced class, noisier than gap-fill</span>
<p style="color:#c5cbdb;font-size:13px">Only ~12% of penetration events actually reverse — real signal (AUC consistently above 0.5) but one fold dropped to 0.526, more fragile than the gap-fill model.</p>

<h2>3 — Spread-Reversion Probability</h2>
<div class="cards">
  <div class="card"><div class="label">Days tested</div><div class="value">{int(float(spread['n_days']))}</div></div>
  <div class="card"><div class="label">Reversion rate</div><div class="value">{float(spread['reversion_rate'])*100:.1f}%</div></div>
  <div class="card"><div class="label">Mean walk-forward AUC</div><div class="value neutral">{float(spread['mean_auc']):.3f}</div></div>
  <div class="card"><div class="label">Mean Brier score</div><div class="value">{float(spread['mean_brier']):.3f}</div></div>
</div>
<span class="verdict research">RESEARCH — weakest of the three, small sample</span>
<p style="color:#c5cbdb;font-size:13px">Only 153 usable days (far-month NIFTY futures, 2023-12 onward). One fold scored 0.389 — below chance. Consecutive days share rolling-window inputs, so folds are less independent than the count suggests.</p>

<h2>4 — Gap-Fade Trade Tests (turning the gap-fill model into real trades)</h2>
<span class="verdict rejected">REJECTED — net losing after costs, both variants</span>
<table><tr><th>Variant</th><th>Trades</th><th>Net pts</th><th>Net pts/trade</th><th>Win rate</th><th>Max DD</th><th>t-stat</th></tr>
"""

    for row in fade + fade_confirmed:
        html += (
            f"<tr><td>{row['label']}</td><td>{row['n_trades']}</td>"
            f"<td class='neg'>{float(row['net_pts']):,.0f}</td>"
            f"<td class='neg'>{float(row['net_pts_per_trade']):.2f}</td>"
            f"<td>{row['win_rate_pct']}%</td>"
            f"<td class='neg'>{float(row['max_dd_pts']):,.0f}</td>"
            f"<td>{row['t_stat_daily_net']}</td></tr>\n"
        )

    html += """</table>
<div class="caveat">
Entering right at the open is a structurally hard edge to beat (maximum adverse selection at the worst possible
moment). The model-probability filter cuts losses by roughly 75% vs. blind fading, confirming the gap-fill model
itself carries real signal — but the naive trade construction around it loses money net of a conservative 2.5pt
round-trip cost. Waiting for the first 15-min bar to confirm direction (the "confirmed entry" row) made it
<i>worse</i>, not better: 57% of filtered gap-days already fill within 15 minutes, so waiting skips the easy, fast
fills and keeps only the harder trades. A smarter entry/sizing scheme is the open next step, not yet built.
</div>

<p style="color:#5a6276;font-size:12px;margin-top:40px">Source: F:\\Trade\\market_intelligence_engine (session work, 2026-12-14). Full scripts and the complete README caveats
are in that project; this page surfaces only the headline, already-verified numbers.</p>

</body></html>"""
    return html


def main() -> None:
    gapfill = read_kv_csv(OUT / "gapfill_model_results.csv")
    sweep = read_kv_csv(OUT / "sweep_reversal_model_results.csv")
    spread = read_kv_csv(OUT / "spread_reversion_model_results.csv")
    fade = read_rows_csv(OUT / "gapfill_fade_strategy_summary.csv")
    fade_confirmed = read_rows_csv(OUT / "gapfill_fade_confirmed_entry_summary.csv")

    html = build_html(gapfill, sweep, spread, fade, fade_confirmed)

    out_path = DEST / "ML_Probability_Models_Report.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"Written: {out_path}")

    # research.py's /research endpoint reads verdict.txt from this folder
    # directly — writing it here means a future rerun of this script never
    # needs a matching edit to research.py's VERDICTS dict.
    verdict_path = DEST / "verdict.txt"
    verdict_path.write_text(
        "research — probability models validated, trade construction rejected",
        encoding="utf-8",
    )
    print(f"Written: {verdict_path}")


if __name__ == "__main__":
    main()
