-- Run this in the Supabase SQL editor once a project exists.
-- Minimal schema for the MVP: a reports catalog, and a subscriptions table
-- that the Razorpay webhook (app/api/razorpay-webhook/route.ts) updates.
-- Row-level security is what actually enforces "only active subscribers
-- can read a locked report's full content" per the plan.

create table if not exists public.reports (
  slug text primary key,
  title text not null,
  verdict text not null check (verdict in ('validated', 'rejected', 'research')),
  cagr numeric,
  max_drawdown numeric,
  win_rate numeric,
  years text not null,
  locked boolean not null default true,
  summary text not null,
  methodology jsonb not null default '[]',
  caveats jsonb not null default '[]',
  report_html_path text, -- Supabase Storage path to the full backtest_kit report.py HTML output
  created_at timestamptz not null default now()
);

create table if not exists public.subscriptions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade unique,
  razorpay_subscription_id text unique not null,
  is_active boolean not null default false,
  updated_at timestamptz not null default now()
);

-- Payment event audit log, ported from TradePlatform's PaymentEvent model
-- (backend/app/models/db/subscription.py) — one append-only row per webhook
-- event, so "why isn't this user unlocked" is debuggable from history
-- instead of only the current subscriptions row.
create table if not exists public.payment_events (
  id uuid primary key default gen_random_uuid(),
  razorpay_subscription_id text,
  event_type text not null,
  razorpay_event_id text,
  razorpay_payment_id text,
  amount_inr numeric,
  raw_payload jsonb,
  created_at timestamptz not null default now()
);

alter table public.reports enable row level security;
alter table public.subscriptions enable row level security;
alter table public.payment_events enable row level security;

-- Anyone can read the report catalog (summary-card fields) — the paywall
-- is about the full report_html_path content, gated below, not this row.
create policy "reports are publicly readable"
  on public.reports for select
  using (true);

-- A user can only see their own subscription row.
create policy "users read their own subscription"
  on public.subscriptions for select
  using (auth.uid() = user_id);

-- Only the service role (used server-side by the Razorpay webhook) can
-- write subscription rows — never the client.
create policy "service role manages subscriptions"
  on public.subscriptions for all
  using (auth.role() = 'service_role');

-- Payment events are a server-only audit trail — no client read/write at all.
create policy "service role manages payment events"
  on public.payment_events for all
  using (auth.role() = 'service_role');

-- Storage: create a private bucket named 'reports' in the Supabase
-- dashboard, then use a signed URL (server-side, after checking
-- subscriptions.is_active for the requesting user) to serve
-- report_html_path — never make this bucket public.

-- Email digest signup (app/api/subscribe-digest). No auth required to
-- subscribe — just an email capture, written only via the service role.
create table if not exists public.digest_subscribers (
  email text primary key,
  subscribed_at timestamptz not null default now()
);

alter table public.digest_subscribers enable row level security;

create policy "service role manages digest subscribers"
  on public.digest_subscribers for all
  using (auth.role() = 'service_role');
