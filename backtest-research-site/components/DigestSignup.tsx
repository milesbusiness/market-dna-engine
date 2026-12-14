"use client";

import { useState } from "react";

export function DigestSignup() {
  const [email, setEmail] = useState("");
  const [status, setStatus] = useState<"idle" | "sending" | "done" | "error">("idle");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setStatus("sending");
    try {
      const res = await fetch("/api/subscribe-digest", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      });
      setStatus(res.ok ? "done" : "error");
    } catch {
      setStatus("error");
    }
  }

  if (status === "done") {
    return <p className="text-sm text-emerald-700">You&apos;re in — we&apos;ll email you when a new report drops.</p>;
  }

  return (
    <form onSubmit={handleSubmit} className="flex gap-2 max-w-sm">
      <input
        type="email"
        required
        placeholder="you@example.com"
        value={email}
        onChange={(e) => setEmail(e.target.value)}
        className="flex-1 rounded-lg border border-stone-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-stone-900"
      />
      <button
        type="submit"
        disabled={status === "sending"}
        className="rounded-lg bg-stone-900 text-white text-sm font-medium px-4 py-2 hover:bg-stone-700 transition-colors disabled:opacity-50 whitespace-nowrap"
      >
        {status === "sending" ? "Sending…" : "Notify me"}
      </button>
      {status === "error" && (
        <p className="text-xs text-rose-600 absolute mt-10">Something went wrong — try again.</p>
      )}
    </form>
  );
}
