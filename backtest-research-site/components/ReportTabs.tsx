"use client";

// Tabbed report body — the Sensibull/Tradetron pattern (Payoff Graph / P&L
// Table / Greeks / Strategy Chart) mapped onto our own report shape:
// Methodology / Caveats / Year-by-Year / Chart / Costs. Only rendered for
// unlocked reports.
import { useEffect, useMemo, useState } from "react";
import type { ReportDetail } from "@/lib/data/reports";
import { EquityCurveChart, type PricePoint } from "@/components/EquityCurveChart";
import { CostSensitivity } from "@/components/CostSensitivity";

const BASE_TABS = ["Methodology", "Caveats", "Year-by-year", "Chart"] as const;

export function ReportTabs({ report }: { report: ReportDetail }) {
  const tabs = useMemo(() => {
    let t: string[] = [...BASE_TABS];
    if (report.sensitivitySweep) t = [...t, "Sensitivity"];
    if (report.tradeDistribution || report.drawdownEvents) t = [...t, "Trade/Drawdown Detail"];
    if (report.costBasis) t = [...t, "Costs"];
    return t;
  }, [report.costBasis, report.sensitivitySweep, report.tradeDistribution, report.drawdownEvents]);
  const [tab, setTab] = useState<string>(tabs[0]);
  const [niftyData, setNiftyData] = useState<PricePoint[]>([]);

  useEffect(() => {
    if (tab === "Chart" && niftyData.length === 0) {
      fetch("/nifty-daily.json")
        .then((r) => r.json())
        .then(setNiftyData)
        .catch(() => setNiftyData([]));
    }
  }, [tab, niftyData.length]);

  return (
    <div className="bg-white border border-stone-200 rounded-xl overflow-hidden">
      <div className="flex border-b border-stone-200">
        {tabs.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-5 py-3 text-sm font-medium border-b-2 transition-colors ${
              tab === t
                ? "border-stone-900 text-stone-900"
                : "border-transparent text-stone-500 hover:text-stone-700"
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      <div className="p-6">
        {tab === "Methodology" && (
          <ul className="list-disc list-inside space-y-1 text-stone-700">
            {report.methodology.map((m, i) => (
              <li key={i}>{m}</li>
            ))}
          </ul>
        )}

        {tab === "Caveats" && (
          <ul className="list-disc list-inside space-y-1 text-stone-700">
            {report.caveats.map((c, i) => (
              <li key={i}>{c}</li>
            ))}
          </ul>
        )}

        {tab === "Year-by-year" && (
          report.byYear.length > 0 ? (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-stone-500 border-b border-stone-200">
                  <th className="pb-2 font-medium">Year</th>
                  <th className="pb-2 font-medium text-right">Return</th>
                </tr>
              </thead>
              <tbody>
                {report.byYear.map((y) => (
                  <tr key={y.year} className="border-b border-stone-100">
                    <td className="py-2">{y.year}</td>
                    <td
                      className={`py-2 text-right font-medium ${
                        y.returnPct >= 0 ? "text-emerald-600" : "text-rose-600"
                      }`}
                    >
                      {y.returnPct >= 0 ? "+" : ""}
                      {y.returnPct.toFixed(1)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="text-sm text-stone-400">
              Year-by-year breakdown not yet published for this report.
            </p>
          )
        )}

        {tab === "Chart" && (
          <div>
            <p className="text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2 mb-4">
              Data pipeline preview, not this strategy&apos;s equity curve yet: NIFTY
              benchmark close price, Jan 2021–Mar 2022, pulled live from NSE&apos;s
              official bhavcopy via our own data pipeline (see /disclaimer for data
              sources). The strategy&apos;s own equity curve will replace this once
              report regeneration against the new pipeline is complete.
            </p>
            <EquityCurveChart data={niftyData} label="NIFTY" />
          </div>
        )}

        {tab === "Sensitivity" && report.sensitivitySweep && (
          <div>
            <p className="text-sm text-stone-600 mb-4">{report.sensitivitySweep.label}</p>
            <div className="flex gap-1">
              {(() => {
                const vals = report.sensitivitySweep.points.map((p) => p.netPtsPerDay);
                const min = Math.min(...vals);
                const max = Math.max(...vals);
                return report.sensitivitySweep.points.map((p) => {
                  const t = max === min ? 0.5 : (p.netPtsPerDay - min) / (max - min);
                  // Red (low) -> amber -> green (high), matching the AlgoTest
                  // heatmap convention we're deliberately copying here.
                  const bg =
                    t < 0.5
                      ? `rgba(225, 29, 72, ${0.15 + (0.5 - t) * 0.7})`
                      : `rgba(5, 150, 105, ${0.15 + (t - 0.5) * 0.7})`;
                  return (
                    <div key={p.x} className="flex-1 text-center">
                      <div
                        className={`rounded-md py-3 text-sm font-semibold text-stone-900 ${
                          p.isBase ? "ring-2 ring-stone-900" : ""
                        }`}
                        style={{ backgroundColor: bg }}
                      >
                        {p.netPtsPerDay.toFixed(1)}
                      </div>
                      <div className="text-xs text-stone-500 mt-1">
                        {p.x}
                        {p.isBase ? " (base)" : ""}
                      </div>
                    </div>
                  );
                });
              })()}
            </div>
            <p className="text-xs text-stone-400 mt-4">
              Single-parameter sweep from the original backtest run — only entry time
              varies, every other rule held fixed. Shows how sensitive the result is to
              this one choice; it is not evidence the best cell here would have been
              picked in advance.
            </p>
          </div>
        )}

        {tab === "Trade/Drawdown Detail" && (
          <div className="space-y-8">
            {report.tradeDistribution && (
              <div>
                <p className="text-sm text-stone-600 mb-3">
                  Trade-wise P&amp;L distribution ({report.tradeDistribution.totalTrades} trades,
                  per-leg)
                </p>
                <div className="flex items-end gap-1 h-32">
                  {(() => {
                    const maxCount = Math.max(
                      ...report.tradeDistribution.buckets.map((b) => b.count)
                    );
                    return report.tradeDistribution.buckets.map((b) => {
                      const isLoss = b.label.trim().startsWith("<") || b.label.startsWith("-");
                      const h = maxCount === 0 ? 0 : (b.count / maxCount) * 100;
                      return (
                        <div key={b.label} className="flex-1 flex flex-col items-center gap-1">
                          <div className="text-xs text-stone-500">{b.count || ""}</div>
                          <div
                            className={`w-full rounded-t ${isLoss ? "bg-rose-400" : "bg-emerald-500"}`}
                            style={{ height: `${h}%`, minHeight: b.count > 0 ? 4 : 0 }}
                          />
                        </div>
                      );
                    });
                  })()}
                </div>
                <div className="flex gap-1 mt-1">
                  {report.tradeDistribution.buckets.map((b) => (
                    <div key={b.label} className="flex-1 text-center text-[10px] text-stone-400">
                      {b.label}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {report.drawdownEvents && (
              <div>
                <p className="text-sm text-stone-600 mb-3">Drawdown-event breakdown</p>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
                  <div>
                    <div className="text-xs text-stone-500">Max drawdown</div>
                    <div className="text-lg font-semibold text-rose-600">
                      {"₹"}{Math.round(report.drawdownEvents.maxDepthInr).toLocaleString("en-IN")}
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-stone-500">Average drawdown</div>
                    <div className="text-lg font-semibold text-rose-600">
                      {"₹"}{Math.round(report.drawdownEvents.avgDepthInr).toLocaleString("en-IN")}
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-stone-500"># Drawdown events</div>
                    <div className="text-lg font-semibold text-stone-900">
                      {report.drawdownEvents.numEvents}
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-stone-500">Avg duration</div>
                    <div className="text-lg font-semibold text-stone-900">
                      {report.drawdownEvents.avgDurationDays.toFixed(0)} days
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-stone-500">Max duration</div>
                    <div className="text-lg font-semibold text-stone-900">
                      {report.drawdownEvents.maxDurationDays} days
                    </div>
                  </div>
                  <div>
                    <div className="text-xs text-stone-500">Max-drawdown window</div>
                    <div className="text-sm font-medium text-stone-900">
                      {report.drawdownEvents.maxEventDates}
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {tab === "Costs" && report.costBasis && (
          <CostSensitivity
            baseCagr={report.cagr ?? 0}
            roundTripCostPct={report.costBasis.roundTripCostPct}
            tradesPerYear={report.costBasis.tradesPerYear}
          />
        )}
      </div>
    </div>
  );
}
