"use client";

// Real equity-curve / price-series chart using Recharts (open source,
// MIT-licensed) — not TradingView, which is a licensed widget meant for
// live-market quoting, not the right tool for a static backtest chart.
// Fed by actual NSE-bhavcopy data (see public_data_pipeline), exported to
// JSON and placed in /public — no live Python service runs in production.
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from "recharts";

export interface PricePoint {
  date: string;
  close: number;
}

export function EquityCurveChart({
  data,
  label,
  color = "#059669",
}: {
  data: PricePoint[];
  label: string;
  color?: string;
}) {
  if (data.length === 0) {
    return (
      <div className="h-64 flex items-center justify-center text-sm text-stone-400 bg-stone-50 rounded-lg">
        No data loaded yet.
      </div>
    );
  }

  return (
    <div>
      <ResponsiveContainer width="100%" height={280}>
        <LineChart data={data} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#e7e5e4" />
          <XAxis
            dataKey="date"
            tick={{ fontSize: 11, fill: "#78716c" }}
            tickFormatter={(d: string) => d.slice(0, 7)}
            minTickGap={60}
          />
          <YAxis
            tick={{ fontSize: 11, fill: "#78716c" }}
            domain={["auto", "auto"]}
            tickFormatter={(v: number) => v.toLocaleString("en-IN")}
            width={60}
          />
          <Tooltip
            formatter={(v) => Number(v).toLocaleString("en-IN", { maximumFractionDigits: 2 })}
            labelStyle={{ color: "#1c1917" }}
            contentStyle={{ borderRadius: 8, border: "1px solid #e7e5e4", fontSize: 12 }}
          />
          <Line type="monotone" dataKey="close" name={label} stroke={color} dot={false} strokeWidth={2} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
