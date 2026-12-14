import type { Metadata } from "next";
import { Nav } from "@/components/Nav";
import { Footer } from "@/components/Footer";

export const metadata: Metadata = {
  title: "How to read a backtest",
  description: "Plain-English explanations of CAGR, drawdown, Sharpe ratio, win rate, and what makes a backtest trustworthy.",
};

const TERMS = [
  {
    term: "CAGR (Compound Annual Growth Rate)",
    body: "The single annual growth rate that would turn your starting capital into your ending capital over the period tested, assuming it compounded smoothly. A strategy with 15% CAGR over 10 years roughly 4x'd your money — but CAGR alone hides how bumpy the ride was.",
  },
  {
    term: "Max Drawdown",
    body: "The largest peak-to-trough decline your portfolio would have experienced, in percentage terms. This is arguably more important than CAGR for most people — a strategy with a great CAGR but a -50% drawdown will test whether you can actually stay invested through it. We always report this from the daily equity curve, not monthly, because monthly figures can hide a much worse intra-month decline.",
  },
  {
    term: "Win Rate",
    body: "The percentage of trades that were profitable. A high win rate sounds good, but it means nothing on its own — a strategy can win 90% of trades and still lose money overall if the few losses are much larger than the many small wins. Always look at win rate alongside average win size vs. average loss size.",
  },
  {
    term: "Walk-forward / Year-by-year stability",
    body: "Instead of one aggregate number across the whole test period, breaking results down year by year reveals whether a strategy worked consistently or whether one lucky year (or one unlucky one) is carrying — or sinking — the entire result. A strategy that only worked in 2020's volatility, for example, is a red flag if nothing since has resembled 2020.",
  },
  {
    term: "Transaction costs / slippage",
    body: "Every real trade costs something — brokerage, STT, slippage between the signal price and your actual fill. A backtest run with zero costs ('gross') can look dramatically better than the same strategy run with realistic costs ('net'). This is the single most common way backtest results get inflated, intentionally or not — which is why every report on this site shows costs applied, and we reject strategies that only work gross.",
  },
  {
    term: "Survivorship bias",
    body: "Testing a strategy only on stocks/ETFs that still exist today ignores the ones that got delisted, merged, or failed along the way — which makes historical results look better than they would have been to someone actually living through that period. We flag this explicitly wherever it applies to a report's universe.",
  },
  {
    term: "Benchmark comparison",
    body: "A strategy's CAGR only means something relative to what you could have gotten by simply buying and holding an index (NIFTY 50, for example) over the same period. A strategy that returns 12% CAGR sounds fine until you learn NIFTY itself returned 14% over that period with less effort.",
  },
];

export default function GlossaryPage() {
  return (
    <main className="min-h-screen bg-stone-50 flex flex-col">
      <Nav />

      <section className="max-w-3xl mx-auto px-6 py-10 flex-1 w-full">
        <h1 className="text-2xl font-bold text-stone-900 mb-2">How to read a backtest</h1>
        <p className="text-stone-500 mb-8">
          Every metric we show, explained plainly — and why each one can mislead you if you
          only look at it in isolation.
        </p>

        <div className="space-y-5">
          {TERMS.map((t) => (
            <div key={t.term} className="bg-white border border-stone-200 rounded-xl p-5">
              <h2 className="font-semibold text-stone-900 mb-2">{t.term}</h2>
              <p className="text-sm text-stone-600 leading-relaxed">{t.body}</p>
            </div>
          ))}
        </div>
      </section>

      <Footer />
    </main>
  );
}
