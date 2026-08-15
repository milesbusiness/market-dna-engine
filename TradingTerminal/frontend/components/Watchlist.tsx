"use client";

import { useState, useEffect, useRef } from "react";
import { searchSymbols, SymbolResult } from "@/lib/api";

interface Props {
  symbols: string[];
  activeSymbol: string;
  onSelect: (s: string) => void;
  onAdd: (s: string) => void;
  onRemove: (s: string) => void;
}

export default function Watchlist({ symbols, activeSymbol, onSelect, onAdd, onRemove }: Props) {
  const [input, setInput] = useState("");
  const [results, setResults] = useState<SymbolResult[]>([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [highlight, setHighlight] = useState(0);
  const rootRef = useRef<HTMLDivElement>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  useEffect(() => {
    if (debounceRef.current) clearTimeout(debounceRef.current);
    if (!input.trim()) {
      setResults([]);
      return;
    }
    setLoading(true);
    debounceRef.current = setTimeout(async () => {
      try {
        const r = await searchSymbols(input, 20);
        setResults(r);
        setHighlight(0);
        setOpen(true);
      } catch {
        setResults([]);
      } finally {
        setLoading(false);
      }
    }, 200); // debounce to avoid a request per keystroke against the master file
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, [input]);

  const pick = (s: SymbolResult) => {
    if (!symbols.includes(s.symbol)) onAdd(s.symbol);
    setInput("");
    setResults([]);
    setOpen(false);
  };

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (!open || results.length === 0) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setHighlight((h) => Math.min(h + 1, results.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setHighlight((h) => Math.max(h - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      pick(results[highlight]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  };

  return (
    <div className="w-64 border-l border-[#1f2630] bg-[#11151a] flex flex-col">
      <div className="p-2 border-b border-[#1f2630] relative" ref={rootRef}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKeyDown}
          onFocus={() => results.length > 0 && setOpen(true)}
          placeholder="Search symbols (e.g. TCS, NIFTY)"
          className="w-full bg-[#0b0e11] border border-[#1f2630] rounded px-2 py-1 text-sm outline-none focus:border-[#2962ff]"
        />
        {loading && <div className="absolute right-4 top-4 text-[10px] text-[#4a5568]">…</div>}

        {open && results.length > 0 && (
          <div className="absolute left-2 right-2 z-20 mt-1 max-h-72 overflow-y-auto bg-[#0b0e11] border border-[#1f2630] rounded shadow-xl">
            {results.map((r, i) => (
              <div
                key={r.symbol}
                onMouseDown={() => pick(r)}
                onMouseEnter={() => setHighlight(i)}
                className={`flex items-center justify-between px-2 py-1.5 text-xs cursor-pointer ${
                  i === highlight ? "bg-[#1a2130]" : ""
                } ${symbols.includes(r.symbol) ? "opacity-40" : ""}`}
              >
                <span className="text-white">{r.symbol}</span>
                <span className="text-[#4a5568] text-[10px]">{r.type}</span>
              </div>
            ))}
          </div>
        )}
      </div>
      <div className="flex-1 overflow-y-auto">
        {symbols.map((s) => (
          <div
            key={s}
            onClick={() => onSelect(s)}
            className={`flex items-center justify-between px-3 py-2 text-sm cursor-pointer border-b border-[#161b22] ${
              s === activeSymbol ? "bg-[#1a2130] text-white" : "text-[#8b98a5] hover:bg-[#161b22]"
            }`}
          >
            <span>{s}</span>
            <button
              onClick={(e) => {
                e.stopPropagation();
                onRemove(s);
              }}
              className="text-[#4a5568] hover:text-[#ef5350] px-1"
            >
              ×
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
