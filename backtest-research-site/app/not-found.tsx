import Link from "next/link";
import { Nav } from "@/components/Nav";
import { Footer } from "@/components/Footer";

export default function NotFound() {
  return (
    <main className="min-h-screen bg-stone-50 flex flex-col">
      <Nav />
      <section className="flex-1 flex flex-col items-center justify-center text-center px-6">
        <h1 className="text-5xl font-bold text-stone-900 mb-2">404</h1>
        <p className="text-stone-500 mb-6">That report or page doesn&apos;t exist.</p>
        <Link
          href="/reports"
          className="inline-block rounded-lg bg-stone-900 text-white px-6 py-3 font-medium hover:bg-stone-700 transition-colors"
        >
          Browse reports
        </Link>
      </section>
      <Footer />
    </main>
  );
}
