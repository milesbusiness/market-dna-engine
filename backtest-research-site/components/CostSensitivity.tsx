"use client";

// Interactive cost-sensitivity slider. IMPORTANT: this is an approximate,
// linear re-estimate (gross CAGR implied from the known trades/year and
// the cost already baked into the reported CAGR, then re-subtracted at the
// slider's cost level) — not a full re-simulation of the strategy at a new
// cost. Labeled as such. A full re-backtest would require re-running the
// actual strategy script per cost level, which needs the real trade ledger
// this placeholder catalog doesn't yet have (see report regeneration plan).
import { useState } from "react";

export function CostSensitivity({
  baseCagr,
  roundTripCostPct,
  tradesPerYear,
}: {
  baseCagr: number;
  roundTripCostPct: number;
  tradesPerYear: number;
}) {
  const [costPct, setCostPct] = useState(roundTripCostPct);

  const grossCagr = baseCagr + tradesPerYear * roundTripCostPct;
  const estimatedCagr = grossCagr - tradesPerYear * costPct;

  return (
    <div>
      <p className="text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2 mb-5">
        Approximate linear estimate, not a full re-backtest: assumes the cost impact per
        trade scales linearly with trades/year ({tradesPerYear.toFixed(1)}/yr for this
        strategy). A real re-simulation at each cost level would require the full trade
        ledger.
      </p>

      <label className="block text-sm font-medium text-stone-700 mb-2">
        Round-trip cost per trade: <span className="font-bold">{costPct.toFixed(2)}%</span>
      </label>
      <input
        type="range"
        min={0}
        max={1}
        step={0.01}
        value={costPct}
        onChange={(e) => setCostPct(Number(e.target.value))}
        className="w-full accent-stone-900 mb-6"
      />

      <div className="grid grid-cols-2 gap-4">
        <div className="bg-stone-50 rounded-lg p-4">
          <div className="text-xs text-stone-500">Reported CAGR (at {roundTripCostPct.toFixed(2)}% cost)</div>
          <div className="text-xl font-bold text-stone-900">{baseCagr.toFixed(1)}%</div>
        </div>
        <div className="bg-stone-50 rounded-lg p-4">
          <div className="text-xs text-stone-500">Estimated CAGR at {costPct.toFixed(2)}% cost</div>
          <div
            className={`text-xl font-bold ${estimatedCagr >= 0 ? "text-emerald-600" : "text-rose-600"}`}
          >
            {estimatedCagr.toFixed(1)}%
          </div>
        </div>
      </div>
    </div>
  );
}
