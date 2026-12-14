import type { Metadata } from "next";
import { ReportCard } from "@/components/ReportCard";
import { Nav } from "@/components/Nav";
import { Footer } from "@/components/Footer";
import { REPORTS } from "@/lib/data/reports";

export const metadata: Metadata = {
  title: "All reports",
  description:
    "Every strategy we've tested on NIFTY and BANKNIFTY — validated leads and honest rejections alike.",
};

export default function ReportsPage() {
  const validated = REPORTS.filter((r) => r.verdict === "validated");
  const rejected = REPORTS.filter((r) => r.verdict === "rejected");
  const research = REPORTS.filter((r) => r.verdict === "research");

  return (
    <main className="min-h-screen bg-stone-50 flex flex-col">
      <Nav active="reports" />

      <section className="max-w-5xl mx-auto px-6 py-10 flex-1 w-full">
        <h1 className="text-2xl font-bold text-stone-900 mb-1">All reports</h1>
        <p className="text-sm text-stone-500 mb-8">
          Every strategy tested, validated leads and honest rejections alike.
        </p>

        {validated.length > 0 && (
          <div className="mb-10">
            <h2 className="text-sm font-semibold text-emerald-700 uppercase tracking-wide mb-4">
              Validated leads
            </h2>
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
              {validated.map((r) => (
                <ReportCard key={r.slug} data={r} />
              ))}
            </div>
          </div>
        )}

        {research.length > 0 && (
          <div className="mb-10">
            <h2 className="text-sm font-semibold text-amber-700 uppercase tracking-wide mb-4">
              Research in progress
            </h2>
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
              {research.map((r) => (
                <ReportCard key={r.slug} data={r} />
              ))}
            </div>
          </div>
        )}

        {rejected.length > 0 && (
          <div>
            <h2 className="text-sm font-semibold text-stone-500 uppercase tracking-wide mb-4">
              Rejected — and why
            </h2>
            <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
              {rejected.map((r) => (
                <ReportCard key={r.slug} data={r} />
              ))}
            </div>
          </div>
        )}
      </section>

      <Footer />
    </main>
  );
}
