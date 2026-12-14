import Link from "next/link";
import { ReportCard } from "@/components/ReportCard";
import { Nav } from "@/components/Nav";
import { Footer } from "@/components/Footer";
import { REPORTS } from "@/lib/data/reports";
import { DigestSignup } from "@/components/DigestSignup";

const DIFFERENTIATORS = [
  {
    title: "We publish the failures too",
    body: "Most backtest content only shows winners. We show rejected strategies and exactly why they failed — including the mistakes, like an uncompounded-return artifact that made one strategy look 16x better than it was.",
  },
  {
    title: "Realistic costs, every time",
    body: "Transaction costs applied to every test. A strategy that only wins gross, before costs, is reported as a loser — not hidden.",
  },
  {
    title: "Year-by-year, not one aggregate number",
    body: "A single CAGR number can hide a strategy that only worked in one lucky year. Every report breaks results down by year and checks walk-forward stability.",
  },
];

export default function Home() {
  return (
    <main className="min-h-screen bg-stone-50 flex flex-col">
      <Nav active="reports" />

      <section className="max-w-5xl mx-auto px-6 py-16 sm:py-20 text-center">
        <h1 className="text-3xl sm:text-4xl font-bold text-stone-900 mb-4 leading-tight">
          Honest backtest research on NIFTY, BANKNIFTY, and more
        </h1>
        <p className="text-lg text-stone-600 max-w-2xl mx-auto mb-2">
          Rigorous, walk-forward-tested strategy research — including every idea that
          <strong> didn&apos;t</strong> work and why. Most backtest content only shows winners.
        </p>
        <p className="text-sm text-stone-400 max-w-xl mx-auto mb-8">
          Educational and analytical content only. Not investment advice, not a
          recommendation to buy or sell any security. Past performance does not
          indicate future results. You decide and execute independently.
        </p>
        <div className="flex items-center justify-center gap-3">
          <Link
            href="/reports"
            className="inline-block rounded-lg bg-stone-900 text-white px-6 py-3 font-medium hover:bg-stone-700 transition-colors"
          >
            See the research
          </Link>
          <Link
            href="/pricing"
            className="inline-block rounded-lg border border-stone-300 px-6 py-3 font-medium hover:bg-white transition-colors"
          >
            Pricing
          </Link>
        </div>
      </section>

      <section className="max-w-5xl mx-auto px-6 pb-16">
        <div className="grid sm:grid-cols-3 gap-5">
          {DIFFERENTIATORS.map((d) => (
            <div key={d.title} className="bg-white border border-stone-200 rounded-xl p-5">
              <h3 className="font-semibold text-stone-900 mb-2">{d.title}</h3>
              <p className="text-sm text-stone-600 leading-relaxed">{d.body}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="max-w-5xl mx-auto px-6 pb-20">
        <div className="flex items-baseline justify-between mb-4">
          <h2 className="text-sm font-semibold text-stone-500 uppercase tracking-wide">
            Latest reports
          </h2>
          <Link href="/reports" className="text-sm text-stone-600 hover:text-stone-900">
            View all →
          </Link>
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {REPORTS.map((r) => (
            <ReportCard key={r.slug} data={r} />
          ))}
        </div>
      </section>

      <section className="max-w-5xl mx-auto px-6 pb-20">
        <div className="bg-white border border-stone-200 rounded-xl p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
          <div>
            <h3 className="font-semibold text-stone-900">Get notified of new reports</h3>
            <p className="text-sm text-stone-500">No spam, just an email when a new backtest drops.</p>
          </div>
          <DigestSignup />
        </div>
      </section>

      <Footer />
    </main>
  );
}
