"use client";

import { useState, useMemo, useRef, useEffect } from "react";
import { INDICATOR_DEFS } from "@/lib/indicatorDefs";

interface Props {
  active: string[];
  onToggle: (key: string) => void;
}

export default function IndicatorPicker({ active, onToggle }: Props) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  const grouped = useMemo(() => {
    const q = query.trim().toLowerCase();
    const filtered = q
      ? INDICATOR_DEFS.filter((d) => d.label.toLowerCase().includes(q) || d.key.toLowerCase().includes(q))
      : INDICATOR_DEFS;
    const byCategory: Record<string, typeof INDICATOR_DEFS> = {};
    for (const d of filtered) {
      (byCategory[d.category] ??= []).push(d);
    }
    return byCategory;
  }, [query]);

  return (
    <div className="relative" ref={rootRef}>
      <button
        onClick={() => setOpen((v) => !v)}
        className="px-2 py-1 rounded text-xs bg-[#1a1f27] text-[#8b98a5] hover:bg-[#232a35] border border-[#1f2630]"
      >
        Indicators {active.length > 0 && `(${active.length})`}
      </button>

      {open && (
        <div className="absolute z-20 mt-1 w-72 max-h-96 overflow-y-auto bg-[#11151a] border border-[#1f2630] rounded shadow-xl">
          <div className="p-2 sticky top-0 bg-[#11151a] border-b border-[#1f2630]">
            <input
              autoFocus
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search indicators…"
              className="w-full bg-[#0b0e11] border border-[#1f2630] rounded px-2 py-1 text-xs outline-none focus:border-[#2962ff]"
            />
          </div>
          {Object.keys(grouped).length === 0 && (
            <div className="p-3 text-xs text-[#4a5568]">No indicators match &quot;{query}&quot;</div>
          )}
          {Object.entries(grouped).map(([category, defs]) => (
            <div key={category}>
              <div className="px-3 pt-2 pb-1 text-[10px] uppercase tracking-wide text-[#4a5568]">{category}</div>
              {defs.map((d) => {
                const isActive = active.includes(d.key);
                return (
                  <label
                    key={d.key}
                    className="flex items-center gap-2 px-3 py-1.5 text-xs cursor-pointer hover:bg-[#161b22]"
                  >
                    <input
                      type="checkbox"
                      checked={isActive}
                      onChange={() => onToggle(d.key)}
                      className="accent-[#2962ff]"
                    />
                    <span className="w-2 h-2 rounded-full flex-shrink-0" style={{ backgroundColor: d.color }} />
                    <span className={isActive ? "text-white" : "text-[#8b98a5]"}>{d.label}</span>
                  </label>
                );
              })}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
