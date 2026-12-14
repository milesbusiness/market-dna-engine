"use client";

// Order placement here has been retired in favor of TradePlatform's own
// 8-broker order-placement system (app/api/v1/endpoints/orders.py +
// broker_factory.py), which is more complete than this panel ever was.
// The original implementation is kept at OrderPanel.tsx for reference.

export default function RetiredOrderPanel({ symbol }: { symbol: string }) {
  return (
    <div className="flex flex-col items-center justify-center h-full gap-3 text-center px-6">
      <div className="text-sm font-medium text-[#e6edf3]">
        Order placement for {symbol} has moved to TradePlatform
      </div>
      <div className="text-xs text-[#7d8590] max-w-sm">
        This panel is retired. TradePlatform has a more complete order-placement
        system covering 8 brokers (Fyers included), with funds, positions and
        orderbook views already wired in.
      </div>
    </div>
  );
}
