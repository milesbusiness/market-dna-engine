import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getReportBySlug, REPORTS } from "@/lib/data/reports";
import { ReportTabs } from "@/components/ReportTabs";
import { Nav } from "@/components/Nav";
import { Footer } from "@/components/Footer";

// Tabbed detail layout modeled on the Sensibull/AlgoTest/Tradetron pattern
// surveyed this session: headline metric row up top, then tabs instead of
// one long scrolling page. A locked report shows the headline row (the
// "preview") but gates the methodology/caveats/trade-ledger body — the
// paywall teaser. For an unlocked (e.g. rejected-strategy) report, the
// full honest write-up is public, which is itself part of the pitch.

export function generateStaticParams() {
  return REPORTS.map((r) => ({ slug: r.slug }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const report = getReportBySlug(slug);
  if (!report) return {};
  return { title: report.title, description: report.summary };
}

function fmtPct(v: number | null) {
  if (v === null) return "—";
  const sign = v > 0 ? "+" : "";
  return `${sign}${v.toFixed(1)}%`;
}

export default async function ReportDetailPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const report = getReportBySlug(slug);
  if (!report) notFound();

  return (
    <main className="min-h-screen bg-stone-50 flex flex-col">
      <Nav active="reports" />

      <section className="max-w-4xl mx-auto px-6 py-10 flex-1 w-full">
        <Link href="/reports" className="text-sm text-stone-500 hover:text-stone-900 mb-4 inline-block">
          ← All reports
        </Link>
        <h1 className="text-2xl font-bold text-stone-900 mb-1">{report.title}</h1>

        {/* Author/credibility line — the trust pattern seen on AlgoTest's RA
            Algos marketplace (analyst name + a real track-record stat). We
            are not a SEBI Research Analyst and never claim to be — this is
            an honest count of this site's own published track record, not
            a credential. */}
        <p className="text-sm text-stone-500 mb-3">
          Researched by Dilip Kumar Jena ·{" "}
          {REPORTS.length} strategies tested, {REPORTS.filter((r) => r.verdict === "validated").length}{" "}
          validated, {REPORTS.filter((r) => r.verdict === "rejected").length} published as rejected
        </p>

        {/* Context strip: compact colored chips, modeled on the pattern
            seen on Opstra's tool pages (Spot/IV/DTE chips) — scannable
            at-a-glance context before the headline numbers. Only shows
            what we can derive honestly from existing data: no invented
            stats. */}
        <div className="flex flex-wrap gap-2 mb-4">
          <span className="text-xs font-medium px-2.5 py-1 rounded-md bg-stone-100 text-stone-700">
            {report.years}
          </span>
          <span
            className={`text-xs font-medium px-2.5 py-1 rounded-md ${
              report.verdict === "validated"
                ? "bg-emerald-100 text-emerald-800"
                : report.verdict === "rejected"
                  ? "bg-stone-200 text-stone-700"
                  : "bg-amber-100 text-amber-800"
            }`}
          >
            {report.verdict === "validated" ? "Validated" : report.verdict === "rejected" ? "Rejected" : "Research"}
          </span>
          {report.costBasis && (
            <span className="text-xs font-medium px-2.5 py-1 rounded-md bg-sky-100 text-sky-800">
              ~{Math.round(report.costBasis.tradesPerYear)} trades/yr
            </span>
          )}
          {report.costBasis && (
            <span className="text-xs font-medium px-2.5 py-1 rounded-md bg-violet-100 text-violet-800">
              {report.costBasis.roundTripCostPct}% round-trip cost assumed
            </span>
          )}
        </div>

        {/* Headline metric row */}
        <div className="grid grid-cols-3 gap-4 bg-white border border-stone-200 rounded-xl p-5 mb-6">
          <div>
            <div className="text-xs text-stone-500">CAGR</div>
            <div
              className={`text-2xl font-bold ${
                report.cagr !== null && report.cagr >= 0 ? "text-emerald-600" : "text-rose-600"
              }`}
            >
              {fmtPct(report.cagr)}
            </div>
          </div>
          <div>
            <div className="text-xs text-stone-500">Max Drawdown</div>
            <div className="text-2xl font-bold text-rose-600">{fmtPct(report.maxDrawdown)}</div>
          </div>
          <div>
            <div className="text-xs text-stone-500">Win Rate</div>
            <div className="text-2xl font-bold text-stone-900">
              {report.winRate !== null ? `${report.winRate.toFixed(0)}%` : "—"}
            </div>
          </div>
        </div>

        <p className="text-stone-700 mb-8">{report.summary}</p>

        {report.locked ? (
          <div className="bg-white border border-stone-200 rounded-xl p-8 text-center">
            <p className="text-stone-700 mb-4">
              Full methodology, year-by-year breakdown, downloadable trade-ledger
              Excel workbook, and caveats are available to subscribers.
            </p>
            <Link
              href="/pricing"
              className="inline-block rounded-lg bg-stone-900 text-white px-6 py-3 font-medium hover:bg-stone-700 transition-colors"
            >
              Subscribe to unlock
            </Link>
          </div>
        ) : (
          <>
            <ReportTabs report={report} />
            <a
              href={`/reports/${report.slug}.xlsx`}
              download
              className="inline-flex items-center gap-2 text-sm text-stone-600 hover:text-stone-900 mt-4"
            >
              ⬇ Download full Excel workbook (trade ledger, monthly/daily P&L)
            </a>
          </>
        )}

        <p className="text-xs text-stone-400 mt-10 border-t border-stone-200 pt-4">
          Educational and analytical content only. Not investment advice. Past
          performance does not indicate future results.{" "}
          <Link href="/disclaimer" className="underline hover:text-stone-600">
            Full disclaimer
          </Link>
          .
        </p>
      </section>

      <Footer />
    </main>
  );
}
