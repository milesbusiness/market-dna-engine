/** Declarative indicator registry — adding a new indicator here (plus its
 * calculation in backend/app/indicators.py) is enough to make it searchable
 * and renderable; TradingChart.tsx has no per-indicator branching left. */

export type IndicatorKind =
  | "overlay-single" // one line on the price pane
  | "overlay-multi" // several continuous lines on the price pane (e.g. Bollinger bands)
  | "overlay-step-multi" // several flat-until-next-point lines on the price pane (CPR/Pivot)
  | "oscillator-single" // one line in its own pane below price
  | "oscillator-multi" // several lines in their own pane
  | "marker" // candle markers, not a line series (FVG)
  | "special"; // custom rendering (cumulative delta)

export interface IndicatorField {
  field: string;
  color: string;
  title: string;
  width?: 1 | 2 | 3;
}

export interface IndicatorDef {
  key: string;
  label: string;
  backendName: string; // name passed to /api/indicator
  period?: number;
  kind: IndicatorKind;
  color: string;
  category: "Moving Average" | "Volatility" | "Momentum" | "Volume" | "Trend" | "Support/Resistance" | "Price Action" | "Order Flow";
  fields?: IndicatorField[]; // for multi-line kinds
}

export const INDICATOR_DEFS: IndicatorDef[] = [
  { key: "sma20", label: "SMA 20", backendName: "sma", period: 20, kind: "overlay-single", color: "#e6a3ff", category: "Moving Average" },
  { key: "sma50", label: "SMA 50", backendName: "sma", period: 50, kind: "overlay-single", color: "#c084fc", category: "Moving Average" },
  { key: "ema20", label: "EMA 20", backendName: "ema", period: 20, kind: "overlay-single", color: "#f5a623", category: "Moving Average" },
  { key: "ema50", label: "EMA 50", backendName: "ema", period: 50, kind: "overlay-single", color: "#7b61ff", category: "Moving Average" },
  { key: "wma20", label: "WMA 20", backendName: "wma", period: 20, kind: "overlay-single", color: "#4dd0e1", category: "Moving Average" },
  { key: "hma20", label: "HMA 20", backendName: "hma", period: 20, kind: "overlay-single", color: "#ff7597", category: "Moving Average" },
  { key: "vwap", label: "VWAP", backendName: "vwap", kind: "overlay-single", color: "#00c9a7", category: "Volume" },

  { key: "bollinger", label: "Bollinger Bands", backendName: "bollinger", kind: "overlay-multi", color: "#8b98a5", category: "Volatility",
    fields: [
      { field: "upper", color: "#8b98a588", title: "BB Upper" },
      { field: "middle", color: "#8b98a5", title: "BB Mid", width: 2 },
      { field: "lower", color: "#8b98a588", title: "BB Lower" },
    ] },
  { key: "keltner", label: "Keltner Channel", backendName: "keltner", kind: "overlay-multi", color: "#66bb6a", category: "Volatility",
    fields: [
      { field: "upper", color: "#66bb6a88", title: "KC Upper" },
      { field: "middle", color: "#66bb6a", title: "KC Mid", width: 2 },
      { field: "lower", color: "#66bb6a88", title: "KC Lower" },
    ] },
  { key: "donchian", label: "Donchian Channel", backendName: "donchian", kind: "overlay-multi", color: "#42a5f5", category: "Volatility",
    fields: [
      { field: "upper", color: "#42a5f588", title: "DC Upper" },
      { field: "middle", color: "#42a5f5", title: "DC Mid", width: 2 },
      { field: "lower", color: "#42a5f588", title: "DC Lower" },
    ] },
  { key: "ichimoku", label: "Ichimoku Cloud", backendName: "ichimoku", kind: "overlay-multi", color: "#ab47bc", category: "Trend",
    fields: [
      { field: "conversion", color: "#42a5f5", title: "Tenkan" },
      { field: "base", color: "#ef5350", title: "Kijun" },
      { field: "span_a", color: "#26a69a66", title: "Span A" },
      { field: "span_b", color: "#ff525266", title: "Span B" },
      { field: "lagging", color: "#8b98a566", title: "Chikou" },
    ] },

  { key: "supertrend", label: "Supertrend", backendName: "supertrend", kind: "overlay-single", color: "#26a69a", category: "Trend" },
  { key: "parabolic_sar", label: "Parabolic SAR", backendName: "parabolic_sar", kind: "overlay-single", color: "#ffca28", category: "Trend" },

  { key: "cpr", label: "CPR", backendName: "cpr", kind: "overlay-step-multi", color: "#e0a03c", category: "Support/Resistance",
    fields: [
      { field: "pivot", color: "#e0a03c", title: "CPR Pivot", width: 2 },
      { field: "tc", color: "#e0a03c88", title: "CPR TC" },
      { field: "bc", color: "#e0a03c88", title: "CPR BC" },
    ] },
  { key: "pivot_points", label: "Pivot Points", backendName: "pivot_points", kind: "overlay-step-multi", color: "#6ec1ff", category: "Support/Resistance",
    fields: [
      { field: "pivot", color: "#6ec1ff", title: "Pivot", width: 2 },
      { field: "r1", color: "#26a69a", title: "R1" },
      { field: "r2", color: "#26a69a88", title: "R2" },
      { field: "s1", color: "#ef5350", title: "S1" },
      { field: "s2", color: "#ef535088", title: "S2" },
    ] },

  { key: "fvg", label: "Fair Value Gap", backendName: "fvg", kind: "marker", color: "#c586c0", category: "Price Action" },

  { key: "rsi", label: "RSI", backendName: "rsi", period: 14, kind: "oscillator-single", color: "#f5a623", category: "Momentum" },
  { key: "cci", label: "CCI", backendName: "cci", period: 20, kind: "oscillator-single", color: "#42a5f5", category: "Momentum" },
  { key: "williams_r", label: "Williams %R", backendName: "williams_r", period: 14, kind: "oscillator-single", color: "#ef5350", category: "Momentum" },
  { key: "roc", label: "Rate of Change", backendName: "roc", period: 12, kind: "oscillator-single", color: "#ab47bc", category: "Momentum" },
  { key: "mfi", label: "Money Flow Index", backendName: "mfi", period: 14, kind: "oscillator-single", color: "#26a69a", category: "Volume" },
  { key: "obv", label: "On-Balance Volume", backendName: "obv", kind: "oscillator-single", color: "#66bb6a", category: "Volume" },
  { key: "atr", label: "ATR", backendName: "atr", period: 14, kind: "oscillator-single", color: "#ff7043", category: "Volatility" },
  { key: "stddev", label: "Std Deviation", backendName: "stddev", period: 20, kind: "oscillator-single", color: "#8d6e63", category: "Volatility" },

  { key: "macd", label: "MACD", backendName: "macd", kind: "oscillator-multi", color: "#42a5f5", category: "Momentum",
    fields: [
      { field: "macd", color: "#42a5f5", title: "MACD" },
      { field: "signal", color: "#ef5350", title: "Signal" },
      { field: "hist", color: "#8b98a5", title: "Hist" },
    ] },
  { key: "stochastic", label: "Stochastic", backendName: "stochastic", kind: "oscillator-multi", color: "#ab47bc", category: "Momentum",
    fields: [
      { field: "k", color: "#42a5f5", title: "%K" },
      { field: "d", color: "#ef5350", title: "%D" },
    ] },
  { key: "adx", label: "ADX / DMI", backendName: "adx", period: 14, kind: "oscillator-multi", color: "#ffca28", category: "Trend",
    fields: [
      { field: "adx", color: "#ffca28", title: "ADX", width: 2 },
      { field: "plus_di", color: "#26a69a", title: "+DI" },
      { field: "minus_di", color: "#ef5350", title: "-DI" },
    ] },
  { key: "aroon", label: "Aroon", backendName: "aroon", period: 14, kind: "oscillator-multi", color: "#66bb6a", category: "Trend",
    fields: [
      { field: "up", color: "#26a69a", title: "Aroon Up" },
      { field: "down", color: "#ef5350", title: "Aroon Down" },
    ] },

  { key: "delta", label: "Cumulative Delta", backendName: "delta", kind: "special", color: "#ff8a3d", category: "Order Flow" },
];

export const INDICATOR_MAP: Record<string, IndicatorDef> = Object.fromEntries(
  INDICATOR_DEFS.map((d) => [d.key, d])
);
