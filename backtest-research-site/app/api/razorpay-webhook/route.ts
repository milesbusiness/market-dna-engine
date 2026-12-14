// RETIRED: billing is now TradePlatform's, not this site's. This route is kept only for reference and is not wired to any live Razorpay account.
// Razorpay subscription webhook — the entire billing integration per the
// plan: one endpoint flips an `is_active` boolean in Supabase's
// `subscriptions` table on charge/cancel events. Verify the signature
// before trusting anything in the payload.
import crypto from "crypto";
import { NextRequest, NextResponse } from "next/server";
import { createClient } from "@supabase/supabase-js";

export async function POST(req: NextRequest) {
  const rawBody = await req.text();
  const signature = req.headers.get("x-razorpay-signature") ?? "";

  const expected = crypto
    .createHmac("sha256", process.env.RAZORPAY_WEBHOOK_SECRET!)
    .update(rawBody)
    .digest("hex");

  // Constant-time comparison — a plain !== leaks timing information an
  // attacker could use to forge a valid signature byte-by-byte (the same
  // reason TradePlatform's equivalent Python service uses hmac.compare_digest
  // rather than ==; see app/services/razorpay.py there).
  const sigBuf = Buffer.from(signature);
  const expectedBuf = Buffer.from(expected);
  const signatureValid =
    sigBuf.length === expectedBuf.length && crypto.timingSafeEqual(sigBuf, expectedBuf);

  if (!signatureValid) {
    return NextResponse.json({ error: "invalid signature" }, { status: 400 });
  }

  const event = JSON.parse(rawBody);
  const supabase = createClient(
    process.env.NEXT_PUBLIC_SUPABASE_URL!,
    process.env.SUPABASE_SERVICE_ROLE_KEY! // service role: bypasses RLS, server-only
  );

  const subscriptionEntity = event.payload?.subscription?.entity;
  if (!subscriptionEntity) {
    return NextResponse.json({ ok: true }); // event type we don't act on
  }

  const razorpaySubscriptionId: string = subscriptionEntity.id;
  const isActive = event.event === "subscription.charged" || subscriptionEntity.status === "active";
  const isCancelled = event.event === "subscription.cancelled" || subscriptionEntity.status === "cancelled";

  await supabase
    .from("subscriptions")
    .update({ is_active: isActive && !isCancelled })
    .eq("razorpay_subscription_id", razorpaySubscriptionId);

  // Audit log, ported from TradePlatform's PaymentEvent table — needed for
  // support/debugging ("why does this user say they paid but aren't
  // unlocked") since the subscriptions row only keeps the current state,
  // not history. Best-effort: never fail the webhook response over this.
  const paymentEntity = event.payload?.payment?.entity;
  await supabase.from("payment_events").insert({
    razorpay_subscription_id: razorpaySubscriptionId,
    event_type: event.event,
    razorpay_event_id: event.id ?? null,
    razorpay_payment_id: paymentEntity?.id ?? null,
    amount_inr: paymentEntity?.amount ? paymentEntity.amount / 100 : null,
    raw_payload: event,
  }).then(({ error }) => {
    if (error) console.error("payment_events insert failed", error);
  });

  return NextResponse.json({ ok: true });
}
