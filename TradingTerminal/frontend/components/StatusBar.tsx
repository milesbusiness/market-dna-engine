"use client";

import { useEffect, useState, useCallback } from "react";
import { fetchIndicesSnapshot } from "@/lib/api";

export default function StatusBar() {
  const [vix, setVix] = useState<{ ltp: number; change_pct: number } | null>(null);
  const [marketOpen, setMarketOpen] = useState<boolean | null>(null);
  const [now, setNow] = useState<string>("");

  const load = useCallback(async () => {
    try {
      const snap = await fetchIndicesSnapshot();
      if (snap.vix) setVix(snap.vix);
      setMarketOpen(snap.market_open);
    } catch {
      // status bar is non-critical chrome — a failed poll shouldn't disrupt anything else
    }
  }, []);

  useEffect(() => {
    load();
    const id = setInterval(load, 8000);
    return () => clearInterval(id);
  }, [load]);

  useEffect(() => {
    const tick = () => setNow(new Date().toLocaleTimeString("en-IN", { hour12: false, timeZone: "Asia/Kolkata" }));
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="flex items-center gap-4 px-4 py-1 border-t border-[#1f2630] bg-[#0d1117] text-[11px] text-[#7d8590]">
      <div className="flex items-center gap-1.5">
        <span
          className={`w-1.5 h-1.5 rounded-full ${
            marketOpen === true
              ? "bg-[#3fb950] animate-pulse"
              : marketOpen === false
                ? "bg-[#f85149]"
                : "bg-[#4a5568]"
          }`}
        />
        <span className="font-medium text-[#e6edf3]">
          {marketOpen === true ? "Market Open" : marketOpen === false ? "Market Closed" : "Market status —"}
        </span>
      </div>

      {vix && (
        <div className="flex items-center gap-1">
          <span>India VIX</span>
          <span className="text-[#e6edf3] font-medium tabular-nums">{vix.ltp.toFixed(2)}</span>
          <span className={vix.change_pct >= 0 ? "text-[#3fb950]" : "text-[#f85149]"}>
            ({vix.change_pct >= 0 ? "+" : ""}
            {vix.change_pct.toFixed(2)}%)
          </span>
        </div>
      )}

      <div className="ml-auto flex items-center gap-4">
        <span>NSE · {now} IST</span>
        <span className="text-[#4a5568]">Fyers API</span>
      </div>
    </div>
  );
}
