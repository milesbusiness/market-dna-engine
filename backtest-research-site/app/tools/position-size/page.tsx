"use client";

// Pure arithmetic tool — deliberately stays a calculator, never a
// recommendation. No symbol lookup, no "buy this", no price suggestion.
import { useState } from "react";
import Link from "next/link";
import { Nav } from "@/components/Nav";
import { Footer } from "@/components/Footer";

export default function PositionSizeCalculator() {
  const [capital, setCapital] = useState(100000);
  const [riskPct, setRiskPct] = useState(1);
  const [entry, setEntry] = useState(1000);
  const [stop, setStop] = useState(950);

  const riskAmount = capital * (riskPct / 100);
  const perShareRisk = Math.abs(entry - stop);
  const shares = perShareRisk > 0 ? Math.floor(riskAmount / perShareRisk) : 0;
  const positionValue = shares * entry;
  const positionPctOfCapital = capital > 0 ? (positionValue / capital) * 100 : 0;

  return (
    <main className="min-h-screen bg-stone-50 flex flex-col">
      <Nav />

      <section className="max-w-xl mx-auto px-6 py-10 flex-1 w-full">
        <h1 className="text-2xl font-bold text-stone-900 mb-1">Position-size calculator</h1>
        <p className="text-sm text-stone-500 mb-8">
          Pure arithmetic — how many shares to risk a fixed percentage of your capital on
          one trade, given your stop-loss distance. This is a calculator, not a
          recommendation to take any specific trade.
        </p>

        <div className="bg-white border border-stone-200 rounded-xl p-6 space-y-5">
          <div>
            <label className="block text-sm font-medium text-stone-700 mb-1">
              Total trading capital (₹)
            </label>
            <input
              type="number"
              value={capital}
              onChange={(e) => setCapital(Number(e.target.value))}
              className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-stone-700 mb-1">
              Risk per trade (% of capital)
            </label>
            <input
              type="number"
              step="0.1"
              value={riskPct}
              onChange={(e) => setRiskPct(Number(e.target.value))}
              className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm"
            />
            <p className="text-xs text-stone-400 mt-1">
              Most risk-management guidance suggests 0.5%–2% per trade — this is a common
              convention, not a recommendation specific to you.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-stone-700 mb-1">Entry price (₹)</label>
              <input
                type="number"
                value={entry}
                onChange={(e) => setEntry(Number(e.target.value))}
                className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-stone-700 mb-1">Stop-loss price (₹)</label>
              <input
                type="number"
                value={stop}
                onChange={(e) => setStop(Number(e.target.value))}
                className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm"
              />
            </div>
          </div>
        </div>

        <div className="bg-stone-900 text-white rounded-xl p-6 mt-5">
          <div className="grid grid-cols-2 gap-6">
            <div>
              <div className="text-xs text-stone-400">Risk amount</div>
              <div className="text-xl font-bold">₹{riskAmount.toLocaleString("en-IN")}</div>
            </div>
            <div>
              <div className="text-xs text-stone-400">Shares to buy</div>
              <div className="text-xl font-bold">{shares.toLocaleString("en-IN")}</div>
            </div>
            <div>
              <div className="text-xs text-stone-400">Position value</div>
              <div className="text-xl font-bold">₹{positionValue.toLocaleString("en-IN")}</div>
            </div>
            <div>
              <div className="text-xs text-stone-400">% of capital deployed</div>
              <div className="text-xl font-bold">{positionPctOfCapital.toFixed(1)}%</div>
            </div>
          </div>
        </div>

        <p className="text-xs text-stone-400 mt-6">
          This tool performs arithmetic only and does not consider margin, lot sizes,
          liquidity, brokerage, or your overall portfolio. It is not investment advice —
          see the <Link href="/disclaimer" className="underline">full disclaimer</Link>.
        </p>
      </section>

      <Footer />
    </main>
  );
}
