"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import {
  createChart,
  IChartApi,
  ISeriesApi,
  CandlestickSeries,
  HistogramSeries,
  LineSeries,
  ColorType,
  UTCTimestamp,
  LineType,
  createSeriesMarkers,
  ISeriesMarkersPluginApi,
} from "lightweight-charts";
import { API_BASE, WS_BASE, Candle, fetchHistory, fetchIndicator, fetchFootprintLive, FootprintBar } from "@/lib/api";
import { logError } from "@/lib/logger";
import { INDICATOR_DEFS, IndicatorDef } from "@/lib/indicatorDefs";
import IndicatorPicker from "@/components/IndicatorPicker";
import { FootprintSeries, FootprintData } from "@/lib/footprintSeries";
import { istTickMarkFormatter, istCrosshairTimeFormatter } from "@/lib/istTime";

const RESOLUTIONS = [
  { label: "1m", value: "1" },
  { label: "5m", value: "5" },
  { label: "15m", value: "15" },
  { label: "1H", value: "60" },
  { label: "1D", value: "D" },
];

const RESOLUTION_SECONDS: Record<string, number> = {
  "1": 60, "3": 180, "5": 300, "15": 900, "30": 1800,
  "60": 3600, "120": 7200, "240": 14400, "D": 86400,
};

const OSCILLATOR_PANE = 2; // pane 1 is reserved for cumulative delta

// The live footprint engine always buckets ticks at a fixed 60s, independent
// of chart resolution — so to draw footprint at 5m/15m/etc, every 60s bucket
// whose time falls within a candle's [start, start+resolution) window must
// be aggregated (summed per price level) into that candle. At 1m resolution
// this degenerates to a 1:1 match; the demo/approximated source already
// produces one bar per candle, so it also passes through unchanged.
function mergeFootprintIntoCandles(
  candles: Candle[],
  footprintBars: FootprintBar[],
  resolutionSeconds: number
): FootprintData[] {
  const sorted = [...footprintBars].sort((a, b) => a.time - b.time);
  let idx = 0;
  return candles.map((c) => {
    const start = c.time;
    const end = c.time + resolutionSeconds;
    const levelMap = new Map<number, { buy: number; sell: number }>();
    while (idx < sorted.length && sorted[idx].time < start) idx++;
    let j = idx;
    while (j < sorted.length && sorted[j].time < end) {
      for (const lvl of sorted[j].levels) {
        const entry = levelMap.get(lvl.price) ?? { buy: 0, sell: 0 };
        entry.buy += lvl.buy;
        entry.sell += lvl.sell;
        levelMap.set(lvl.price, entry);
      }
      j++;
    }
    return {
      time: c.time as UTCTimestamp,
      open: c.open, high: c.high, low: c.low, close: c.close,
      levels: Array.from(levelMap.entries()).map(([price, v]) => ({ price, buy: v.buy, sell: v.sell })),
    };
  });
}

interface Props {
  symbol: string;
  // Lifted to the page level (not local state here) so selections survive
  // switching to Option Chain/Footprint and back — TradingChart fully
  // unmounts on tab switch (page.tsx renders it conditionally), which was
  // wiping any state kept internally.
  activeIndicators: string[];
  onToggleIndicator: (key: string) => void;
}

export default function TradingChart({ symbol, activeIndicators, onToggleIndicator }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleSeriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volumeSeriesRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const footprintSeriesRef = useRef<ISeriesApi<"Custom"> | null>(null);
  // Each indicator key can own multiple line series (e.g. CPR = pivot+tc+bc)
  // plus at most one marker plugin instance (FVG).
  const overlaySeriesRef = useRef<Record<string, ISeriesApi<"Line">[]>>({});
  const markerPluginRef = useRef<ISeriesMarkersPluginApi<UTCTimestamp> | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const lastCandleRef = useRef<Candle | null>(null);
  const candlesRef = useRef<Candle[]>([]); // full candle list, needed to re-merge footprint on each poll
  // Per-candle footprint cell state for real per-tick updates: candleTime ->
  // ("60sBucketTime:price" -> {price,buy,sell}). Keeping cells keyed by their
  // source 60s bucket (not just price) lets each WS message overwrite its own
  // cell idempotently — re-summing by price per candle is then just a fold
  // over whatever cells belong to that candle's time window.
  const footprintCellsRef = useRef<Map<number, Map<string, { price: number; buy: number; sell: number }>>>(new Map());
  const footprintModeRef = useRef(false);
  const resolutionRef = useRef("5");
  // Monotonic request generation: any async work checks this before applying
  // results, so a slow/older loadData() call can never clobber a newer one's
  // output (this was the root cause of "toggled indicator off but it stayed
  // on screen" — two overlapping fetches resolving out of order).
  const requestGenRef = useRef(0);

  const [resolution, setResolution] = useState("5");
  const [loading, setLoading] = useState(true);
  const [ltp, setLtp] = useState<number | null>(null);
  const [connStatus, setConnStatus] = useState<"connecting" | "live" | "down">("connecting");
  const [footprintMode, setFootprintMode] = useState(false);

  // ── init chart once ──────────────────────────────────────────────
  useEffect(() => {
    if (!containerRef.current) return;

    // Seed real dimensions at creation time instead of letting the chart
    // default to 300x150 and fix it up later — a post-creation resize() is
    // one more thing that can race or silently no-op (see notes below).
    const initialBox = containerRef.current.getBoundingClientRect();

    const chart = createChart(containerRef.current, {
      width: initialBox.width > 0 ? Math.round(initialBox.width) : undefined,
      height: initialBox.height > 0 ? Math.round(initialBox.height) : undefined,
      layout: {
        background: { type: ColorType.Solid, color: "#0b0e11" },
        textColor: "#8b98a5",
        fontSize: 12,
      },
      grid: {
        vertLines: { color: "#161b22" },
        horzLines: { color: "#161b22" },
      },
      crosshair: { mode: 0 },
      rightPriceScale: { borderColor: "#1f2630" },
      // Axis tick labels AND the crosshair/tooltip time both pinned to IST —
      // without this, lightweight-charts formats using the BROWSER's local
      // timezone by default, which only looks correct by coincidence when
      // the machine happens to already be set to IST. This is an
      // Indian-market terminal; every timestamp must read as NSE market
      // time regardless of what timezone the viewing machine is set to.
      timeScale: {
        borderColor: "#1f2630",
        timeVisible: true,
        secondsVisible: false,
        tickMarkFormatter: istTickMarkFormatter,
      },
      localization: {
        timeFormatter: istCrosshairTimeFormatter,
      },
      // Deliberately NOT autoSize: true — it silently ignores any manual
      // chart.resize() call (logs a warning, does nothing) and depends
      // entirely on its own internal ResizeObserver, which was found to
      // never fire in some embedding contexts, leaving the canvas stuck at
      // its 300x150 default with nothing drawn. We drive sizing ourselves
      // below instead, which is both more robust and debuggable.
    });

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: "#26a69a",
      downColor: "#ef5350",
      borderVisible: false,
      wickUpColor: "#26a69a",
      wickDownColor: "#ef5350",
    });

    const volumeSeries = chart.addSeries(HistogramSeries, {
      priceFormat: { type: "volume" },
      priceScaleId: "vol",
      color: "#2a3441",
    });
    chart.priceScale("vol").applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });

    const footprintSeries = chart.addCustomSeries(new FootprintSeries(), { visible: false });

    chartRef.current = chart;
    candleSeriesRef.current = candleSeries;
    volumeSeriesRef.current = volumeSeries;
    footprintSeriesRef.current = footprintSeries;

    // Keep the chart sized correctly as layout changes later. Three
    // independent triggers, deliberately redundant: a backgrounded tab can
    // suspend ResizeObserver/rAF entirely (confirmed during development —
    // the chart mounted with a correct container size but the canvas never
    // got resized because the tab wasn't compositing frames), so a plain
    // window resize listener and a visibility-change re-check give this a
    // real chance of self-healing once the tab actually becomes visible,
    // instead of staying stuck at the library's 300x150 default forever.
    const applySize = () => {
      if (!containerRef.current || !chartRef.current) return;
      const { width, height } = containerRef.current.getBoundingClientRect();
      if (width > 0 && height > 0) {
        chartRef.current.resize(Math.round(width), Math.round(height));
      }
    };
    const ro = new ResizeObserver(applySize);
    ro.observe(containerRef.current);
    window.addEventListener("resize", applySize);
    document.addEventListener("visibilitychange", applySize);

    return () => {
      ro.disconnect();
      window.removeEventListener("resize", applySize);
      document.removeEventListener("visibilitychange", applySize);
      chart.remove();
      chartRef.current = null;
    };
  }, []);

  // Rebuilds footprintCellsRef (candleTime -> "bucket:price" -> cell) from a
  // full footprint bar list — this is the source of truth the per-tick WS
  // updates below incrementally patch. Also pushes the merged result to the
  // chart immediately.
  const rebuildFootprintCells = useCallback((bars: FootprintBar[], resSeconds: number) => {
    footprintCellsRef.current = new Map();
    for (const bar of bars) {
      const candleTime = Math.floor(bar.time / resSeconds) * resSeconds;
      let inner = footprintCellsRef.current.get(candleTime);
      if (!inner) {
        inner = new Map();
        footprintCellsRef.current.set(candleTime, inner);
      }
      for (const lvl of bar.levels) {
        inner.set(`${bar.time}:${lvl.price}`, { price: lvl.price, buy: lvl.buy, sell: lvl.sell });
      }
    }
  }, []);

  // Recomputes ONE candle's FootprintData by summing whatever cells belong to
  // it (across however many 60s buckets fall inside that candle's window),
  // then pushes just that one bar via .update() — no full setData(), no
  // refetch. This is what makes footprint mode react per-tick instead of
  // waiting for the next poll.
  const pushCandleFootprint = useCallback((candleTime: number) => {
    if (!footprintSeriesRef.current) return;
    const candle = candlesRef.current.find((c) => c.time === candleTime);
    if (!candle) return;
    const inner = footprintCellsRef.current.get(candleTime);
    const byPrice = new Map<number, { buy: number; sell: number }>();
    if (inner) {
      for (const cell of inner.values()) {
        const entry = byPrice.get(cell.price) ?? { buy: 0, sell: 0 };
        entry.buy += cell.buy;
        entry.sell += cell.sell;
        byPrice.set(cell.price, entry);
      }
    }
    footprintSeriesRef.current.update({
      time: candle.time as UTCTimestamp,
      open: candle.open, high: candle.high, low: candle.low, close: candle.close,
      levels: Array.from(byPrice.entries()).map(([price, v]) => ({ price, buy: v.buy, sell: v.sell })),
    });
  }, []);

  // Full re-fetch + rebuild — used at toggle-time and as a periodic
  // reconciliation safety net (in case a WS message was ever dropped). Real
  // responsiveness comes from the per-tick WS path below; this just keeps
  // things honest in the background.
  const refreshFootprintOverlay = useCallback(
    async (myGen: number) => {
      if (!footprintSeriesRef.current || candlesRef.current.length === 0) return;
      // Backend now handles the live/demo split itself (backfills the gap
      // before the live engine's earliest bar with approximated data), so
      // this is a single call regardless of how much live history exists.
      const resp = await fetchFootprintLive(symbol, 1000);
      if (myGen !== requestGenRef.current) return;
      const bars = resp.bars ?? [];
      const resSeconds = RESOLUTION_SECONDS[resolution] ?? 300;
      rebuildFootprintCells(bars, resSeconds);
      const merged = mergeFootprintIntoCandles(candlesRef.current, bars, resSeconds);
      footprintSeriesRef.current.setData(merged);
    },
    [symbol, resolution, rebuildFootprintCells]
  );

  // Keep refs in sync so the long-lived WS effect (keyed only on `symbol`)
  // can read the CURRENT footprintMode/resolution without needing to
  // reconnect the socket every time either changes.
  useEffect(() => {
    footprintModeRef.current = footprintMode;
  }, [footprintMode]);
  useEffect(() => {
    resolutionRef.current = resolution;
  }, [resolution]);

  // Reconciliation poll — slow, since per-tick WS updates now handle the
  // real-time path; this just guards against a dropped WS message drifting
  // the display out of sync with the backend's authoritative engine state.
  useEffect(() => {
    if (!footprintMode) return;
    const id = setInterval(() => refreshFootprintOverlay(requestGenRef.current), 20000);
    return () => clearInterval(id);
  }, [footprintMode, refreshFootprintOverlay]);

  // ── load history + indicators whenever symbol/resolution changes ──
  const loadData = useCallback(async () => {
    if (!candleSeriesRef.current || !volumeSeriesRef.current) return;
    const myGen = ++requestGenRef.current;
    setLoading(true);
    try {
      const days = resolution === "D" ? 365 * 3 : resolution === "60" ? 100 : 20;
      const candles = await fetchHistory(symbol, resolution, days);
      if (myGen !== requestGenRef.current) return; // a newer call superseded this one

      const formatted = candles.map((c) => ({
        time: c.time as UTCTimestamp,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      }));
      candleSeriesRef.current.setData(formatted);
      volumeSeriesRef.current.setData(
        candles.map((c) => ({
          time: c.time as UTCTimestamp,
          value: c.volume,
          color: c.close >= c.open ? "#26a69a55" : "#ef535055",
        }))
      );
      lastCandleRef.current = candles[candles.length - 1] ?? null;
      candlesRef.current = candles;
      if (lastCandleRef.current) setLtp(lastCandleRef.current.close);

      candleSeriesRef.current.applyOptions({ visible: !footprintMode });
      footprintSeriesRef.current?.applyOptions({ visible: footprintMode });
      if (footprintMode) {
        await refreshFootprintOverlay(myGen);
      }

      chartRef.current?.timeScale().fitContent();

      // overlays
      for (const key of Object.keys(overlaySeriesRef.current)) {
        for (const s of overlaySeriesRef.current[key]) chartRef.current?.removeSeries(s);
        delete overlaySeriesRef.current[key];
      }
      markerPluginRef.current?.setMarkers([]);
      for (const ind of activeIndicators) {
        await addOverlay(ind, days, myGen);
        if (myGen !== requestGenRef.current) return; // toggled again mid-flight; abandon the rest
      }
    } catch (e) {
      logError("loadData failed", { symbol, resolution, error: String(e) });
    } finally {
      if (myGen === requestGenRef.current) setLoading(false);
    }
  }, [symbol, resolution, activeIndicators, footprintMode, refreshFootprintOverlay]);

  // overlay-step-multi (CPR/Pivot): backend returns ONE array of rows, each
  // row carrying multiple named fields sharing a single "time" (one snapshot
  // per day that should hold flat until the next one, not interpolate).
  const addRowMultiLine = (
    key: string,
    data: any[],
    fields: { field: string; color: string; title: string; width?: 1 | 2 | 3 }[]
  ) => {
    if (!chartRef.current) return;
    const series: ISeriesApi<"Line">[] = [];
    for (const f of fields) {
      const s = chartRef.current.addSeries(LineSeries, {
        color: f.color, lineWidth: f.width ?? 1, lineType: LineType.WithSteps,
        title: f.title, lastValueVisible: false, priceLineVisible: false,
      });
      s.setData(data.map((d) => ({ time: d.time as UTCTimestamp, value: d[f.field] })));
      series.push(s);
    }
    overlaySeriesRef.current[key] = series;
  };

  // overlay-multi / oscillator-multi (Bollinger, MACD, ADX, ...): backend
  // returns a DICT of separate {time,value}[] arrays, one per field — each
  // field is its own independent time series, unlike the CPR/Pivot shape.
  const addDictMultiLine = (
    key: string,
    data: Record<string, { time: number; value: number }[]>,
    fields: { field: string; color: string; title: string; width?: 1 | 2 | 3 }[],
    paneIndex?: number
  ) => {
    if (!chartRef.current) return;
    const series: ISeriesApi<"Line">[] = [];
    for (const f of fields) {
      const points = data[f.field];
      if (!points) continue;
      const s = chartRef.current.addSeries(
        LineSeries,
        {
          color: f.color, lineWidth: f.width ?? 1, title: f.title,
          lastValueVisible: false, priceLineVisible: false,
        },
        paneIndex
      );
      s.setData(points.map((p) => ({ time: p.time as UTCTimestamp, value: p.value })));
      series.push(s);
    }
    overlaySeriesRef.current[key] = series;
  };

  const addOverlay = async (key: string, days: number, myGen: number) => {
    if (!chartRef.current) return;
    const def = INDICATOR_DEFS.find((d) => d.key === key);
    if (!def) return;
    const stale = () => myGen !== requestGenRef.current || !chartRef.current;
    try {
      if (def.kind === "special" && key === "delta") {
        // Backend handles the live/demo split itself now — see the note on
        // refreshFootprintOverlay above.
        const resp = await fetchFootprintLive(symbol, 200);
        if (stale()) return;
        const bars = resp.bars ?? [];
        let cum = 0;
        const points = bars.map((b) => {
          cum += b.delta;
          return { time: b.time as UTCTimestamp, value: cum };
        });
        const s = chartRef.current.addSeries(
          LineSeries,
          { color: def.color, lineWidth: 2, title: "Cumulative Delta", priceLineVisible: false },
          1 // its own pane below price/volume
        );
        s.setData(points);
        overlaySeriesRef.current[key] = [s];
        return;
      }

      if (def.kind === "marker") {
        const data = await fetchIndicator(symbol, resolution, days, def.backendName);
        if (stale()) return;
        const markers = data
          .filter((g: any) => !g.filled) // clutter control: show only still-open gaps
          .map((g: any) => ({
            time: g.time as UTCTimestamp,
            position: g.bullish ? "belowBar" : "aboveBar",
            color: g.bullish ? "#26a69a" : "#ef5350",
            shape: g.bullish ? "arrowUp" : "arrowDown",
            text: `FVG ${g.bottom.toFixed(1)}-${g.top.toFixed(1)}`,
          }));
        if (!markerPluginRef.current && candleSeriesRef.current) {
          markerPluginRef.current = createSeriesMarkers(candleSeriesRef.current, []);
        }
        markerPluginRef.current?.setMarkers(markers);
        overlaySeriesRef.current[key] = []; // no line series, tracked for cleanup symmetry
        return;
      }

      const data = await fetchIndicator(symbol, resolution, days, def.backendName, def.period);
      if (stale()) return;

      if (def.kind === "overlay-single") {
        const s = chartRef.current.addSeries(LineSeries, { color: def.color, lineWidth: 2, title: def.label });
        s.setData(data.map((d: any) => ({ time: d.time as UTCTimestamp, value: d.value })));
        overlaySeriesRef.current[key] = [s];
      } else if (def.kind === "overlay-step-multi") {
        addRowMultiLine(key, data, def.fields!);
      } else if (def.kind === "overlay-multi") {
        addDictMultiLine(key, data, def.fields!, undefined);
      } else if (def.kind === "oscillator-single") {
        const s = chartRef.current.addSeries(
          LineSeries,
          { color: def.color, lineWidth: 2, title: def.label },
          OSCILLATOR_PANE
        );
        s.setData(data.map((d: any) => ({ time: d.time as UTCTimestamp, value: d.value })));
        overlaySeriesRef.current[key] = [s];
      } else if (def.kind === "oscillator-multi") {
        addDictMultiLine(key, data, def.fields!, OSCILLATOR_PANE);
      }
    } catch (e) {
      logError(`indicator ${key} failed`, { symbol, resolution, error: String(e) });
    }
  };

  useEffect(() => {
    loadData();
  }, [loadData]);

  // ── live tick WebSocket ──────────────────────────────────────────
  useEffect(() => {
    setConnStatus("connecting");
    const ws = new WebSocket(`${WS_BASE}/ws/ticks?symbol=${symbol}`);
    wsRef.current = ws;

    ws.onopen = () => setConnStatus("live");
    ws.onclose = () => setConnStatus("down");
    ws.onerror = () => setConnStatus("down");
    ws.onmessage = (evt) => {
      let msg: any;
      try {
        msg = JSON.parse(evt.data);
      } catch (e) {
        logError("ws tick JSON parse failed", { symbol, error: String(e) });
        return;
      }
      if (msg.type !== "tick") return;
      const { ltp: price } = msg.data;
      if (typeof price !== "number") return;
      setLtp(price);

      const last = lastCandleRef.current;
      if (!last || !candleSeriesRef.current) return;
      // Update the in-progress candle live (reconciled with REST on the next full reload).
      const updated: Candle = {
        ...last,
        close: price,
        high: Math.max(last.high, price),
        low: Math.min(last.low, price),
      };
      lastCandleRef.current = updated;
      if (candlesRef.current.length > 0) {
        candlesRef.current[candlesRef.current.length - 1] = updated;
      }
      candleSeriesRef.current.update({
        time: updated.time as UTCTimestamp,
        open: updated.open,
        high: updated.high,
        low: updated.low,
        close: updated.close,
      });

      // Real per-tick footprint update: the backend classified this trade
      // and returns the freshly-updated (bucket, price) cell — patch it into
      // our local cell map and repaint just that one candle, no refetch.
      const cell = msg.data.footprint_cell;
      if (footprintModeRef.current && cell) {
        const resSeconds = RESOLUTION_SECONDS[resolutionRef.current] ?? 300;
        const candleTime = Math.floor(cell.bucket_time / resSeconds) * resSeconds;
        let inner = footprintCellsRef.current.get(candleTime);
        if (!inner) {
          inner = new Map();
          footprintCellsRef.current.set(candleTime, inner);
        }
        inner.set(`${cell.bucket_time}:${cell.price}`, { price: cell.price, buy: cell.buy, sell: cell.sell });
        pushCandleFootprint(candleTime);
      }
    };

    return () => ws.close();
  }, [symbol]);

  return (
    <div className="flex flex-col h-full w-full">
      <div className="flex items-center gap-4 px-4 py-2 border-b border-[#1f2630] bg-[#11151a]">
        <div className="text-lg font-semibold tracking-wide">{symbol}</div>
        <div className="text-lg tabular-nums">
          {ltp !== null ? ltp.toFixed(2) : "—"}
        </div>
        <div className="flex items-center gap-1 text-xs">
          <span
            className={`w-2 h-2 rounded-full ${
              connStatus === "live" ? "bg-green-500" : connStatus === "connecting" ? "bg-yellow-500" : "bg-red-500"
            }`}
          />
          <span className="text-[#8b98a5]">{connStatus}</span>
        </div>

        <div className="flex gap-1 ml-4">
          {RESOLUTIONS.map((r) => (
            <button
              key={r.value}
              onClick={() => setResolution(r.value)}
              className={`px-2 py-1 rounded text-xs ${
                resolution === r.value ? "bg-[#2962ff] text-white" : "bg-[#1a1f27] text-[#8b98a5] hover:bg-[#232a35]"
              }`}
            >
              {r.label}
            </button>
          ))}
        </div>

        <button
          onClick={() => setFootprintMode((v) => !v)}
          className={`px-2 py-1 rounded text-xs ml-4 border ${
            footprintMode ? "bg-[#2962ff] text-white border-[#2962ff]" : "bg-[#1a1f27] text-[#8b98a5] border-[#1f2630] hover:bg-[#232a35]"
          }`}
          title="Replace candles with per-bar buy/sell footprint ladders"
        >
          Footprint View
        </button>

        <div className="ml-4">
          <IndicatorPicker active={activeIndicators} onToggle={onToggleIndicator} />
        </div>

        <div className="flex gap-1 flex-wrap">
          {activeIndicators.map((key) => {
            const def = INDICATOR_DEFS.find((d) => d.key === key);
            if (!def) return null;
            return (
              <button
                key={key}
                onClick={() => onToggleIndicator(key)}
                className="flex items-center gap-1 px-2 py-1 rounded text-xs border border-[#2962ff] text-white"
                title="Click to remove"
              >
                <span className="w-2 h-2 rounded-full flex-shrink-0" style={{ backgroundColor: def.color }} />
                {def.label}
                <span className="text-[#4a5568]">×</span>
              </button>
            );
          })}
        </div>

        {loading && <span className="text-xs text-[#8b98a5] ml-auto">loading…</span>}
      </div>
      <div ref={containerRef} className="flex-1 min-h-0" />
    </div>
  );
}
