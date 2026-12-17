// Trip Check waitlist, step 2. The signed link shows a button; pressing it (POST) stores the address in TRIPCHECK_KV.
// The key is the lower-cased email, so a second confirmation updates that record and does not add another.
// Nothing is written to Resend here.
import { sitePage as page, buttonPage } from "../_lib/page.js";
import { kvReady, readTripCheck, saveConfirmed, thanksText, tripSecret, tripCheckEnabled, tripCheckPaused } from "../_lib/trip-check.js";

function unavailable() {
  return page("Waitlist unavailable", 'We couldn\'t save your place just now. Please try the link again later, or email <a href="mailto:campconditions@outlook.com">campconditions@outlook.com</a>. Nobody has been charged.', 503);
}

function invalid() {
  return page("Link not valid", 'That confirmation link is invalid or has expired. Please <a href="/trip-check/">join the waitlist</a> again. Nobody has been charged.', 400);
}

// GET only checks the link and shows a button. The address is saved on the POST.
export async function onRequestGet(context) {
  // Shelved (config/trip-check.json): the link is not checked and nothing is stored.
  if (!tripCheckEnabled()) return tripCheckPaused(page);
  return handleConfirmGet(context);
}

async function handleConfirmGet({ request, env }) {
  try {
    if (!tripSecret(env)) return unavailable();
    const token = new URL(request.url).searchParams.get("token") || "";
    const parsed = await readTripCheck(token, tripSecret(env));
    if (!parsed) return invalid();
    return buttonPage("Confirm your place", "Press the button to confirm your place on the Trip Check waitlist. Nobody has been charged.", "Confirm my place", "/api/trip-check-confirm?token=" + encodeURIComponent(token));
  } catch {
    return unavailable();
  }
}

export async function onRequestPost(context) {
  // Shelved (config/trip-check.json): nothing is written to TRIPCHECK_KV.
  if (!tripCheckEnabled()) return tripCheckPaused(page);
  return handleConfirmPost(context);
}

async function handleConfirmPost({ request, env }) {
  try {
    if (!tripSecret(env)) return unavailable();
    const token = new URL(request.url).searchParams.get("token") || "";
    const parsed = await readTripCheck(token, tripSecret(env));
    if (!parsed) return invalid();
    if (!kvReady(env)) return unavailable();
    await saveConfirmed(env.TRIPCHECK_KV, {
      email: parsed.email,
      first_name: parsed.first_name,
      states: parsed.states,
      confirmed_at: new Date().toISOString(),
    });
    return page("You're on the waitlist", thanksText(parsed.email));
  } catch {
    return unavailable();
  }
}
