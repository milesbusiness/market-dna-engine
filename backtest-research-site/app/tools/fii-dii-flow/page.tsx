"use client";

// Daily FII/DII net Index Futures positioning, built from NSE's free
// participant-wise open-interest CSVs (archives.nseindia.com, no login,
// no cookies). This is DERIVATIVES open interest (contracts outstanding),
// not the cash-market buy/sell rupee figure news channels usually quote
// under "FII/DII flow" — labelled explicitly below so the two are never
// conflated. Data refreshed periodically, not live.
import { useEffect, useState } from "react";
import { Nav } from "@/components/Nav";
import { Footer } from "@/components/Footer";

type Row = {
  date: string;
  DII_net_index_fut_contracts: number;
  FII_net_index_fut_contracts: number;
  DII_daily_change_contracts: number | null;
  FII_daily_change_contracts: number | null;
};

export default function FiiDiiFlowPage() {
  const [rows, setRows] = useState<Row[]>([]);

  useEffect(() => {
    fetch("/fii-dii-flow.json")
      .then((r) => r.json())
      .then((data: Row[]) => setRows(data));
  }, []);

  const latest = rows[rows.length - 1];

  // NSE publishes once per trading day; 4+ calendar days without a new row
  // means the puller has silently stopped running, not just a long weekend.
  const daysSinceLastUpdate = latest
    ? Math.floor((Date.now() - new Date(latest.date).getTime()) / 86_400_000)
    : null;
  const isStale = daysSinceLastUpdate !== null && daysSinceLastUpdate >= 4;
  const maxAbsChange = Math.max(
    1,
    ...rows.map((r) => Math.max(Math.abs(r.FII_daily_change_contracts ?? 0), Math.abs(r.DII_daily_change_contracts ?? 0)))
  );

  return (
    <main className="min-h-screen bg-stone-50 flex flex-col">
      <Nav />

      <section className="max-w-3xl mx-auto px-6 py-10 flex-1 w-full">
        <h1 className="text-2xl font-bold text-stone-900 mb-1">FII / DII Index Futures positioning</h1>
        <p className="text-sm text-stone-500 mb-2">
          Day-over-day change in FII and DII net (Long − Short) Index Futures open interest, from
          NSE&apos;s free participant-wise OI data. Free tool, real data, updated periodically.
        </p>
        <p className="text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded px-3 py-2 mb-8">
          <strong>This is derivatives positioning, not the cash-market buy/sell figure.</strong>{" "}
          &quot;FII sold ₹X crore today&quot; headlines refer to a different dataset (NSE/NSDL cash-segment
          flows). What&apos;s shown here is the daily change in each participant&apos;s net Index Futures
          open interest — a read on who is adding to or cutting their futures position, not how much
          cash equity they bought or sold. Research/education only, not a trading signal.
        </p>

        {isStale && (
          <p className="text-xs text-red-700 bg-red-50 border border-red-200 rounded px-3 py-2 mb-4">
            <strong>Data is {daysSinceLastUpdate} days old</strong> (last updated {latest.date}). The puller
            script may have stopped running — treat the numbers below as stale, not today&apos;s positioning.
          </p>
        )}

        {latest && (
          <div className="grid grid-cols-2 gap-4 mb-8">
            <div className="border border-stone-200 rounded-lg p-4 bg-white">
              <div className="text-xs text-stone-500 mb-1">FII net Index Futures OI (latest, {latest.date})</div>
              <div className={`text-xl font-semibold ${latest.FII_net_index_fut_contracts >= 0 ? "text-emerald-600" : "text-red-600"}`}>
                {latest.FII_net_index_fut_contracts.toLocaleString()} contracts
              </div>
              <div className="text-xs text-stone-500 mt-1">
                day change: {latest.FII_daily_change_contracts?.toLocaleString() ?? "—"}
              </div>
            </div>
            <div className="border border-stone-200 rounded-lg p-4 bg-white">
              <div className="text-xs text-stone-500 mb-1">DII net Index Futures OI (latest, {latest.date})</div>
              <div className={`text-xl font-semibold ${latest.DII_net_index_fut_contracts >= 0 ? "text-emerald-600" : "text-red-600"}`}>
                {latest.DII_net_index_fut_contracts.toLocaleString()} contracts
              </div>
              <div className="text-xs text-stone-500 mt-1">
                day change: {latest.DII_daily_change_contracts?.toLocaleString() ?? "—"}
              </div>
            </div>
          </div>
        )}

        <h2 className="text-sm font-semibold text-stone-700 mb-2">Daily net Index Futures OI change (contracts)</h2>
        <div className="border border-stone-200 rounded-lg bg-white p-4 overflow-x-auto">
          <div className="flex items-end gap-1 h-40 min-w-[600px]">
            {rows.map((r) => {
              const fiiH = Math.abs(r.FII_daily_change_contracts ?? 0) / maxAbsChange * 70;
              const diiH = Math.abs(r.DII_daily_change_contracts ?? 0) / maxAbsChange * 70;
              return (
                <div key={r.date} className="flex flex-col items-center justify-end gap-0.5 flex-1" title={r.date}>
                  <div
                    className={`w-2 ${(r.FII_daily_change_contracts ?? 0) >= 0 ? "bg-emerald-500" : "bg-red-500"}`}
                    style={{ height: `${fiiH}px` }}
                  />
                  <div
                    className={`w-2 ${(r.DII_daily_change_contracts ?? 0) >= 0 ? "bg-emerald-300" : "bg-red-300"}`}
                    style={{ height: `${diiH}px` }}
                  />
                </div>
              );
            })}
          </div>
          <div className="flex gap-4 mt-3 text-xs text-stone-500">
            <span><span className="inline-block w-2 h-2 bg-emerald-500 mr-1" />FII up-day</span>
            <span><span className="inline-block w-2 h-2 bg-red-500 mr-1" />FII down-day</span>
            <span><span className="inline-block w-2 h-2 bg-emerald-300 mr-1" />DII up-day</span>
            <span><span className="inline-block w-2 h-2 bg-red-300 mr-1" />DII down-day</span>
          </div>
        </div>

        <p className="text-xs text-stone-400 mt-6">
          Source: NSE participant-wise open interest archive (archives.nseindia.com/content/nsccl), a free,
          publicly published file — no account or paid data license involved. Not investment advice.
        </p>
      </section>

      <Footer />
    </main>
  );
}
