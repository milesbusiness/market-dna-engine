// RETIRED: billing is now TradePlatform's, not this site's. This route is kept only for reference and is not wired to any live Razorpay account.
// Creates a Razorpay subscription for the signed-in user and returns the
// hosted checkout URL to redirect them to. Ported from TradePlatform's
// working billing.py/razorpay.py (backend/app/api/v1/endpoints/billing.py,
// backend/app/services/razorpay.py) — ARCHITECTURE.md documents that
// integration as complete and running there; this is the same pattern
// adapted to this site's simpler single-tier plan (RAZORPAY_PLAN_ID, not
// per-tier plan IDs) and Supabase instead of its own Postgres+SQLAlchemy.
//
// Needs RAZORPAY_KEY_ID / RAZORPAY_KEY_SECRET / RAZORPAY_PLAN_ID set once
// the Razorpay account and a subscription plan exist — this route is ready
// to use the moment those do, nothing else to build.
import { NextResponse } from "next/server";
import { createClient as createServerClient } from "@/lib/supabase/server";
import { createClient as createServiceClient } from "@supabase/supabase-js";

const RAZORPAY_BASE = "https://api.razorpay.com/v1";

export async function POST() {
  // Cookie-bound client: only to find out who's signed in.
  const supabase = await createServerClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    return NextResponse.json({ error: "sign in first" }, { status: 401 });
  }

  const planId = process.env.RAZORPAY_PLAN_ID;
  if (!planId) {
    return NextResponse.json(
      { error: "RAZORPAY_PLAN_ID not configured yet — create the plan in the Razorpay dashboard first." },
      { status: 500 }
    );
  }

  const auth = Buffer.from(
    `${process.env.RAZORPAY_KEY_ID}:${process.env.RAZORPAY_KEY_SECRET}`
  ).toString("base64");

  const rzRes = await fetch(`${RAZORPAY_BASE}/subscriptions`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Basic ${auth}`,
    },
    body: JSON.stringify({
      plan_id: planId,
      total_count: 12, // 12 billing cycles, matches TradePlatform's default
      quantity: 1,
      customer_notify: 1,
      notify_info: { notify_email: user.email },
      notes: { user_id: user.id },
    }),
  });

  if (!rzRes.ok) {
    const errBody = await rzRes.text();
    console.error("razorpay_create_subscription_failed", rzRes.status, errBody);
    return NextResponse.json({ error: "Could not create subscription with Razorpay." }, { status: 502 });
  }

  const rzSub = await rzRes.json();

  // Service-role client for the write: the subscriptions table's RLS only
  // permits the service role to write (the webhook and this route are the
  // only two places that should ever create/modify a row), never the
  // signed-in user's own cookie-bound client.
  const serviceClient = createServiceClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.SUPABASE_SERVICE_ROLE_KEY!
  );

  // Upsert so re-subscribing after a cancellation reuses the row rather
  // than violating the unique razorpay_subscription_id constraint on a
  // stale one.
  await serviceClient.from("subscriptions").upsert(
    {
      user_id: user.id,
      razorpay_subscription_id: rzSub.id,
      is_active: false, // flips true only when the webhook confirms the first charge
    },
    { onConflict: "user_id" }
  );

  return NextResponse.json({
    subscription_id: rzSub.id,
    short_url: rzSub.short_url, // Razorpay's hosted checkout page — redirect the user here
  });
}
