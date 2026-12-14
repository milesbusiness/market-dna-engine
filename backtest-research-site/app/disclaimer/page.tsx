import type { Metadata } from "next";
import { Nav } from "@/components/Nav";
import { Footer } from "@/components/Footer";

export const metadata: Metadata = {
  title: "Disclaimer & Methodology",
  description: "Our compliance disclaimer and methodology standards — not investment advice.",
};

// Compliance copy per the plan's SEBI section. Draft for a lawyer/CA
// review before any real subscriber is charged — this is a defensible
// starting position, not a substitute for that consult.
export default function DisclaimerPage() {
  return (
    <main className="min-h-screen bg-stone-50 flex flex-col">
      <Nav />

      <section className="max-w-3xl mx-auto px-6 py-10 flex-1 w-full text-stone-700 [&_h1]:text-2xl [&_h1]:font-bold [&_h1]:text-stone-900 [&_h1]:mb-6 [&_h2]:text-lg [&_h2]:font-semibold [&_h2]:text-stone-900 [&_h2]:mt-8 [&_h2]:mb-2 [&_p]:leading-relaxed [&_p]:mb-2">
        <h1>Disclaimer &amp; Methodology</h1>

        <h2>Not investment advice</h2>
        <p>
          Everything on this site — every report, chart, statistic, and piece of
          commentary — is educational and analytical content about historical
          market data. Nothing here is a recommendation to buy, sell, or hold any
          security, derivative, or financial instrument. We are not a SEBI-registered
          Research Analyst or Investment Adviser, and nothing on this site should be
          construed as research or advice under SEBI&apos;s Research Analyst
          Regulations, 2014 or Investment Adviser Regulations, 2013.
        </p>

        <h2>No execution, no signals</h2>
        <p>
          We do not place trades on your behalf, do not provide live buy/sell signals
          tied to your money, and do not have access to or custody of your funds or
          brokerage account. Any decision to trade, and its execution, is entirely
          yours, made independently and through your own SEBI-registered broker.
        </p>

        <h2>Past performance</h2>
        <p>
          All figures shown (CAGR, drawdown, win rate, and any other statistic) are
          the results of historical backtests — simulated performance based on past
          market data, not real trading results, and not a guarantee or indication of
          future performance. Backtests have inherent limitations, including
          hindsight bias in strategy design, data quality issues, and assumptions
          about transaction costs and execution that may not hold in live trading.
          Every report states its own specific caveats and what it does not account
          for.
        </p>

        <h2>Data sources</h2>
        <p>
          Reports are built from NSE&apos;s own publicly published end-of-day market
          data. We do not redistribute any broker&apos;s proprietary or licensed
          market data.
        </p>

        <h2>Methodology discipline</h2>
        <p>
          Every strategy on this site, successful or not, is tested with the same
          standard: realistic transaction costs, walk-forward or year-by-year
          stability checks rather than a single aggregate number, and explicit
          disclosure of data limitations and assumptions. We publish rejected
          strategies and explain why they failed — most backtesting content only
          shows what worked.
        </p>

        <h2 className="mt-12">Frequently asked questions</h2>

        <h2 className="text-base mt-4">How current is the data?</h2>
        <p>
          Reports are generated offline from NSE&apos;s end-of-day data, not live —
          there is no real-time feed on this site. Each report states the exact date
          range it was tested on.
        </p>

        <h2 className="text-base mt-4">Which instruments/universe does each report actually cover?</h2>
        <p>
          Every report states its universe explicitly in its Methodology tab —
          e.g. &quot;NSE equities, liquidity-filtered&quot; or &quot;today&apos;s Nifty
          500 constituent list.&quot; A strategy tested on a narrower or
          survivorship-biased universe than its headline suggests is flagged in that
          report&apos;s Caveats tab, not hidden in a footnote.
        </p>

        <h2 className="text-base mt-4">Why are some reports marked &quot;Rejected&quot;?</h2>
        <p>
          Because they genuinely didn&apos;t work once tested with realistic costs
          and a proper walk-forward check. We publish these deliberately — most
          backtesting content only shows winners, which silently overstates how
          reliable backtesting claims tend to be in general.
        </p>

        <h2 className="text-base mt-4">Can I get a refund?</h2>
        <p>
          Subscription and refund terms will be published on the Pricing page before
          any paid plan goes live. Nothing on this site currently accepts payment.
        </p>

        <h2 className="text-base mt-4">Who do I contact with questions?</h2>
        <p>
          Use the contact details on the Pricing page once published. This is a
          research/education product, not brokerage or advisory support — we cannot
          advise on your personal trades or portfolio.
        </p>

        <p className="text-sm text-stone-400 mt-8">
          This page is a draft starting position and has not yet been reviewed by a
          lawyer or chartered accountant. It will be reviewed before any subscriber
          is charged.
        </p>
      </section>

      <Footer />
    </main>
  );
}
