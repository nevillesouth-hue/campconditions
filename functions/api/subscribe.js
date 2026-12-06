// Double opt-in, step 1. Sends a confirmation email only; nobody is added to the list until they click the link.
// Env (Cloudflare Pages > Settings > Variables & Secrets), all required or this returns 503:
//   RESEND_API_KEY (secret), CONFIRM_SECRET (secret, long random string),
//   FROM_EMAIL = "CampConditions.au <digest@mail.campconditions.au>", SITE_URL e.g. https://campconditions.au,
//   RESEND_SEGMENT_ID
// Confirmation emails set Reply-To to campconditions@outlook.com by default.
// Optional override: CONFIRM_REPLY_TO (a valid email). Invalid or unset values
// keep the default. No Pages setting is required for the default address.
import { makeToken, makeUnsubscribeToken, EMAIL_RE, signupsReady, unsubscribeLink, listUnsubscribeHeaders, chosenStates, heldSignupStates, statePhrase, stateOpen, oneListMode, topicPlan, allSegmentId } from "../_lib/token.js";
import { verifyTurnstile, tokenFromForm, tokenFromJson, BOT_CHECK_TITLE, BOT_CHECK_MESSAGE } from "../_lib/turnstile.js";
import { sitePage as page } from "../_lib/page.js";

const soon = () => new Response("Sign-ups open soon", { status: 503, headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store" } });

function esc(value) {
  return String(value || "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
}

// One-list mode checks that the all-subscribers segment and the chosen topics exist
// before the confirmation email is sent. With the flag off this is a no-op.
export function listEnrolment(env, states) {
  if (!oneListMode(env)) return { mode: "segments", ok: true, topics: [], missing: [], segmentId: "" };
  const plan = topicPlan(env, states);
  const segmentId = allSegmentId(env);
  const open = chosenStates(states, env);
  const topicOnly = open.length > 0 && open.every((slug) => slug === "sa" || slug === "tas" || slug === "wa" || slug === "nt");
  return {
    mode: "topics",
    ok: plan.missing.length === 0 && plan.topics.length > 0 && (Boolean(segmentId) || topicOnly),
    topics: plan.topics,
    missing: plan.missing,
    segmentId,
  };
}

// The longer sentence is only used once South Australia and Tasmania are both open.
function basePickStateMessage(env) {
  if (stateOpen(env, "sa") && stateOpen(env, "tas") && stateOpen(env, "wa")) {
    return "Choose Victoria, New South Wales, Queensland, South Australia, Tasmania, Western Australia, or any mix of them.";
  }
  if (stateOpen(env, "sa") && stateOpen(env, "tas")) {
    return "Choose Victoria, New South Wales, Queensland, South Australia, Tasmania, or any mix of them.";
  }
  if (stateOpen(env, "wa")) {
    return "Choose Victoria, New South Wales, Queensland, Western Australia, or any mix of them.";
  }
  return "Choose Victoria, New South Wales, Queensland, or any mix of them.";
}

// Northern Territory joins the list only while it is open, after New South Wales as on the form.
export function pickStateMessage(env) {
  const base = basePickStateMessage(env);
  if (!stateOpen(env, "nt")) return base;
  return base.replace("New South Wales, ", "New South Wales, Northern Territory, ");
}

// Shared by the handler and tests. Closed slugs are never enrolled.
// A request that names only closed states adds nobody and does not fall back to Victoria.
// env omitted keeps today's hold on South Australia, Tasmania, Western Australia and the ACT.
export function signupChoice(rawStates, choosing, env) {
  if (!choosing) return { ok: true, states: ["vic"], explicit: false, enrol: ["vic"], reason: "" };
  const picked = chosenStates(rawStates, env);
  const held = heldSignupStates(rawStates, env);
  if (!picked.length && held.length) return { ok: false, status: 400, states: [], enrol: [], reason: "not_open" };
  if (!picked.length) return { ok: false, status: 400, states: [], enrol: [], reason: "pick_state" };
  return { ok: true, states: picked, explicit: true, enrol: picked, reason: "" };
}

// Reply-To defaults to campconditions@outlook.com. CONFIRM_REPLY_TO overrides it
// when it is a valid email; otherwise the default is kept.
export const DEFAULT_CONFIRM_REPLY_TO = "campconditions@outlook.com";

export function confirmReplyTo(env) {
  const raw = String((env && env.CONFIRM_REPLY_TO) || "").trim();
  return EMAIL_RE.test(raw) ? raw : DEFAULT_CONFIRM_REPLY_TO;
}

export function confirmationSendBody({ from, to, subject, html, text, headers, replyTo }) {
  const body = { from, to, subject, html, text, headers };
  const reply = String(replyTo || "").trim();
  if (reply) body.reply_to = reply;
  return body;
}

export function confirmationMessage(site, link, unsubscribeUrl, states = ["vic"], email = "", env) {
  const privacy = `${String(site || "").replace(/\/$/, "")}/privacy/`;
  const unsub = unsubscribeUrl || `${String(site || "").replace(/\/$/, "")}/unsubscribe/`;
  const picked = chosenStates(states, env);
  const where = statePhrase(picked.length ? picked : ["vic"]);
  const address = String(email || "").trim();
  const opener = address
    ? `Someone, hopefully you, asked for the weekly CampConditions digest for ${where}, sent to ${address}.`
    : `Someone, hopefully you, asked for the weekly CampConditions digest for ${where}.`;
  const what = "CampConditions is a short Thursday email about campgrounds in the states you choose. Each week it covers weekend weather, fire danger, and official camp closures we know about, drawn from official sources. You'll get one email a week for those states, usually on Thursday morning in Australia. It's a brief read: what's changed, what's closed, and what the weather and fire danger look like for the coming weekend. Conditions can change from one day to the next, so we still ask you to check with the land manager before you travel.";
  const action = "If this was you, use the button below to confirm you'd like those updates. You won't be added to the list until you do, and the link expires in 48 hours.";
  const fallback = "If the button does not work, copy this link into your browser:";
  const ignore = "If this wasn't you, you can ignore this email. You won't be added, and you won't hear from us again about this request.";
  const style = "font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:22px;color:#222222;";
  const small = "font-family:Arial,Helvetica,sans-serif;font-size:12px;line-height:18px;color:#666666;";
  const safeLink = esc(link);
  const button = `<a href="${safeLink}" style="display:inline-block;background:#2f5d3a;color:#ffffff;font-family:Arial,Helvetica,sans-serif;font-size:16px;font-weight:bold;line-height:20px;text-decoration:none;padding:12px 22px;border-radius:8px;">Confirm my subscription</a>`;
  const html = `<!DOCTYPE html><html lang="en-AU"><head><meta charset="utf-8"><title>Confirm your CampConditions.au digest</title></head>
<body style="margin:0;background:#fbfaf6;"><table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:24px 12px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="max-width:600px;background:#ffffff;padding:8px 24px 24px;">
<tr><td style="padding-top:16px;"><img src="https://campconditions.au/assets/brand/logo-160.png" width="56" height="56" alt="CampConditions.au" style="display:block;border:0;"></td></tr>
<tr><td style="${style}font-size:22px;line-height:28px;font-weight:bold;color:#2f5d3a;padding-top:8px;">CampConditions.au</td></tr>
<tr><td style="${style}padding-top:16px;">${esc(opener)}</td></tr>
<tr><td style="${style}padding-top:8px;">${esc(what)}</td></tr>
<tr><td style="${style}padding-top:16px;">${esc(action)}</td></tr>
<tr><td style="padding-top:16px;">${button}</td></tr>
<tr><td style="${small}padding-top:12px;">${esc(fallback)}<br><a href="${safeLink}" style="color:#2f5d3a;word-break:break-all;">${safeLink}</a></td></tr>
<tr><td style="${style}padding-top:16px;">${esc(ignore)}</td></tr>
<tr><td style="${small}padding-top:24px;">CampConditions.au<br><a href="${esc(privacy)}" style="color:#666666;">Privacy</a><br><a href="${esc(unsub)}" style="color:#666666;">Unsubscribe</a></td></tr>
</table></td></tr></table></body></html>`;
  const text = `${opener}\n\n${what}\n\n${action}\n\nConfirm my subscription:\n${link}\n\n${fallback}\n${link}\n\n${ignore}\n\nCampConditions.au\nPrivacy: ${privacy}\nUnsubscribe: ${unsub}\n`;
  return { html, text, headers: listUnsubscribeHeaders(unsub) };
}

// One confirmation email per address per 10-minute UTC bucket. A later submit in a new
// bucket sends a fresh link. Within the same bucket Resend returns 409 and we show
// the normal success page without sending again.
export const CONFIRM_RESEND_MS = 10 * 60 * 1000;

export function confirmSendBucket(now = Date.now()) {
  return Math.floor(Number(now) / CONFIRM_RESEND_MS);
}

export function confirmIdempotencyKey(email, now = Date.now()) {
  return `confirm/${String(email || "").trim().toLowerCase()}/${confirmSendBucket(now)}`;
}

// Resend replies 409 invalid_idempotent_request or concurrent_idempotent_requests when this
// address already has a confirmation email in the current 10-minute bucket.
export function isDuplicateSend(status, data) {
  const name = String((data && data.name) || "");
  return status === 409 && /idempotent/i.test(name);
}

async function readSignup(request) {
  const type = request.headers.get("content-type") || "";
  if (type.includes("application/json")) {
    const body = await request.json().catch(() => ({}));
    const states = body.states;
    return {
      email: String(body.email || "").trim(),
      states: Array.isArray(states) ? states : (states ? String(states).split(",") : []),
      choosing: body.choose_states,
      turnstile: tokenFromJson(body),
    };
  }
  const form = await request.formData();
  return { email: String(form.get("email") || "").trim(), states: form.getAll("states"), choosing: form.get("choose_states"), turnstile: tokenFromForm(form) };
}

export async function onRequestPost({ request, env }) {
  if (!signupsReady(env)) return soon();
  const signup = await readSignup(request);
  const email = signup.email.toLowerCase();
  if (!EMAIL_RE.test(email)) return page("Check that address", "That doesn't look like an email address.", 400);
  if (!(await verifyTurnstile(env, signup.turnstile, request)).ok) return page(BOT_CHECK_TITLE, BOT_CHECK_MESSAGE, 403);
  const choosing = String(signup.choosing || "") === "1";
  const choice = signupChoice(signup.states, choosing, env);
  if (!choice.ok && choice.reason === "not_open") {
    return page("Not open yet", "Those digests are not open. No address was added.", 400);
  }
  if (!choice.ok) return page("Pick a state", pickStateMessage(env), 400);
  const states = choice.states;
  const explicit = choice.explicit;
  if (!listEnrolment(env, states).ok) return soon();
  const token = explicit ? await makeToken(email, env.CONFIRM_SECRET, 60 * 60 * 48, states, env) : await makeToken(email, env.CONFIRM_SECRET);
  const site = String(env.SITE_URL).replace(/\/$/, "");
  const link = `${site}/api/confirm?token=${encodeURIComponent(token)}`;
  const unsub = unsubscribeLink(site, email, await makeUnsubscribeToken(email, env.CONFIRM_SECRET));
  const message = confirmationMessage(env.SITE_URL, link, unsub, states, email, env);
  const res = await fetch("https://api.resend.com/emails", {
    method: "POST",
    headers: {
      authorization: `Bearer ${env.RESEND_API_KEY}`,
      "content-type": "application/json",
      "idempotency-key": confirmIdempotencyKey(email),
    },
    body: JSON.stringify(confirmationSendBody({
      from: env.FROM_EMAIL,
      to: [email],
      subject: "Confirm your CampConditions.au digest",
      html: message.html,
      text: message.text,
      headers: message.headers,
      replyTo: confirmReplyTo(env),
    })),
  });
  if (!res.ok) {
    // The idempotency key is per address and 10-minute bucket, so Resend answers 409 when the
    // same person submits again inside that window (the token inside differs each time). Show
    // the normal success page, not a 502 (Cloudflare replaces a 502 from a function with a
    // bare "error code: 502"). After the bucket rolls over, a new confirmation email is sent.
    const data = await res.json().catch(() => ({}));
    if (isDuplicateSend(res.status, data)) {
      return page("Check your email", "We've sent a confirmation link. You won't be added to the list until you click it.");
    }
    return page("Could not send", "We couldn't send the confirmation email. Please try again later.", 502);
  }
  return page("Check your email", "We've sent a confirmation link. You won't be added to the list until you click it.");
}
