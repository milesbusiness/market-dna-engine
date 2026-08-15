export const API_BASE = "http://localhost:8000";
export const WS_BASE = "ws://localhost:8000";

export interface Candle {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export async function fetchHistory(symbol: string, resolution: string, days: number): Promise<Candle[]> {
  const url = `${API_BASE}/api/history?symbol=${symbol}&resolution=${resolution}&days=${days}`;
  const res = await fetch(url);
  const json = await res.json();
  if (json.error) throw new Error(json.error);
  return json.candles as Candle[];
}

export interface OptionLeg {
  ltp: number;
  oi: number;
  oich: number;
  volume: number;
  bid: number;
  ask: number;
  greeks: { delta: number; gamma: number; theta: number; vega: number; iv: number } | null;
}

export interface OptionRow {
  strike: number;
  ce: OptionLeg | null;
  pe: OptionLeg | null;
}

export interface OptionChain {
  spot: number;
  atm: number;
  pcr: number | null;
  call_oi: number;
  put_oi: number;
  max_pain: number | null;
  india_vix: number | null;
  expiries: { date: string; expiry: string; expiry_flag: string }[];
  rows: OptionRow[];
}

export async function fetchOptionChain(
  underlying: string,
  expiry: string = "",
  strikecount: number = 20,
  atmWindow: number = 15
): Promise<OptionChain> {
  const url = `${API_BASE}/api/optionchain?underlying=${underlying}&expiry=${expiry}&strikecount=${strikecount}&atm_window=${atmWindow}`;
  const res = await fetch(url);
  const json = await res.json();
  if (json.error) throw new Error(json.error);
  return json as OptionChain;
}

export interface FootprintLevel {
  price: number;
  buy: number;
  sell: number;
}

export interface FootprintBar {
  time: number;
  delta: number;
  total_buy: number;
  total_sell: number;
  levels: FootprintLevel[];
  source?: "live" | "demo_approximated"; // per-bar tag when the response is "mixed"
}

export interface FootprintResponse {
  symbol: string;
  // "mixed" = live bars backfilled with approximated bars for the portion
  // of today's session before the live engine's earliest captured tick
  // (typically right after a backend restart) — see /api/footprint/live.
  source: "live" | "demo_approximated" | "mixed";
  bars: FootprintBar[];
  note?: string;
}

export async function fetchFootprintLive(symbol: string, bars: number = 30): Promise<FootprintResponse> {
  const res = await fetch(`${API_BASE}/api/footprint/live?symbol=${symbol}&bars=${bars}`);
  return res.json();
}

export async function fetchFootprintDemo(
  symbol: string,
  resolution: string = "5",
  days: number = 2
): Promise<FootprintResponse> {
  const res = await fetch(`${API_BASE}/api/footprint/demo?symbol=${symbol}&resolution=${resolution}&days=${days}`);
  return res.json();
}

export interface SymbolResult {
  symbol: string;
  name: string;
  type: "EQUITY" | "INDEX";
}

export async function searchSymbols(query: string, limit: number = 20): Promise<SymbolResult[]> {
  if (!query.trim()) return [];
  const res = await fetch(`${API_BASE}/api/symbols/search?q=${encodeURIComponent(query)}&limit=${limit}`);
  const json = await res.json();
  return json.results ?? [];
}

export interface IndexQuote {
  symbol: string;
  ltp: number;
  change: number;
  change_pct: number;
  high: number;
  low: number;
  open: number;
  prev_close: number;
}

export interface IndicesSnapshot {
  indices: IndexQuote[];
  vix: { ltp: number; change: number; change_pct: number } | null;
  market_open: boolean | null;
}

export async function fetchIndicesSnapshot(): Promise<IndicesSnapshot> {
  const res = await fetch(`${API_BASE}/api/indices/snapshot`);
  return res.json();
}

export async function fetchIndicator(
  symbol: string,
  resolution: string,
  days: number,
  name: string,
  period?: number
): Promise<any> {
  let url = `${API_BASE}/api/indicator?symbol=${symbol}&resolution=${resolution}&days=${days}&name=${name}`;
  if (period) url += `&period=${period}`;
  const res = await fetch(url);
  const json = await res.json();
  if (json.error) throw new Error(json.error);
  return json.data;
}
