"use client";

import { useEffect, useState, useCallback } from "react";
import { fetchOptionChain, OptionChain as OptionChainData } from "@/lib/api";

const UNDERLYINGS = ["NIFTY", "BANKNIFTY", "FINNIFTY"];

function fmtOi(v: number | null | undefined) {
  if (v == null) return "—";
  if (Math.abs(v) >= 1e7) return (v / 1e7).toFixed(2) + "Cr";
  if (Math.abs(v) >= 1e5) return (v / 1e5).toFixed(2) + "L";
  if (Math.abs(v) >= 1e3) return (v / 1e3).toFixed(1) + "K";
  return String(v);
}

export default function OptionChain() {
  const [underlying, setUnderlying] = useState("NIFTY");
  const [expiry, setExpiry] = useState("");
  const [data, setData] = useState<OptionChainData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const d = await fetchOptionChain(underlying, expiry, 20, 15);
      setData(d);
    } catch (e: any) {
      setError(e.message ?? String(e));
    } finally {
      setLoading(false);
    }
  }, [underlying, expiry]);

  useEffect(() => {
    load();
    const id = setInterval(load, 5000); // periodic refresh; live tick-driven push is a later phase
    return () => clearInterval(id);
  }, [load]);

  useEffect(() => {
    setExpiry(""); // reset to nearest expiry whenever underlying changes
  }, [underlying]);

  const maxOi = data ? Math.max(...data.rows.flatMap((r) => [r.ce?.oi ?? 0, r.pe?.oi ?? 0]), 1) : 1;

  return (
    <div className="flex flex-col h-full w-full text-[13px]">
      <div className="flex items-center gap-3 px-4 py-2 border-b border-[#1f2630] bg-[#11151a] flex-wrap">
        <div className="flex gap-1">
          {UNDERLYINGS.map((u) => (
            <button
              key={u}
              onClick={() => setUnderlying(u)}
              className={`px-2 py-1 rounded text-xs ${
                underlying === u ? "bg-[#2962ff] text-white" : "bg-[#1a1f27] text-[#8b98a5] hover:bg-[#232a35]"
              }`}
            >
              {u}
            </button>
          ))}
        </div>

        {data && (
          <select
            value={expiry}
            onChange={(e) => setExpiry(e.target.value)}
            className="bg-[#0b0e11] border border-[#1f2630] rounded px-2 py-1 text-xs outline-none"
          >
            <option value="">Nearest expiry</option>
            {data.expiries.map((e) => (
              <option key={e.expiry} value={e.expiry}>
                {e.date} ({e.expiry_flag})
              </option>
            ))}
          </select>
        )}

        {data && (
          <div className="flex gap-4 ml-auto text-xs text-[#8b98a5]">
            <span>
              Spot <span className="text-white tabular-nums">{data.spot?.toFixed(2)}</span>
            </span>
            <span>
              ATM <span className="text-white tabular-nums">{data.atm}</span>
            </span>
            <span>
              PCR{" "}
              <span className={`tabular-nums ${data.pcr && data.pcr > 1 ? "text-[#26a69a]" : "text-[#ef5350]"}`}>
                {data.pcr ?? "—"}
              </span>
            </span>
            <span>
              Max Pain <span className="text-white tabular-nums">{data.max_pain ?? "—"}</span>
            </span>
            <span>
              VIX <span className="text-white tabular-nums">{data.india_vix ?? "—"}</span>
            </span>
          </div>
        )}
        {loading && <span className="text-xs text-[#4a5568]">refreshing…</span>}
      </div>

      {error && <div className="p-4 text-[#ef5350] text-sm">{error}</div>}

      <div className="flex-1 overflow-y-auto">
        <table className="w-full border-collapse tabular-nums">
          <thead className="sticky top-0 bg-[#11151a] text-[#8b98a5] text-xs">
            <tr className="border-b border-[#1f2630]">
              <th colSpan={5} className="py-1 text-[#26a69a] font-medium">CALLS</th>
              <th className="py-1">STRIKE</th>
              <th colSpan={5} className="py-1 text-[#ef5350] font-medium">PUTS</th>
            </tr>
            <tr className="border-b border-[#1f2630] text-[10px]">
              <th className="px-2 py-1 font-normal">IV</th>
              <th className="px-2 py-1 font-normal">OI</th>
              <th className="px-2 py-1 font-normal">Delta</th>
              <th className="px-2 py-1 font-normal">Vol</th>
              <th className="px-2 py-1 font-normal">LTP</th>
              <th className="px-2 py-1 font-normal"></th>
              <th className="px-2 py-1 font-normal">LTP</th>
              <th className="px-2 py-1 font-normal">Vol</th>
              <th className="px-2 py-1 font-normal">Delta</th>
              <th className="px-2 py-1 font-normal">OI</th>
              <th className="px-2 py-1 font-normal">IV</th>
            </tr>
          </thead>
          <tbody>
            {data?.rows.map((row) => {
              const isAtm = row.strike === data.atm;
              const ceOiPct = ((row.ce?.oi ?? 0) / maxOi) * 100;
              const peOiPct = ((row.pe?.oi ?? 0) / maxOi) * 100;
              return (
                <tr
                  key={row.strike}
                  className={`border-b border-[#161b22] ${isAtm ? "bg-[#1a2130]" : "hover:bg-[#12161c]"}`}
                >
                  <td className="px-2 py-1 text-center text-[#8b98a5]">{row.ce?.greeks?.iv ?? "—"}</td>
                  <td className="px-2 py-1 relative">
                    <div
                      className="absolute inset-y-0 right-0 bg-[#26a69a22]"
                      style={{ width: `${ceOiPct}%` }}
                    />
                    <span className="relative">{fmtOi(row.ce?.oi)}</span>
                  </td>
                  <td className="px-2 py-1 text-center text-[#8b98a5]">{row.ce?.greeks?.delta ?? "—"}</td>
                  <td className="px-2 py-1 text-center text-[#8b98a5]">{fmtOi(row.ce?.volume)}</td>
                  <td className="px-2 py-1 text-right text-[#26a69a] font-medium">{row.ce?.ltp ?? "—"}</td>
                  <td
                    className={`px-2 py-1 text-center font-semibold ${
                      isAtm ? "text-white" : "text-[#6ec1ff]"
                    }`}
                  >
                    {row.strike}
                  </td>
                  <td className="px-2 py-1 text-left text-[#ef5350] font-medium">{row.pe?.ltp ?? "—"}</td>
                  <td className="px-2 py-1 text-center text-[#8b98a5]">{fmtOi(row.pe?.volume)}</td>
                  <td className="px-2 py-1 text-center text-[#8b98a5]">{row.pe?.greeks?.delta ?? "—"}</td>
                  <td className="px-2 py-1 relative">
                    <div
                      className="absolute inset-y-0 left-0 bg-[#ef535022]"
                      style={{ width: `${peOiPct}%` }}
                    />
                    <span className="relative">{fmtOi(row.pe?.oi)}</span>
                  </td>
                  <td className="px-2 py-1 text-center text-[#8b98a5]">{row.pe?.greeks?.iv ?? "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
