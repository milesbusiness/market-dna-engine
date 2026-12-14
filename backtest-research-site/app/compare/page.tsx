"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { Nav } from "@/components/Nav";
import { Footer } from "@/components/Footer";
import { REPORTS, type ReportDetail } from "@/lib/data/reports";

function fmtPct(v: number | null) {
  if (v === null) return "—";
  const sign = v > 0 ? "+" : "";
  return `${sign}${v.toFixed(1)}%`;
}

// Calmar-style ratio (CAGR / |MaxDrawdown|): computed purely from fields
// already shown on every report, never a new invented statistic. We do
// NOT show "Expectancy" (a pattern seen on a competitor's screener) here
// because that needs avg win/loss per trade, which isn't in our data
// model yet — showing it without real per-trade figures would be a
// fabricated number dressed up as a metric.
function calmar(r: ReportDetail): number | null {
  if (r.cagr === null || r.maxDrawdown === null || r.maxDrawdown === 0) return null;
  return r.cagr / Math.abs(r.maxDrawdown);
}

type SortKey = "title" | "verdict" | "cagr" | "maxDrawdown" | "winRate" | "calmar";
type Verdict = ReportDetail["verdict"];

const VERDICT_LABEL: Record<Verdict, string> = {
  validated: "Validated",
  rejected: "Rejected",
  research: "Research",
};

export default function ComparePage() {
  const [sortKey, setSortKey] = useState<SortKey>("calmar");
  const [sortDir, setSortDir] = useState<1 | -1>(-1);
  const [verdictFilter, setVerdictFilter] = useState<Verdict | "all">("all");

  const rows = useMemo(() => {
    const filtered = verdictFilter === "all" ? REPORTS : REPORTS.filter((r) => r.verdict === verdictFilter);
    const withCalmar = filtered.map((r) => ({ r, calmar: calmar(r) }));
    withCalmar.sort((a, b) => {
      let av: number | string | null;
      let bv: number | string | null;
      if (sortKey === "calmar") {
        av = a.calmar;
        bv = b.calmar;
      } else if (sortKey === "title" || sortKey === "verdict") {
        av = a.r[sortKey];
        bv = b.r[sortKey];
      } else {
        av = a.r[sortKey];
        bv = b.r[sortKey];
      }
      if (av === null && bv === null) return 0;
      if (av === null) return 1;
      if (bv === null) return -1;
      if (typeof av === "string" || typeof bv === "string") {
        return sortDir * String(av).localeCompare(String(bv));
      }
      return sortDir * ((av as number) - (bv as number));
    });
    return withCalmar;
  }, [sortKey, sortDir, verdictFilter]);

  function toggleSort(key: SortKey) {
    if (key === sortKey) {
      setSortDir((d) => (d === 1 ? -1 : 1) as 1 | -1);
    } else {
      setSortKey(key);
      setSortDir(-1);
    }
  }

  function SortHeader({ k, label, align = "right" }: { k: SortKey; label: string; align?: "left" | "right" }) {
    const active = sortKey === k;
    return (
      <th
        className={`px-4 py-3 font-medium cursor-pointer select-none hover:text-stone-800 ${
          align === "right" ? "text-right" : "text-left"
        }`}
        onClick={() => toggleSort(k)}
      >
        {label}
        <span className="inline-block w-3 text-stone-400">{active ? (sortDir === 1 ? " ▲" : " ▼") : ""}</span>
      </th>
    );
  }

  return (
    <main className="min-h-screen bg-stone-50 flex flex-col">
      <Nav active="reports" />

      <section className="max-w-4xl mx-auto px-6 py-10 flex-1 w-full">
        <h1 className="text-2xl font-bold text-stone-900 mb-1">Compare strategies</h1>
        <p className="text-sm text-stone-500 mb-4">
          Every strategy we&apos;ve tested, side by side — sortable by any column. Click through
          to a report for the full methodology and caveats before drawing any conclusion from
          these numbers alone.
        </p>

        <div className="flex gap-2 mb-4">
          {(["all", "validated", "research", "rejected"] as const).map((v) => (
            <button
              key={v}
              onClick={() => setVerdictFilter(v)}
              className={`text-xs font-semibold px-3 py-1.5 rounded-full border transition-colors ${
                verdictFilter === v
                  ? "bg-stone-900 text-white border-stone-900"
                  : "bg-white text-stone-600 border-stone-300 hover:border-stone-400"
              }`}
            >
              {v === "all" ? "All" : VERDICT_LABEL[v]}
            </button>
          ))}
        </div>

        <div className="bg-white border border-stone-200 rounded-xl overflow-hidden overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-stone-500 border-b border-stone-200 bg-stone-50">
                <SortHeader k="title" label="Strategy" align="left" />
                <SortHeader k="verdict" label="Verdict" align="left" />
                <SortHeader k="cagr" label="CAGR" />
                <SortHeader k="maxDrawdown" label="Max Drawdown" />
                <SortHeader k="winRate" label="Win Rate" />
                <SortHeader k="calmar" label="CAGR / |MaxDD|" />
                <th className="px-4 py-3 font-medium">Period</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(({ r, calmar: c }) => (
                <tr key={r.slug} className="border-b border-stone-100 last:border-0">
                  <td className="px-4 py-3 font-medium text-stone-900">
                    <Link href={`/reports/${r.slug}`} className="hover:underline">
                      {r.title}
                    </Link>
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`text-xs font-semibold px-2 py-1 rounded-full whitespace-nowrap ${
                        r.verdict === "validated"
                          ? "bg-emerald-100 text-emerald-800"
                          : r.verdict === "rejected"
                            ? "bg-stone-200 text-stone-700"
                            : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {VERDICT_LABEL[r.verdict]}
                    </span>
                  </td>
                  <td
                    className={`px-4 py-3 text-right font-medium ${
                      r.cagr !== null && r.cagr >= 0 ? "text-emerald-600" : "text-rose-600"
                    }`}
                  >
                    {fmtPct(r.cagr)}
                  </td>
                  <td className="px-4 py-3 text-right font-medium text-rose-600">{fmtPct(r.maxDrawdown)}</td>
                  <td className="px-4 py-3 text-right">
                    {r.winRate !== null ? `${r.winRate.toFixed(0)}%` : "—"}
                  </td>
                  <td className="px-4 py-3 text-right font-mono">{c !== null ? c.toFixed(2) : "—"}</td>
                  <td className="px-4 py-3 text-stone-500">{r.years}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <p className="text-xs text-stone-400 mt-6">
          CAGR and drawdown are not directly comparable across strategies with different
          test periods, universes, or cost assumptions — see each report&apos;s own
          methodology. &quot;CAGR / |MaxDD|&quot; is a simple risk-adjusted ratio computed
          from the two figures already shown, not an independently validated statistic.{" "}
          <Link href="/glossary" className="underline hover:text-stone-600">
            How to read these numbers
          </Link>
          .
        </p>
      </section>

      <Footer />
    </main>
  );
}
