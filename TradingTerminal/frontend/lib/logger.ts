/** Central client-side error/event logger. Forwards to the backend so
 * frontend errors land in one searchable log file instead of only living in
 * a browser console someone has to be staring at. Never throws itself. */
import { API_BASE } from "./api";

function send(level: "error" | "warn" | "info", message: string, context?: Record<string, unknown>) {
  const payload = {
    level,
    message,
    context: context ?? {},
    url: typeof window !== "undefined" ? window.location.href : "",
    ts: new Date().toISOString(),
  };
  // eslint-disable-next-line no-console
  (level === "error" ? console.error : level === "warn" ? console.warn : console.log)(message, context ?? "");
  try {
    fetch(`${API_BASE}/api/log/client`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      keepalive: true,
    }).catch(() => {});
  } catch {
    // logging must never break the app
  }
}

export const logError = (message: string, context?: Record<string, unknown>) => send("error", message, context);
export const logWarn = (message: string, context?: Record<string, unknown>) => send("warn", message, context);
export const logInfo = (message: string, context?: Record<string, unknown>) => send("info", message, context);

let installed = false;
export function installGlobalErrorLogging() {
  if (installed || typeof window === "undefined") return;
  installed = true;
  window.addEventListener("error", (e) => {
    logError("window.onerror", { message: e.message, filename: e.filename, lineno: e.lineno });
  });
  window.addEventListener("unhandledrejection", (e) => {
    logError("unhandledrejection", { reason: String(e.reason) });
  });
}
