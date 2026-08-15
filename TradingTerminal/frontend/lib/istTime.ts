import type { Time } from "lightweight-charts";

/** All chart/timestamp display in this app must show IST (Asia/Kolkata) —
 * this is an Indian-market terminal, and every timestamp from the backend is
 * a Unix epoch second representing a real instant, not "wall clock in
 * whatever timezone the browser happens to be set to". Relying on the
 * browser's local timezone (the default behavior of both
 * lightweight-charts' built-in formatters and plain toLocaleTimeString()
 * without an explicit timeZone) only looks correct by coincidence when the
 * machine is already set to IST — wrong on any other machine/browser. */

const IST_TIME_ZONE = "Asia/Kolkata";

export function formatISTTime(epochSeconds: number, opts?: Intl.DateTimeFormatOptions): string {
  return new Date(epochSeconds * 1000).toLocaleTimeString("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: IST_TIME_ZONE,
    ...opts,
  });
}

export function formatISTDate(epochSeconds: number, opts?: Intl.DateTimeFormatOptions): string {
  return new Date(epochSeconds * 1000).toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    timeZone: IST_TIME_ZONE,
    ...opts,
  });
}

export function formatISTDateTime(epochSeconds: number): string {
  return `${formatISTDate(epochSeconds)} ${formatISTTime(epochSeconds, { second: "2-digit" })}`;
}

/** For lightweight-charts' timeScale.tickMarkFormatter — decides whether a
 * given tick should show just the time (intraday zoom) or the date (daily/
 * multi-day zoom), same convention the library's own default uses, but
 * pinned to IST regardless of tickMarkType/locale.
 *
 * lightweight-charts' `Time` type is a union (UTCTimestamp | BusinessDay |
 * string) since it supports non-epoch horizontal scales too — this app only
 * ever feeds it UTCTimestamp (epoch seconds) for every series, so `time` is
 * narrowed to a plain epoch number here (via the `typeof` guard) rather
 * than threading the full union through every call site. */
function asEpochSeconds(time: Time): number {
  return typeof time === "number" ? time : Math.floor(Date.now() / 1000);
}

export function istTickMarkFormatter(
  time: Time,
  tickMarkType: number, // TickMarkType enum from lightweight-charts: 0=Year,1=Month,2=DayOfMonth,3=Time,4=TimeWithSeconds
): string {
  const epoch = asEpochSeconds(time);
  if (tickMarkType === 3 || tickMarkType === 4) {
    return formatISTTime(epoch, tickMarkType === 4 ? { second: "2-digit" } : undefined);
  }
  return formatISTDate(epoch, tickMarkType === 0 ? { year: "numeric", month: undefined, day: undefined } : undefined);
}

/** For the crosshair/tooltip time label (localization.timeFormatter). */
export function istCrosshairTimeFormatter(time: Time): string {
  return formatISTTime(asEpochSeconds(time), { second: "2-digit" });
}
