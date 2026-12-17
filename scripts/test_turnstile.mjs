// Turnstile is enforced on the three email-sending forms when TURNSTILE_SECRET_KEY is set.
import { verifyTurnstile, SITEVERIFY_URL, turnstileEnabled } from "../functions/_lib/turnstile.js";
import { onRequestPost as subscribe } from "../functions/api/subscribe.js";
import { onRequestPost as unsubRequest } from "../functions/api/unsubscribe-request.js";
import { onRequestPost as waitlist } from "../functions/api/trip-check-waitlist.js";
import { clearRateLimits, setTripCheckEnabledForTests } from "../functions/_lib/trip-check.js";

let failed = 0;
const check = (cond, msg) => { if (!cond) { failed++; console.error("FAIL", msg); } };
const SECRET = "test-turnstile-secret";
const base = { RESEND_API_KEY: "test", CONFIRM_SECRET: "secret-secret-secret", FROM_EMAIL: "CampConditions.au <digest@mail.campconditions.au>", SITE_URL: "https://campconditions.au", RESEND_SEGMENT_ID: "seg" };
const kv = { store: new Map(), async get(k) { return this.store.get(k) ?? null; }, async put(k, v) { this.store.set(k, v); }, async list() { return { keys: [], list_complete: true }; } };

let calls = [];
// Mock: siteverify succeeds only for token "good"; Resend always accepts.
globalThis.fetch = async (url, init) => {
  calls.push(String(url));
  if (String(url) === SITEVERIFY_URL) {
    const form = init.body;
    const ok = form.get("secret") === SECRET && form.get("response") === "good";
    return new Response(JSON.stringify(ok ? { success: true } : { success: false, "error-codes": ["invalid-input-response"] }), { status: 200 });
  }
  return new Response(JSON.stringify({ id: "e1" }), { status: 200 });
};

const form = (fields) => { const f = new FormData(); for (const [k, v] of Object.entries(fields)) f.append(k, v); return f; };
const req = (path, fields) => new Request("https://campconditions.au" + path, { method: "POST", body: form(fields), headers: { "cf-connecting-ip": "203.0.113.9" } });
const sentMail = () => calls.filter((u) => u.startsWith("https://api.resend.com/emails")).length;

check(!turnstileEnabled({}), "disabled without secret");
check((await verifyTurnstile({}, "", null)).skipped === true, "skipped without secret");
check(!(await verifyTurnstile({ TURNSTILE_SECRET_KEY: SECRET }, "", null)).ok, "missing token rejected");

// While Trip Check is shelved its form answers 410 and sends nothing, whatever the bot check says.
for (const extra of [{}, { "cf-turnstile-response": "good" }]) {
  setTripCheckEnabledForTests(false);
  clearRateLimits();
  calls = [];
  const res = await waitlist({ request: req("/api/trip-check-waitlist", { email: "reader@example.com", consent: "yes", states: "vic", ...extra }), env: { RESEND_API_KEY: "test", FROM_EMAIL: "x <x@mail.campconditions.au>", SITE_URL: "https://campconditions.au", TRIPCHECK_SECRET: "trip-secret-trip", TRIPCHECK_KV: kv, TURNSTILE_SECRET_KEY: SECRET } });
  check(res.status === 410 && sentMail() === 0 && kv.store.size === 0, "trip-check paused: status " + res.status + ", " + sentMail() + " emails sent");
}
// The kept flow, switched on for this test only.
setTripCheckEnabledForTests(true);
const cases = [
  ["subscribe", subscribe, "/api/subscribe", { ...base, TURNSTILE_SECRET_KEY: SECRET }, { email: "reader@example.com" }],
  ["unsubscribe-request", unsubRequest, "/api/unsubscribe-request", { ...base, TURNSTILE_SECRET_KEY: SECRET }, { email: "reader@example.com" }],
  ["trip-check", waitlist, "/api/trip-check-waitlist", { RESEND_API_KEY: "test", FROM_EMAIL: "x <x@mail.campconditions.au>", SITE_URL: "https://campconditions.au", TRIPCHECK_SECRET: "trip-secret-trip", TRIPCHECK_KV: kv, TURNSTILE_SECRET_KEY: SECRET }, { email: "reader@example.com", consent: "yes", states: "vic" }],
];
for (const [name, handler, path, env, fields] of cases) {
  for (const [label, extra, wantStatus, wantMail] of [["no token", {}, 403, 0], ["bad token", { "cf-turnstile-response": "bad" }, 403, 0], ["good token", { "cf-turnstile-response": "good" }, 200, 1]]) {
    clearRateLimits();
    calls = [];
    const res = await handler({ request: req(path, { ...fields, ...extra }), env });
    check(res.status === wantStatus, `${name} ${label}: status ${res.status}, want ${wantStatus}`);
    check(sentMail() === wantMail, `${name} ${label}: ${sentMail()} emails sent, want ${wantMail}`);
  }
  // Without the secret (tests, previews) the form still works.
  clearRateLimits();
  calls = [];
  const plainEnv = { ...env }; delete plainEnv.TURNSTILE_SECRET_KEY;
  const res = await handler({ request: req(path, fields), env: plainEnv });
  check(res.status === 200 && !calls.includes(SITEVERIFY_URL), `${name} without secret`);
}
if (failed) process.exit(1);
console.log("turnstile checks passed");
