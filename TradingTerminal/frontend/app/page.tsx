"use client";

import { useState } from "react";
import TradingChart from "@/components/TradingChart";
import Watchlist from "@/components/Watchlist";
import OptionChain from "@/components/OptionChain";
import Footprint from "@/components/Footprint";
import RetiredOrderPanel from "@/components/RetiredOrderPanel";
import IndexTickerBar from "@/components/IndexTickerBar";
import StatusBar from "@/components/StatusBar";
import { usePersistentState } from "@/lib/usePersistentState";

type View = "chart" | "options" | "footprint" | "orders";

const VIEWS: { key: View; label: string }[] = [
  { key: "chart", label: "Chart" },
  { key: "options", label: "Option Chain" },
  { key: "footprint", label: "Footprint" },
  { key: "orders", label: "Orders" },
];

function Logo() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" className="flex-shrink-0">
      <rect width="24" height="24" rx="6" fill="#2962ff" />
      <path d="M5 16.5L9.5 11L13 14L19 7" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M14.5 7H19V11.5" stroke="white" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export default function Home() {
  // Persisted (localStorage): survives both tab switches within the app AND
  // full page reloads. `view` deliberately stays plain useState — which tab
  // you're on isn't worth restoring across a reload.
  const [symbols, setSymbols] = usePersistentState<string[]>("tt.watchlist", [
    "NIFTY", "BANKNIFTY", "RELIANCE", "TCS",
  ]);
  const [active, setActive] = usePersistentState<string>("tt.activeSymbol", "NIFTY");
  const [activeIndicators, setActiveIndicators] = usePersistentState<string[]>(
    "tt.activeIndicators",
    ["ema20", "vwap"]
  );
  const [view, setView] = useState<View>("chart");

  const toggleIndicator = (key: string) => {
    setActiveIndicators((prev) => (prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key]));
  };

  const selectFromTicker = (symbol: string) => {
    setActive(symbol);
    setView("chart");
    setSymbols((prev) => (prev.includes(symbol) ? prev : [...prev, symbol]));
  };

  return (
    <div className="flex flex-col h-screen w-screen overflow-hidden bg-[#0b0e11]">
      <header className="flex items-center gap-3 px-4 h-12 border-b border-[#1f2630] bg-[#0d1117] flex-shrink-0">
        <Logo />
        <div className="flex flex-col leading-none">
          <span className="font-semibold text-[#e6edf3] text-sm tracking-tight">Trading Terminal</span>
          <span className="text-[10px] text-[#4a5568]">Fyers live market data</span>
        </div>

        <nav className="flex gap-1 ml-6">
          {VIEWS.map((v) => (
            <button
              key={v.key}
              onClick={() => setView(v.key)}
              className={`relative px-3 py-1.5 text-xs font-medium rounded-md transition-colors ${
                view === v.key ? "bg-[#1a2130] text-[#e6edf3]" : "text-[#7d8590] hover:text-[#c9d1d9] hover:bg-[#11151a]"
              }`}
            >
              {v.label}
              {view === v.key && <span className="absolute left-2 right-2 -bottom-[9px] h-[2px] bg-[#2962ff] rounded-full" />}
            </button>
          ))}
        </nav>
      </header>

      <IndexTickerBar onSelect={selectFromTicker} activeSymbol={active} />

      <div className="flex flex-1 min-h-0">
        <div className="flex-1 min-w-0">
          {view === "chart" && (
            <TradingChart symbol={active} activeIndicators={activeIndicators} onToggleIndicator={toggleIndicator} />
          )}
          {view === "options" && <OptionChain />}
          {view === "footprint" && <Footprint symbol={active} />}
          {view === "orders" && <RetiredOrderPanel symbol={active} />}
        </div>
        <Watchlist
          symbols={symbols}
          activeSymbol={active}
          onSelect={setActive}
          onAdd={(s) => setSymbols((prev) => [...prev, s])}
          onRemove={(s) =>
            setSymbols((prev) => {
              const next = prev.filter((x) => x !== s);
              if (active === s && next.length) setActive(next[0]);
              return next;
            })
          }
        />
      </div>

      <StatusBar />
    </div>
  );
}
