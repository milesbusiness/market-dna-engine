import Link from "next/link";

export function Footer() {
  return (
    <footer className="border-t border-stone-200 bg-white mt-auto">
      <div className="max-w-5xl mx-auto px-6 py-10 flex flex-col sm:flex-row items-center justify-between gap-4 text-sm text-stone-500">
        <p>© 2026 Backtest Research. Educational content only, not investment advice.</p>
        <div className="flex flex-wrap items-center justify-center gap-5">
          <Link href="/reports" className="hover:text-stone-900">
            Reports
          </Link>
          <Link href="/compare" className="hover:text-stone-900">
            Compare
          </Link>
          <Link href="/glossary" className="hover:text-stone-900">
            Glossary
          </Link>
          <Link href="/tools/position-size" className="hover:text-stone-900">
            Risk calculator
          </Link>
          <Link href="/tools/fii-dii-flow" className="hover:text-stone-900">
            FII/DII flow
          </Link>
          <Link href="/pricing" className="hover:text-stone-900">
            Pricing
          </Link>
          <Link href="/disclaimer" className="hover:text-stone-900 underline">
            Disclaimer &amp; methodology
          </Link>
        </div>
      </div>
    </footer>
  );
}
