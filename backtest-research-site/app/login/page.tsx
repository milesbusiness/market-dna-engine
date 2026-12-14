"use client";

// Email magic-link sign-in via Supabase Auth — no password to manage,
// matches the "login form embedded on the page, not a separate flow"
// pattern noted from StockMock in the UI survey.
import { useState } from "react";
import { createClient } from "@/lib/supabase/client";

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [status, setStatus] = useState<"idle" | "sending" | "sent" | "error">("idle");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setStatus("sending");
    const supabase = createClient();
    const { error } = await supabase.auth.signInWithOtp({
      email,
      options: { emailRedirectTo: `${window.location.origin}/auth/callback` },
    });
    setStatus(error ? "error" : "sent");
  }

  return (
    <main className="min-h-screen bg-stone-50 flex items-center justify-center px-6">
      <div className="w-full max-w-sm bg-white border border-stone-200 rounded-xl p-8">
        <h1 className="text-xl font-bold text-stone-900 mb-1 text-center">Sign in</h1>
        <p className="text-sm text-stone-500 mb-6 text-center">
          We&apos;ll email you a magic link — no password needed.
        </p>

        {status === "sent" ? (
          <p className="text-sm text-emerald-700 text-center">
            Check your inbox for a sign-in link.
          </p>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-3">
            <input
              type="email"
              required
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-lg border border-stone-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-stone-900"
            />
            <button
              type="submit"
              disabled={status === "sending"}
              className="w-full rounded-lg bg-stone-900 text-white text-sm font-medium py-2 hover:bg-stone-700 transition-colors disabled:opacity-50"
            >
              {status === "sending" ? "Sending…" : "Send magic link"}
            </button>
            {status === "error" && (
              <p className="text-sm text-rose-600 text-center">
                Something went wrong — try again.
              </p>
            )}
          </form>
        )}
      </div>
    </main>
  );
}
