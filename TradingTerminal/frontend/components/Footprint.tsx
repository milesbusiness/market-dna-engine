"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import { fetchFootprintLive, FootprintBar } from "@/lib/api";
import { formatISTTime } from "@/lib/istTime";

const MAX_VISIBLE_BARS = 40; // keep the strip scrollable in one view instead of 150+ columns

interface Props {
  symbol: string;
}

function fmtVol(v: number) {
  if (v >= 1e7) return (v / 1e7).toFixed(2) + "Cr";
  if (v >= 1e5) return (v / 1e5).toFixed(2) + "L";
  if (v >= 1e3) return (v / 1e3).toFixed(1) + "K";
  return v.toFixed(0);
}

export default function Footprint({ symbol }: Props) {
  const [bars, setBars] = useState<FootprintBar[]>([]);
  const [source, setSource] = useState<"live" | "demo_approximated" | "mixed">("live");
  const [note, setNote] = useState<string | undefined>();
  const [loading, setLoading] = useState(true);
  const [stuckToLatest, setStuckToLatest] = useState(true);
  const scrollRef = useRef<HTMLDivElement>(null);
  const stuckRef = useRef(true); // mirrors stuckToLatest for the scroll-effect closure

  // The backend now handles the live/demo split itself — /api/footprint/live
  // backfills the portion of today's session before the live engine's
  // earliest captured bar (e.g. right after a backend restart) with
  // approximated data, so this just consumes whatever it returns.
  const load = useCallback(async () => {
    setLoading(true);
    const resp = await fetchFootprintLive(symbol, MAX_VISIBLE_BARS);
    setBars((resp.bars ?? []).slice(-MAX_VISIBLE_BARS));
    setSource(resp.source);
    setNote(resp.note);
    setLoading(false);
  }, [symbol]);

  useEffect(() => {
    load();
    const id = setInterval(load, 5000);
    return () => clearInterval(id);
  }, [load]);

  // Bars render oldest-to-newest left-to-right, refreshing every 5s. On
  // first load we snap to the latest bar (else you'd land on the oldest,
  // least-relevant data). But forcing that snap on EVERY poll fights anyone
  // who scrolled left to study an earlier bar — the chart would yank itself
  // back to the right mid-analysis. So: only auto-follow while the user is
  // already at (or near) the right edge; once they scroll away, stop
  // following until they either scroll back themselves or hit "Jump to latest".
  useEffect(() => {
    if (scrollRef.current && stuckRef.current) {
      scrollRef.current.scrollLeft = scrollRef.current.scrollWidth;
    }
  }, [bars]);

  const EDGE_THRESHOLD = 60; // px
  const handleScroll = () => {
    const el = scrollRef.current;
    if (!el) return;
    const atEdge = el.scrollWidth - el.scrollLeft - el.clientWidth < EDGE_THRESHOLD;
    stuckRef.current = atEdge;
    setStuckToLatest(atEdge);
  };

  const jumpToLatest = () => {
    if (scrollRef.current) {
      scrollRef.current.scrollLeft = scrollRef.current.scrollWidth;
    }
    stuckRef.current = true;
    setStuckToLatest(true);
  };

  const maxLevelVol = Math.max(
    1,
    ...bars.flatMap((b) => b.levels.map((l) => l.buy + l.sell))
  );

  return (
    <div className="flex flex-col h-full w-full text-[12px]">
      <div className="flex items-center gap-3 px-4 py-2 border-b border-[#1f2630] bg-[#11151a]">
        <span className="text-white font-medium">{symbol} Footprint</span>
        <span
          className={`px-2 py-0.5 rounded text-[10px] font-medium ${
            source === "live"
              ? "bg-[#26a69a33] text-[#26a69a]"
              : source === "mixed"
                ? "bg-[#6ec1ff33] text-[#6ec1ff]"
                : "bg-[#f5a62333] text-[#f5a623]"
          }`}
        >
          {source === "live" ? "LIVE (tick-classified)" : source === "mixed" ? "LIVE + BACKFILLED" : "DEMO (approximated from OHLCV)"}
        </span>
        {note && <span className="text-[#8b98a5] text-xs">{note}</span>}
        {!stuckToLatest && (
          <button
            onClick={jumpToLatest}
            className="px-2 py-0.5 rounded text-[11px] bg-[#2962ff] text-white hover:bg-[#1e50e0]"
          >
            Jump to latest →
          </button>
        )}
        {loading && <span className="text-xs text-[#4a5568] ml-auto">refreshing…</span>}
      </div>

      {source === "demo_approximated" && (
        <div className="px-4 py-1.5 bg-[#f5a62311] border-b border-[#1f2630] text-[#f5a623] text-xs">
          Not real trade-side data — Indian broker feeds don't expose that (see Known Constraints). This
          approximates buy/sell split from candle shape purely to demonstrate the footprint UI. Real
          tick-rule classification (bid/ask-based) activates automatically once the market is live.
        </div>
      )}
      {source === "mixed" && (
        <div className="px-4 py-1.5 bg-[#6ec1ff11] border-b border-[#1f2630] text-[#6ec1ff] text-xs">
          Bars marked <span className="italic">≈</span> are approximated (from before this session's live
          tracking started, e.g. after a restart) — the rest are real tick-classified data.
        </div>
      )}

      <div ref={scrollRef} onScroll={handleScroll} className="flex-1 overflow-x-auto overflow-y-hidden bg-[#0b0e11]">
        <div className="flex h-full gap-3 p-3">
          {bars.map((bar) => (
            <div
              key={bar.time}
              className="flex flex-col w-[168px] flex-shrink-0 bg-[#11151a] rounded-md border border-[#1f2630] overflow-hidden"
            >
              <div className="px-3 py-2 border-b border-[#1f2630] text-center bg-[#161b22]">
                <div className="text-[#8b98a5] text-[11px]">
                  {formatISTTime(bar.time)}
                  {bar.source === "demo_approximated" && <span className="text-[#6ec1ff] ml-1">≈</span>}
                </div>
                <div
                  className={`font-semibold tabular-nums text-sm mt-0.5 ${
                    bar.delta >= 0 ? "text-[#26a69a]" : "text-[#ef5350]"
                  }`}
                >
                  Δ {bar.delta >= 0 ? "+" : ""}
                  {fmtVol(bar.delta)}
                </div>
              </div>
              <div className="flex-1 overflow-y-auto">
                {bar.levels.map((lvl) => {
                  const buyPct = (lvl.buy / maxLevelVol) * 100;
                  const sellPct = (lvl.sell / maxLevelVol) * 100;
                  return (
                    <div
                      key={lvl.price}
                      className="flex items-stretch text-[11px] border-b border-[#161b22] last:border-b-0"
                    >
                      <div className="w-14 relative text-right pr-2 py-1.5 flex items-center justify-end">
                        <div className="absolute inset-y-0 right-0 bg-[#ef535030]" style={{ width: `${sellPct}%` }} />
                        <span className="relative text-[#ef5350] tabular-nums">{fmtVol(lvl.sell)}</span>
                      </div>
                      <div className="w-16 text-center text-[#6ec1ff] font-medium tabular-nums py-1.5 border-x border-[#1f2630] flex items-center justify-center">
                        {lvl.price}
                      </div>
                      <div className="w-14 relative pl-2 py-1.5 flex items-center">
                        <div className="absolute inset-y-0 left-0 bg-[#26a69a30]" style={{ width: `${buyPct}%` }} />
                        <span className="relative text-[#26a69a] tabular-nums">{fmtVol(lvl.buy)}</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
