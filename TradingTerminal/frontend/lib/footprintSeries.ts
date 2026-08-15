/**
 * Custom lightweight-charts series that replaces each candle with its own
 * buy/sell-at-price ladder — a true footprint chart, not an approximation
 * bolted on top. Uses the library's official Custom Series Plugin API
 * (addCustomSeries + ICustomSeriesPaneView), the same mechanism used for
 * any non-built-in chart type (this is the documented, supported way to do
 * this — not a hack).
 */
import type {
  CanvasRenderingTarget2D,
} from "fancy-canvas";
import {
  ICustomSeriesPaneView,
  ICustomSeriesPaneRenderer,
  PaneRendererCustomData,
  CustomSeriesOptions,
  CustomSeriesPricePlotValues,
  WhitespaceData,
  Time,
  customSeriesDefaultOptions,
  PriceToCoordinateConverter,
} from "lightweight-charts";

export interface FootprintLevelDatum {
  price: number;
  buy: number;
  sell: number;
}

export interface FootprintData {
  time: Time;
  open: number;
  high: number;
  low: number;
  close: number;
  levels: FootprintLevelDatum[];
}

export interface FootprintSeriesOptions extends CustomSeriesOptions {
  upColor: string;
  downColor: string;
  maxLevelsPerBar: number;
}

const defaultOptions: FootprintSeriesOptions = {
  ...customSeriesDefaultOptions,
  upColor: "#26a69a",
  downColor: "#ef5350",
  maxLevelsPerBar: 14, // cap rows drawn per candle so thin candles stay readable
} as FootprintSeriesOptions;

class FootprintRenderer implements ICustomSeriesPaneRenderer {
  private _data: PaneRendererCustomData<Time, FootprintData> | null = null;
  private _options: FootprintSeriesOptions = defaultOptions;

  update(data: PaneRendererCustomData<Time, FootprintData>, options: FootprintSeriesOptions): void {
    this._data = data;
    this._options = options;
  }

  draw(target: CanvasRenderingTarget2D, priceConverter: PriceToCoordinateConverter): void {
    const data = this._data;
    if (!data || !data.visibleRange) return;
    const { from, to } = data.visibleRange;
    const barSpacing = data.barSpacing;
    const opts = this._options;

    target.useMediaCoordinateSpace(({ context: ctx }) => {
      const colWidth = Math.max(barSpacing - 2, 4);
      const halfCol = colWidth / 2;

      for (let i = from; i < to; i++) {
        const bar = data.bars[i];
        const d = bar.originalData;
        if (!d || !d.levels || d.levels.length === 0) continue;
        const x = bar.x;
        const isUp = d.close >= d.open;

        const topY = priceConverter(d.high);
        const botY = priceConverter(d.low);
        if (topY == null || botY == null) continue;

        // Candle range outline so it still reads as a bar at a glance.
        ctx.strokeStyle = isUp ? opts.upColor : opts.downColor;
        ctx.lineWidth = 1;
        ctx.strokeRect(x - halfCol, topY, colWidth, Math.max(botY - topY, 1));

        const levels = [...d.levels].sort((a, b) => b.price - a.price).slice(0, opts.maxLevelsPerBar);
        const maxVol = Math.max(...levels.map((l) => l.buy + l.sell), 1);
        const rowH = Math.max((botY - topY) / Math.max(levels.length, 1), 2);

        ctx.font = `${Math.min(9, Math.max(6, colWidth / 6))}px sans-serif`;
        ctx.textBaseline = "middle";

        for (const lvl of levels) {
          const y = priceConverter(lvl.price);
          if (y == null) continue;
          const buyW = (lvl.buy / maxVol) * halfCol;
          const sellW = (lvl.sell / maxVol) * halfCol;

          ctx.fillStyle = opts.upColor + "55";
          ctx.fillRect(x, y - rowH / 2, buyW, Math.max(rowH - 1, 1));
          ctx.fillStyle = opts.downColor + "55";
          ctx.fillRect(x - sellW, y - rowH / 2, sellW, Math.max(rowH - 1, 1));

          if (colWidth > 40 && rowH > 7) {
            ctx.fillStyle = "#cfd8dc";
            ctx.textAlign = "left";
            ctx.fillText(fmtShort(lvl.buy), x + 2, y);
            ctx.textAlign = "right";
            ctx.fillText(fmtShort(lvl.sell), x - 2, y);
          }
        }
      }
    });
  }
}

function fmtShort(v: number): string {
  if (v >= 1e7) return (v / 1e7).toFixed(1) + "Cr";
  if (v >= 1e5) return (v / 1e5).toFixed(1) + "L";
  if (v >= 1e3) return (v / 1e3).toFixed(1) + "K";
  return String(Math.round(v));
}

export class FootprintSeries implements ICustomSeriesPaneView<Time, FootprintData, FootprintSeriesOptions> {
  private _renderer = new FootprintRenderer();

  priceValueBuilder(plotRow: FootprintData): CustomSeriesPricePlotValues {
    return [plotRow.low, plotRow.high, plotRow.close];
  }

  isWhitespace(data: FootprintData | WhitespaceData<Time>): data is WhitespaceData<Time> {
    return (data as Partial<FootprintData>).close === undefined;
  }

  renderer(): ICustomSeriesPaneRenderer {
    return this._renderer;
  }

  update(data: PaneRendererCustomData<Time, FootprintData>, options: FootprintSeriesOptions): void {
    this._renderer.update(data, options);
  }

  defaultOptions(): FootprintSeriesOptions {
    return defaultOptions;
  }
}
