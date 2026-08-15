"use client";

import { useEffect, useState, useCallback } from "react";
import { fetchIndicesSnapshot, IndexQuote } from "@/lib/api";

interface Props {
  onSelect?: (symbol: string) => void;
  activeSymbol?: string;
}

export default function IndexTickerBar({ onSelect, activeSymbol }: Props) {
  const [indices, setIndices] = useState<IndexQuote[]>([]);

  const load = useCallback(async () => {
    try {
      const snap = await fetchIndicesSnapshot();
      if (snap.indices) setIndices(snap.indices);
    } catch {
      // silent — ticker strip is non-critical chrome, don't disrupt the app on a failed poll
    }
  }, []);

  useEffect(() => {
    load();
    const id = setInterval(load, 8000);
    return () => clearInterval(id);
  }, [load]);

  if (indices.length === 0) return <div className="h-10 border-b border-[#1f2630] bg-[#0d1117]" />;

  return (
    <div className="flex items-stretch border-b border-[#1f2630] bg-[#0d1117] overflow-x-auto">
      {indices.map((idx) => {
        const up = idx.change >= 0;
        const isActive = idx.symbol === activeSymbol;
        return (
          <button
            key={idx.symbol}
            onClick={() => onSelect?.(idx.symbol)}
            className={`flex flex-col justify-center px-4 py-1.5 border-r border-[#1a1f27] flex-shrink-0 text-left transition-colors ${
              isActive ? "bg-[#161b22]" : "hover:bg-[#11151a]"
            }`}
          >
            <span className="text-[10px] font-medium text-[#7d8590] tracking-wide">{idx.symbol}</span>
            <span className="flex items-baseline gap-1.5">
              <span className="text-[13px] font-semibold text-[#e6edf3] tabular-nums">
                {idx.ltp.toLocaleString("en-IN", { maximumFractionDigits: 2 })}
              </span>
              <span
                className={`text-[11px] font-medium tabular-nums flex items-center gap-0.5 ${
                  up ? "text-[#3fb950]" : "text-[#f85149]"
                }`}
              >
                {up ? "▲" : "▼"}
                {Math.abs(idx.change_pct).toFixed(2)}%
              </span>
            </span>
          </button>
        );
      })}
    </div>
  );
}
