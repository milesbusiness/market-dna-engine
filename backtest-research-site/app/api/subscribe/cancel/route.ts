// RETIRED: billing is now TradePlatform's, not this site's. This route is kept only for reference and is not wired to any live Razorpay account.
// Cancel the signed-in user's subscription at the end of the current
// billing period (not immediately — they keep access they already paid
// for). Ported from TradePlatform's billing.py cancel_subscription route.
import { NextResponse } from "next/server";
import { createClient } from "@/lib/supabase/server";

const RAZORPAY_BASE = "https://api.razorpay.com/v1";

export async function POST() {
  const supabase = await createClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    return NextResponse.json({ error: "sign in first" }, { status: 401 });
  }

  const { data: sub } = await supabase
    .from("subscriptions")
    .select("razorpay_subscription_id")
    .eq("user_id", user.id)
    .single();

  if (!sub?.razorpay_subscription_id) {
    return NextResponse.json({ error: "No active subscription to cancel." }, { status: 400 });
  }

  const auth = Buffer.from(
    `${process.env.RAZORPAY_KEY_ID}:${process.env.RAZORPAY_KEY_SECRET}`
  ).toString("base64");

  const rzRes = await fetch(
    `${RAZORPAY_BASE}/subscriptions/${sub.razorpay_subscription_id}/cancel`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Basic ${auth}`,
      },
      body: JSON.stringify({ cancel_at_cycle_end: 1 }),
    }
  );

  if (!rzRes.ok) {
    const errBody = await rzRes.text();
    console.error("razorpay_cancel_failed", rzRes.status, errBody);
    return NextResponse.json({ error: "Could not cancel subscription with Razorpay." }, { status: 502 });
  }

  // is_active stays true until the current period actually ends — the
  // webhook's subscription.cancelled/expired event flips it false, same as
  // TradePlatform's pattern (billing.py sets plan back to FREE only on
  // that webhook event, not on this request).
  return NextResponse.json({
    detail: "Subscription will cancel at the end of the current billing period.",
  });
}
