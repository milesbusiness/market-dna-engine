import Link from "next/link";

export function Nav({ active }: { active?: "reports" | "pricing" | "compare" }) {
  return (
    <header className="border-b border-stone-200 bg-white sticky top-0 z-10">
      <div className="max-w-5xl mx-auto px-6 py-4 flex items-center justify-between">
        <Link href="/" className="font-bold text-lg text-stone-900 flex items-center gap-2">
          <span className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-stone-900 text-white text-sm font-bold">
            B
          </span>
          Backtest Research
        </Link>
        <nav className="flex items-center gap-6 text-sm">
          <Link
            href="/reports"
            className={active === "reports" ? "text-stone-900 font-medium" : "text-stone-600 hover:text-stone-900"}
          >
            Reports
          </Link>
          <Link
            href="/compare"
            className={`hidden sm:inline ${active === "compare" ? "text-stone-900 font-medium" : "text-stone-600 hover:text-stone-900"}`}
          >
            Compare
          </Link>
          <Link
            href="/pricing"
            className={active === "pricing" ? "text-stone-900 font-medium" : "text-stone-600 hover:text-stone-900"}
          >
            Pricing
          </Link>
          <Link
            href="/login"
            className="rounded-lg bg-stone-900 text-white px-3 py-1.5 font-medium hover:bg-stone-700 transition-colors"
          >
            Sign in
          </Link>
        </nav>
      </div>
    </header>
  );
}
