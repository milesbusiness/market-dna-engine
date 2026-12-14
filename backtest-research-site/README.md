# Backtest Research — subscription site MVP

Honest backtest-research subscription site. Built per the plan at
`C:\Users\Dilip\.claude\plans\based-on-how-things-hidden-minsky-of-8dd90489-1727-46d1-bcc6-2941567d9c85.md`.

## Stack

Next.js (App Router) + Tailwind, Supabase (Postgres + Auth + Storage), Razorpay
Subscriptions. Reports are generated offline via `backtest_kit/report.py` and
`backtest_kit/public_data_pipeline/nse_bhavcopy_puller.py` — no Python service
runs in production.

## What's built

- `/` — landing page, report card grid
- `/reports`, `/reports/[slug]` — catalog + tabbed-style detail view (locked reports show headline metrics + paywall prompt; unlocked ones show the full honest write-up)
- `/pricing` — single ₹699/mo tier (checkout button is inert until Razorpay is wired up)
- `/disclaimer` — SEBI-compliance-oriented copy (**needs a lawyer/CA review before any real subscriber is charged** — see plan)
- `/login`, `/auth/callback` — Supabase magic-link sign-in
- `/dashboard` — gated report list; unlocks full reports for users with `subscriptions.is_active = true`
- `/api/razorpay-webhook` — flips that flag on `subscription.charged` / `subscription.cancelled`
- `supabase/schema.sql` — run once in the Supabase SQL editor
- `lib/data/reports.ts` — placeholder catalog (3 real results from this session's backtests); replace with a Supabase query once reports are uploaded

## To actually go live (none of this can be done by Claude — needs the user)

1. Create a Supabase project, run `supabase/schema.sql`, create a private `reports` Storage bucket, copy the 3 keys into `.env.local` (see `.env.local.example`)
2. Create a Razorpay account, a subscription Plan (₹699/mo), copy keys into `.env.local`, point a webhook at `/api/razorpay-webhook`
3. Decide the business entity (sole prop vs private ltd) and get the SEBI RA/IA-boundary consult before charging anyone (see plan's compliance section)
4. Pick a domain, deploy to Vercel (`vercel --prod` or GitHub integration), add env vars there too
5. Regenerate real reports through `backtest_kit/report.py` against `public_data_pipeline`'s NSE data, upload HTML to Supabase Storage, replace `lib/data/reports.ts` with a real Supabase query

## Local dev

```
npm install
npm run dev
```

Without `.env.local` filled in, every page works **except** `/login` and
`/dashboard` (they need a real Supabase project).
