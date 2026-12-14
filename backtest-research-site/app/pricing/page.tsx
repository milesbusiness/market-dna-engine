import type { Metadata } from "next";
import Link from "next/link";
import { Nav } from "@/components/Nav";
import { Footer } from "@/components/Footer";

// Billing has moved to TradePlatform (its own, already-working Razorpay
// subscription system — see backend/app/api/v1/endpoints/subscriptions.py).
// This site's own billing routes (SubscribeButton, razorpay-webhook,
// api/subscribe) were deleted outright, not just disabled, once this
// page stopped referencing them — dead code that's "kept for reference"
// just confuses the next person who finds it.
const TRADEPLATFORM_PRICING_URL =
  process.env.NEXT_PUBLIC_TRADEPLATFORM_URL ?? "http://localhost:5173";

export const metadata: Metadata = {
  title: "Pricing",
  description: "One simple monthly plan for full access to every backtest research report.",
};

const FAQS = [
  {
    q: "Is this investment advice?",
    a: "No. Every report is educational and analytical content about historical backtests. We never tell you to buy or sell anything — see the full disclaimer.",
  },
  {
    q: "Do you execute trades or hold my money?",
    a: "No. We have no access to your broker account or funds. Any decision to trade, and its execution, is entirely yours.",
  },
  {
    q: "Can I cancel anytime?",
    a: "Yes, the subscription is month-to-month with no lock-in.",
  },
  {
    q: "Why do you publish rejected strategies?",
    a: "Because knowing what doesn't work — and why — is as valuable as knowing what does. Most backtest content only shows winners; we think that's misleading.",
  },
];

// Single simple tier per the plan — deliberately not overbuilt into
// multiple tiers before any paying subscriber exists. Checkout wiring
// (Razorpay subscription) is a follow-up once a Razorpay account/plan ID
// exist — this renders the page and pricing, button is inert until then.
export default function PricingPage() {
  return (
    <main className="min-h-screen bg-stone-50 flex flex-col">
      <Nav active="pricing" />

      <section className="max-w-md mx-auto px-6 py-16 text-center w-full">
        <h1 className="text-2xl font-bold text-stone-900 mb-2">One simple plan</h1>
        <p className="text-stone-500 mb-8">
          Full access to every report — validated leads and honest rejections alike.
        </p>

        <div className="bg-white border border-stone-200 rounded-xl p-8">
          <div className="text-4xl font-bold text-stone-900 mb-1">₹699</div>
          <div className="text-sm text-stone-500 mb-6">per month</div>
          <ul className="text-left text-sm text-stone-700 space-y-2 mb-8">
            <li>✓ Full methodology, trade ledger &amp; caveats on every report</li>
            <li>✓ New reports as they&apos;re completed</li>
            <li>✓ No live signals, no execution — research only</li>
          </ul>
          <a
            href={`${TRADEPLATFORM_PRICING_URL}/pricing`}
            className="block w-full text-center rounded-lg bg-stone-900 text-white py-2.5 text-sm font-medium hover:bg-stone-800 transition-colors"
          >
            Subscribe on TradePlatform
          </a>
        </div>

        <p className="text-xs text-stone-400 mt-8">
          Educational and analytical content only. Not investment advice.{" "}
          <Link href="/disclaimer" className="underline hover:text-stone-600">
            Full disclaimer
          </Link>
          .
        </p>
      </section>

      {/* Row-by-row Free vs Subscriber comparison, modeled on the
          Basic-vs-Premium feature table pattern seen on Opstra's pricing
          page — one row per capability rather than prose. We have one
          paid tier (not several), so this is Free vs Subscriber, not a
          multi-tier matrix — kept honest to what this product actually
          offers. */}
      <section className="max-w-2xl mx-auto px-6 pb-16 w-full">
        <h2 className="text-sm font-semibold text-stone-500 uppercase tracking-wide mb-4 text-center">
          What you get
        </h2>
        <div className="bg-white border border-stone-200 rounded-xl overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-stone-500 border-b border-stone-200 bg-stone-50">
                <th className="px-4 py-3 font-medium">Feature</th>
                <th className="px-4 py-3 font-medium text-center">Free</th>
                <th className="px-4 py-3 font-medium text-center">Subscriber</th>
              </tr>
            </thead>
            <tbody>
              {[
                ["Rejected-strategy reports (full write-up)", true, true],
                ["Headline CAGR / drawdown / win-rate card", true, true],
                ["Compare strategies (sortable leaderboard)", true, true],
                ["Full methodology & caveats on every report", false, true],
                ["Year-by-year breakdown & equity chart", false, true],
                ["Downloadable Excel trade ledger", false, true],
                ["Cost-sensitivity slider", false, true],
                ["New validated-lead reports as completed", false, true],
              ].map(([feature, free, paid]) => (
                <tr key={feature as string} className="border-b border-stone-100 last:border-0">
                  <td className="px-4 py-3 text-stone-700">{feature as string}</td>
                  <td className="px-4 py-3 text-center">
                    {free ? <span className="text-emerald-600">✓</span> : <span className="text-stone-300">—</span>}
                  </td>
                  <td className="px-4 py-3 text-center">
                    {paid ? <span className="text-emerald-600">✓</span> : <span className="text-stone-300">—</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="max-w-2xl mx-auto px-6 pb-20 w-full">
        <h2 className="text-sm font-semibold text-stone-500 uppercase tracking-wide mb-4 text-center">
          Frequently asked
        </h2>
        <div className="space-y-4">
          {FAQS.map((f) => (
            <div key={f.q} className="bg-white border border-stone-200 rounded-xl p-5">
              <h3 className="font-semibold text-stone-900 mb-1">{f.q}</h3>
              <p className="text-sm text-stone-600">{f.a}</p>
            </div>
          ))}
        </div>
      </section>

      <Footer />
    </main>
  );
}
