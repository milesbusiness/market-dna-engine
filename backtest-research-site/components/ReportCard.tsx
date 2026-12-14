// Compact summary card — modeled directly on the AlgoTest/Sensibull pattern
// surveyed this session: strategy name + status badge, 2-4 headline numbers
// only, color-coded green/red for profit/loss, nothing else. Doubles as the
// free "preview" shown to visitors before they subscribe (the full report —
// equity curve, trade ledger, by-year breakdown — sits behind the paywall).

type Verdict = "validated" | "rejected" | "research";

export interface ReportCardData {
  slug: string;
  title: string;
  verdict: Verdict;
  cagr: number | null;
  maxDrawdown: number | null;
  winRate: number | null;
  years: string;
  locked: boolean;
}

const VERDICT_STYLE: Record<Verdict, { label: string; className: string }> = {
  validated: { label: "VALIDATED LEAD", className: "bg-emerald-100 text-emerald-800" },
  rejected: { label: "REJECTED — WHY IT FAILED", className: "bg-stone-200 text-stone-700" },
  research: { label: "RESEARCH IN PROGRESS", className: "bg-amber-100 text-amber-800" },
};

function fmtPct(v: number | null) {
  if (v === null) return "—";
  const sign = v > 0 ? "+" : "";
  return `${sign}${v.toFixed(1)}%`;
}

export function ReportCard({ data }: { data: ReportCardData }) {
  const verdict = VERDICT_STYLE[data.verdict];

  return (
    <div className="rounded-xl border border-stone-200 bg-white p-5 shadow-sm hover:shadow-md transition-shadow">
      <div className="flex items-start justify-between gap-2 mb-3">
        <span className={`text-xs font-semibold px-2 py-1 rounded-full whitespace-nowrap ${verdict.className}`}>
          {verdict.label}
        </span>
        <span className="text-xs text-stone-400 whitespace-nowrap shrink-0">{data.years}</span>
      </div>

      <h3 className="text-lg font-semibold text-stone-900 mb-4">{data.title}</h3>

      <div className="grid grid-cols-3 gap-3 mb-4">
        <div>
          <div className="text-xs text-stone-500">CAGR</div>
          <div className={`text-lg font-bold ${data.cagr !== null && data.cagr >= 0 ? "text-emerald-600" : "text-rose-600"}`}>
            {fmtPct(data.cagr)}
          </div>
        </div>
        <div>
          <div className="text-xs text-stone-500">Max Drawdown</div>
          <div className="text-lg font-bold text-rose-600">{fmtPct(data.maxDrawdown)}</div>
        </div>
        <div>
          <div className="text-xs text-stone-500">Win Rate</div>
          <div className="text-lg font-bold text-stone-900">
            {data.winRate !== null ? `${data.winRate.toFixed(0)}%` : "—"}
          </div>
        </div>
      </div>

      {data.locked ? (
        <button className="w-full rounded-lg bg-stone-900 text-white text-sm font-medium py-2 hover:bg-stone-700 transition-colors">
          Subscribe to view full report
        </button>
      ) : (
        <a
          href={`/reports/${data.slug}`}
          className="block w-full text-center rounded-lg border border-stone-300 text-sm font-medium py-2 hover:bg-stone-50 transition-colors"
        >
          View full report →
        </a>
      )}
    </div>
  );
}
