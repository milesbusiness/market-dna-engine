// Placeholder catalog, shared by the home page and /reports pages.
// Real data will come from Supabase (see supabase/schema.sql) once reports
// are regenerated from backtest_kit/report.py against the NSE-bhavcopy
// pipeline and uploaded. Numbers here match this session's actual results
// (ETF momentum, VCP swing, POC retest) — kept honest even as placeholders.
import type { ReportCardData } from "@/components/ReportCard";

export interface ReportDetail extends ReportCardData {
  summary: string;
  methodology: string[];
  caveats: string[];
  byYear: { year: string; returnPct: number }[];
  // Basis for the cost-sensitivity slider: the round-trip cost (%) already
  // applied in the headline CAGR, and trades/year, so we can show an
  // approximate (linear, not a full re-simulation) effect of a different
  // cost assumption. null when we don't have a reliable trade count.
  costBasis: { roundTripCostPct: number; tradesPerYear: number } | null;
  // Real parameter-sensitivity sweep (one dimension varied, all else fixed),
  // when we have one on file from the original backtest_kit run — e.g. the
  // ZeroDTE_EntryTime_Sweep sheet. Shown as a heatmap strip, never fabricated
  // for reports that don't have an actual sweep recorded.
  sensitivitySweep?: {
    label: string;
    baseLabel: string;
    points: { x: string; netPtsPerDay: number; isBase?: boolean }[];
  };
  // Real per-trade P&L distribution and drawdown-event stats, computed
  // directly from the strategy's own trade ledger (never synthesized) —
  // see ZeroDTE_Legs sheet for this report's source.
  tradeDistribution?: {
    buckets: { label: string; count: number }[];
    totalTrades: number;
  };
  drawdownEvents?: {
    numEvents: number;
    maxDepthInr: number;
    avgDepthInr: number;
    avgDurationDays: number;
    maxDurationDays: number;
    maxEventDates: string;
  };
}

export const REPORTS: ReportDetail[] = [
  {
    slug: "etf-momentum-rotation",
    title: "ETF Momentum Rotation",
    verdict: "validated",
    // Regenerated 2026-12-14 through the commercial-safe NSE-bhavcopy public
    // data pipeline (not TradeStore) — this is now the real headline number,
    // not a placeholder. See caveats for the cross-check against the older
    // TradeStore-based run, which differs and is not yet reconciled.
    cagr: 26.22,
    maxDrawdown: -13.55,
    winRate: null,
    years: "2021–2026",
    locked: true,
    summary:
      "Rotates into the strongest-momentum sector/thematic ETFs on NIFTY, rebalanced monthly. The most credible validated lead found across this project's research.",
    methodology: [
      "Universe: 41 NSE-listed sector/thematic ETFs with sufficient liquidity history (of 60 originally listed; 13 dropped for insufficient history)",
      "Signal: weighted 1M/3M/6M/12M momentum ranking, top 6 held, rebalanced on the 1st trading day of the month",
      "Entry gate: price above 200-day moving average; hard 15% stop-loss, 20% trailing stop",
      "Costs: 0% per side as tested (sensitivity: 25.45% CAGR / -13.62% MaxDD at 0.15% per side)",
      "Benchmark: NIFTY 50 (CAGR 10.03% over the same period)",
      "Data source: NSE's own official end-of-day bhavcopy — the data path this report is legally built on, not TradeStore",
    ],
    caveats: [
      "Period is 2021–2026, not further back — the public-data pipeline's history starts 2019-06-27, too short to support the momentum lookback any earlier than 2021",
      "Cross-check against a TradeStore-based run of the identical rules over the identical period gave CAGR 29.06% / MaxDD -25.25% (vs 26.22% / -13.55% here) — a real, unreconciled ~3pp CAGR gap and ~12pp MaxDD gap, most likely from the smaller public ETF universe (41 usable vs more in TradeStore) changing which names rotate in, possibly compounded by a TradeStore price-level issue on a dropped/late-start name. This report uses the public-pipeline numbers because that is the data path a paying subscriber's report must legally stand on — the gap itself is disclosed, not hidden",
      "Not yet forward/paper-tested with real capital",
      "Survivorship: 35 of 41 usable ETFs were not live at the start of the lookback window and only became eligible partway through — a universe chosen today looks better in hindsight than a point-in-time one would",
      "13 ETFs dropped entirely for insufficient history in this pipeline: MONIFTY500, CHEMICAL, GROWWHOSPI, DIVOPPBEES, EVINDIA, INTERNET, MNC, SELECTIPO, TOP10ADD, MAFANG, HNGSNGBEES, GOLDBEES, SILVERBEES — notably GOLDBEES/SILVERBEES are missing, so this version has no commodity-ETF exposure the TradeStore version may have had",
    ],
    byYear: [
      { year: "2021", returnPct: 31.96 },
      { year: "2022", returnPct: 24.83 },
      { year: "2023", returnPct: 44.46 },
      { year: "2024", returnPct: 34.93 },
      { year: "2025", returnPct: 3.46 },
      { year: "2026", returnPct: 12.56 },
    ],
    costBasis: { roundTripCostPct: 0.0, tradesPerYear: 72 / 5 },
  },
  {
    slug: "vcp-swing",
    title: "VCP Swing (Ashwin)",
    verdict: "validated",
    cagr: 13.8,
    maxDrawdown: -16.1,
    winRate: 48.8,
    years: "2016–2026",
    locked: true,
    summary:
      "Volatility-contraction-pattern swing strategy on NSE equities. A modest but real lead vs. buy-and-hold, with a meaningfully smaller drawdown than NIFTY.",
    methodology: [
      "Universe: NSE equities, liquidity-filtered",
      "Signal: volatility contraction pattern breakout",
      "687 trades, 2016–2026",
      "Benchmark: NIFTY 50",
    ],
    caveats: [
      "CAGR edge over NIFTY (13.8% vs 11.1%) is real but modest, not dramatic",
      "Drawdown advantage (-16.1% vs -38.4% for NIFTY) is the stronger part of the case",
      "The Minervini-specific variant from the source video (buy the breakout on 1.5x volume) was tested separately and underperforms the index (CAGR 4.1%, alpha -7.0%) — the general pattern shown here, not that specific rule, is what carries the edge",
    ],
    byYear: [
      { year: "2016", returnPct: 8.6 },
      { year: "2017", returnPct: 36.8 },
      { year: "2018", returnPct: -8.4 },
      { year: "2019", returnPct: 10.9 },
      { year: "2020", returnPct: 19.6 },
      { year: "2021", returnPct: 32.3 },
      { year: "2022", returnPct: -6.3 },
      { year: "2023", returnPct: 44.3 },
      { year: "2024", returnPct: 9.6 },
      { year: "2025", returnPct: -0.2 },
      { year: "2026", returnPct: 12.7 },
    ],
    costBasis: { roundTripCostPct: 0.3, tradesPerYear: 687 / 10 },
  },
  {
    slug: "momentum-rotation-n500",
    title: "Nifty 500 Momentum Rotation",
    verdict: "research",
    cagr: 54.19,
    maxDrawdown: -23.53,
    winRate: 52.74,
    years: "2021–2026",
    locked: false,
    summary:
      "Relative-strength momentum rotation across the Nifty 500 universe — the largest headline edge found in this project's research, but it carries a serious, currently unfixable bias that keeps it out of the paid catalog for now.",
    methodology: [
      "Universe: today's Nifty 500 constituent list (not point-in-time)",
      "Signal: trailing relative-strength ranking, rotated into the top-ranked names",
      "292 trades, 2021–2026, net of costs",
      "Benchmark: NIFTY 50 (CAGR 10.3% over the same period)",
    ],
    caveats: [
      "SURVIVORSHIP BIAS — the headline risk: the backtest applies TODAY's Nifty 500 membership list back to 2021. Stocks that were delisted, renamed, or dropped from the index along the way are simply absent from the test, which materially inflates the result.",
      "A true fix needs a point-in-time historical index-constituent dataset. No such data exists anywhere in this project (TradeStore included), and NSE does not freely publish a machine-readable history of index reconstitutions — this is a real data-acquisition problem, not a code fix, and is not resolved.",
      "Not shown to subscribers as a validated strategy until this is fixed or a licensed point-in-time dataset is sourced — kept here only as a transparent, flagged research finding.",
    ],
    byYear: [
      { year: "2021", returnPct: 138.41 },
      { year: "2022", returnPct: 28.92 },
      { year: "2023", returnPct: 74.91 },
      { year: "2024", returnPct: 58.46 },
      { year: "2025", returnPct: 14.67 },
      { year: "2026", returnPct: 17.02 },
    ],
    costBasis: { roundTripCostPct: 0.15, tradesPerYear: 292 / 5 },
  },
  {
    slug: "poc-retest-breakout-daily",
    title: "POC Retest Breakout — Daily Index",
    verdict: "rejected",
    cagr: 2.16,
    maxDrawdown: -15.02,
    winRate: 70.9,
    years: "2011–2026",
    locked: false,
    summary:
      "A volume-profile POC-retest-breakout pattern sourced from a trading-education video. Looked promising on uncompounded sum-of-returns (+34.9%, PF 1.32) but failed once properly compounded and benchmarked.",
    methodology: [
      "Universe: NIFTY and BANKNIFTY index futures only (continuous, rolled contracts) — not individual stocks",
      "182 trades, daily NIFTY/BANKNIFTY continuous futures",
      "Volume profile computed over a compressed accumulation range, POC-retest entry",
      "Walk-forward split (pre/post 2019) checked for stability",
      "Equity curve compounded chronologically by entry time, not summed",
    ],
    caveats: [
      "CAGR 2.16% vs NIFTY benchmark CAGR 10.44% — underperforms buy-and-hold once compounded properly",
      "The headline '+34.9% total' figure from an earlier, simpler pass was a sum-of-trade-returns artifact, not a real compounded result — this is exactly the kind of mistake this project corrects rather than hides",
      "Published here specifically because most backtest content would have stopped at the flattering uncompounded number",
    ],
    byYear: [],
    costBasis: { roundTripCostPct: 0.1, tradesPerYear: 182 / 15 },
  },
  {
    slug: "rulebook-swing-rejected",
    title: "Rulebook Swing (Point-in-Time Universe)",
    verdict: "rejected",
    cagr: -10.22,
    maxDrawdown: -75.02,
    winRate: 29.48,
    years: "Full sample, point-in-time universe",
    locked: false,
    summary:
      "A rule-based swing strategy, tested on a survivorship-free, point-in-time universe (top 1,271 stocks by actual traded value each period, not today's index list). A clean, decisive rejection — and the clearest illustration on this site of why point-in-time universes matter.",
    methodology: [
      "Universe: point-in-time top-500-by-traded-value proxy (1,271 stocks across history, survivorship-free) — contrast with the Nifty 500 Momentum report above, which uses today's constituent list",
      "2,802 trades across the full sample",
      "Rule-based swing entries/exits per the strategy's own rulebook",
      "Benchmark: NIFTY 50 (CAGR 11.1%) and an equal-weight universe benchmark (CAGR 13.6%)",
    ],
    caveats: [
      "CAGR -10.2% vs NIFTY +11.1% — a clean, decisive underperformance once survivorship bias is removed from the universe",
      "The SAME rule-based swing style tested on today's Nifty 500 list (survivorship-biased) showed CAGR -5.0% — still a loss, but a smaller one; the point-in-time version is where the honest number lives",
      "Win rate only 29.5%, Profit Factor 0.83 (below breakeven), max 30 consecutive losing trades",
      "Published specifically because this is the clearest proof-of-concept on the site for why the Nifty 500 Momentum report above needs a survivorship-free universe before anyone should trust its headline number",
    ],
    byYear: [],
    costBasis: { roundTripCostPct: 0.15, tradesPerYear: 263.8 },
  },
  {
    slug: "banknifty-zero-dte-option-selling",
    title: "BANKNIFTY Zero-DTE Option Selling",
    verdict: "rejected",
    cagr: 7.16,
    maxDrawdown: -2.0,
    winRate: 44.77,
    years: "2021–2026",
    locked: false,
    summary:
      "Sells BANKNIFTY options on their own expiry day (zero days to expiry), net of real costs. Low drawdown, but underperforms the benchmark and carries real single-trade tail risk.",
    methodology: [
      "Universe: BANKNIFTY index options only — not stock options, not other indices",
      "373 legs across 126 traded days, 2021–2026",
      "Fixed stop-loss and time-based exit rules, net of costs",
      "Benchmark: BANKNIFTY buy-and-hold (CAGR 10.9%)",
    ],
    caveats: [
      "CAGR 7.16% vs benchmark 10.93% — alpha -3.77%, underperforms buy-and-hold",
      "Worst single trade: -86.2% — zero-DTE option selling has real, large tail risk even though the strategy's own max drawdown looks small (-2.0%) because losses are concentrated in isolated trades, not sustained drawdown",
      "Day win-rate (58.7%) is notably higher than per-leg trade win-rate (44.8%) — a reminder that the two are not interchangeable; this report always shows per-leg stats as primary",
    ],
    byYear: [
      { year: "2021", returnPct: 22.07 },
      { year: "2022", returnPct: 13.54 },
      { year: "2023", returnPct: 0.0 },
      { year: "2024", returnPct: 4.36 },
      { year: "2025", returnPct: 0.19 },
      { year: "2026", returnPct: -0.38 },
    ],
    costBasis: { roundTripCostPct: 0.0, tradesPerYear: 373 / 5 },
    // Real entry-time sweep from the original backtest_kit run (ZeroDTE_EntryTime_Sweep
    // sheet in BANKNIFTY_Option_Selling_Results.xlsx) — net points/day at each
    // entry time, all else held fixed. Not a 2D grid (only one parameter varied),
    // but genuine sweep data, not a fabricated heatmap.
    sensitivitySweep: {
      label: "Net pts/day by entry time (BANKNIFTY, all else fixed)",
      baseLabel: "09:50",
      points: [
        { x: "09:20", netPtsPerDay: 25.85 },
        { x: "09:30", netPtsPerDay: 22.34 },
        { x: "09:40", netPtsPerDay: 21.4 },
        { x: "09:50", netPtsPerDay: 25.15, isBase: true },
        { x: "10:00", netPtsPerDay: 20.33 },
        { x: "10:30", netPtsPerDay: 28.33 },
        { x: "11:00", netPtsPerDay: 25.87 },
      ],
    },
    // Computed directly from ZeroDTE_Legs (373 rows) in the same workbook —
    // per-leg pnl_inr bucketed, and a daily-aggregated drawdown-event scan.
    tradeDistribution: {
      totalTrades: 373,
      buckets: [
        { label: "< -3,000", count: 0 },
        { label: "-3,000 to -2,000", count: 1 },
        { label: "-2,000 to -1,000", count: 156 },
        { label: "-1,000 to 0", count: 49 },
        { label: "0 to 1,000", count: 0 },
        { label: "1,000 to 2,000", count: 81 },
        { label: "2,000 to 3,000", count: 86 },
        { label: ">= 3,000", count: 0 },
      ],
    },
    drawdownEvents: {
      numEvents: 22,
      maxDepthInr: -7281.75,
      avgDepthInr: -1545.09,
      avgDurationDays: 42.4,
      maxDurationDays: 334,
      maxEventDates: "29 May 2025 – 28 Apr 2026",
    },
  },
];

export function getReportBySlug(slug: string): ReportDetail | undefined {
  return REPORTS.find((r) => r.slug === slug);
}
