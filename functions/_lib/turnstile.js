// Cloudflare Turnstile server-side check for the forms that send email.
// TURNSTILE_SECRET_KEY is an encrypted Pages secret (production). It is never in the repo.
// When the secret is unset (local tests, preview deployments) the check is skipped, so
// production must keep the secret set. The token is single-use and expires after 300 s.
export const TURNSTILE_FIELD = "cf-turnstile-response";
export const SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify";

export function turnstileEnabled(env) {
  return Boolean(env && String(env.TURNSTILE_SECRET_KEY || "").trim());
}

export function tokenFromForm(form) {
  if (!form || typeof form.get !== "function") return "";
  return String(form.get(TURNSTILE_FIELD) || "").trim();
}

export function tokenFromJson(body) {
  if (!body || typeof body !== "object") return "";
  return String(body[TURNSTILE_FIELD] || body.turnstile || "").trim();
}

// Returns { ok, skipped?, codes? }. Never throws.
export async function verifyTurnstile(env, token, request, doFetch = fetch) {
  if (!turnstileEnabled(env)) return { ok: true, skipped: true };
  const response = String(token || "").trim();
  if (!response || response.length > 2048) return { ok: false, codes: ["missing-input-response"] };
  const body = new FormData();
  body.append("secret", String(env.TURNSTILE_SECRET_KEY).trim());
  body.append("response", response);
  const ip = request && request.headers ? request.headers.get("cf-connecting-ip") : "";
  if (ip) body.append("remoteip", ip);
  try {
    const res = await doFetch(SITEVERIFY_URL, { method: "POST", body });
    const data = await res.json().catch(() => ({}));
    if (data && data.success === true) return { ok: true };
    return { ok: false, codes: Array.isArray(data && data["error-codes"]) ? data["error-codes"] : ["verify-failed"] };
  } catch {
    return { ok: false, codes: ["verify-unreachable"] };
  }
}

export const BOT_CHECK_TITLE = "Please try again";
export const BOT_CHECK_MESSAGE = "We couldn't confirm the form was sent by a person. Please reload the page and try again.";
