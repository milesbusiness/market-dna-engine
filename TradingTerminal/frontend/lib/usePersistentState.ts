"use client";

import { useState, useEffect } from "react";

/** useState backed by localStorage — survives tab switches (component
 * unmount/remount) and full page reloads. SSR-safe: falls back to the
 * given default on the server / first render, then syncs from storage. */
export function usePersistentState<T>(key: string, defaultValue: T) {
  const [value, setValue] = useState<T>(defaultValue);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    try {
      const raw = localStorage.getItem(key);
      if (raw !== null) setValue(JSON.parse(raw));
    } catch {
      // corrupt/blocked storage — just keep the default
    }
    setHydrated(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  useEffect(() => {
    if (!hydrated) return; // don't overwrite stored value with the default before hydration runs
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      // storage full/blocked — persistence is a nicety, not worth crashing over
    }
  }, [key, value, hydrated]);

  return [value, setValue] as const;
}
