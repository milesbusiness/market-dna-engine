// Gated dashboard: redirects to /login if not signed in, shows an
// upgrade prompt if signed in but not an active subscriber, otherwise
// lists the full report catalog unlocked. Subscription check happens
// server-side against Supabase (RLS-friendly: reads the caller's own
// row only), never trusted from the client.
import Link from "next/link";
import { redirect } from "next/navigation";
import { createClient } from "@/lib/supabase/server";
import { ReportCard } from "@/components/ReportCard";
import { Footer } from "@/components/Footer";
import { REPORTS } from "@/lib/data/reports";

// Per-request: reads the caller's own auth cookie and subscription row,
// so this route can never be statically prerendered (cacheComponents mode).
export const instant = false;

export default async function DashboardPage() {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    redirect("/login");
  }

  const { data: subscription } = await supabase
    .from("subscriptions")
    .select("is_active")
    .eq("user_id", user.id)
    .maybeSingle();

  const isSubscriber = subscription?.is_active ?? false;

  const unlockedReports = REPORTS.map((r) => ({
    ...r,
    locked: r.locked && !isSubscriber,
  }));

  return (
    <main className="min-h-screen bg-stone-50 flex flex-col">
      <header className="border-b border-stone-200 bg-white">
        <div className="max-w-5xl mx-auto px-6 py-4 flex items-center justify-between">
          <Link href="/" className="font-bold text-lg text-stone-900">
            Backtest Research
          </Link>
          <span className="text-sm text-stone-500">{user.email}</span>
        </div>
      </header>

      <section className="max-w-5xl mx-auto px-6 py-10 flex-1 w-full">
        <h1 className="text-2xl font-bold text-stone-900 mb-1">Your dashboard</h1>
        {!isSubscriber && (
          <div className="bg-amber-50 border border-amber-200 rounded-lg px-4 py-3 text-sm text-amber-800 mb-6">
            You&apos;re signed in but not yet subscribed —{" "}
            <Link href="/pricing" className="underline font-medium">
              subscribe
            </Link>{" "}
            to unlock full reports.
          </div>
        )}
        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {unlockedReports.map((r) => (
            <ReportCard key={r.slug} data={r} />
          ))}
        </div>
      </section>

      <Footer />
    </main>
  );
}
