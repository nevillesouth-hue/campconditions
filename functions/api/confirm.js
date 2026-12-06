// Double opt-in, step 2. Creates the Resend contact only after the signed link is clicked.
// Returns 503 "Sign-ups open soon" unless RESEND_API_KEY, CONFIRM_SECRET, FROM_EMAIL, SITE_URL and RESEND_SEGMENT_ID are all set.
// Contact API (segments, not the old audiences API):
//   POST  /contacts                          { email, unsubscribed: false, properties, topics? }
//   PATCH /contacts/{email}/topics           bare array [{ id, subscription: "opt_in" }] for the chosen states only
//   POST  /contacts/{email}/segments/{id}    no body (ALL segment, plus legacy state segments while SIGNUP_WRITE_LEGACY_SEGMENTS=1)
// A sending-only key can send the confirmation email but cannot create contacts (401 restricted_api_key).
import { readToken, signupsReady, makeUnsubscribeToken, chosenStates, heldSignupStates, statePhrase, oneListMode, legacySegmentWrite, topicPlan, topicId, allSegmentId, legacySegmentId, STATE_ORDER } from "../_lib/token.js";
import { sitePage as page, buttonPage } from "../_lib/page.js";
import { confirmShareExtras } from "../_lib/share-click.js";

const soon = () => new Response("Sign-ups open soon", { status: 503, headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store" } });

// Resend "Queensland digest" segment. A segment id is not a secret (it only works with the API key).
// RESEND_SEGMENT_QLD_ID overrides it when set on the Pages project.
// Confirm no longer uses this as the fallback when RESEND_SEGMENT_QLD_ID is unset.
// Unsubscribe still removes it in that case.
export const QLD_SEGMENT_ID = "2488900b-f026-44e8-9d74-098d38ef3468";
// All-subscribers segment used when a Queensland confirm has no RESEND_SEGMENT_QLD_ID.
// RESEND_SEGMENT_ALL_ID overrides it. A segment id is not a secret.
export const ALL_SEGMENT_FALLBACK = "0b7dd9b9-7cfc-47e3-86fe-51bcf0e56235";

export function qldSegmentId(env) {
  return legacySegmentId(env, "qld");
}

export function segmentPath(email, segmentId) {
  return `/contacts/${encodeURIComponent(email)}/segments/${encodeURIComponent(segmentId)}`;
}

export function failureMessage(result) {
  const name = String(result?.data?.name || "");
  const message = String(result?.data?.message || "");
  if (name === "restricted_api_key" || /only send emails/i.test(message)) {
    return "We couldn't confirm you because the email key on this site can send mail but cannot save contacts. Email <a href=\"mailto:campconditions@outlook.com\">campconditions@outlook.com</a> and we'll add you.";
  }
  return "We couldn't add you just now. Please try the link again later, or email <a href=\"mailto:campconditions@outlook.com\">campconditions@outlook.com</a>.";
}

async function resend(env, path, method, body, doFetch) {
  const headers = { authorization: `Bearer ${env.RESEND_API_KEY}` };
  const init = { method, headers };
  if (body !== undefined) {
    headers["content-type"] = "application/json";
    init.body = JSON.stringify(body);
  }
  const res = await doFetch(`https://api.resend.com${path}`, init);
  const data = await res.json().catch(() => ({}));
  return { ok: res.ok, status: res.status, data };
}

// States saved on an existing contact's `states` property, in STATE_ORDER, then any slug
// this code does not know (kept so a later write never removes it). Closed states (SA, TAS, WA,
// NT while their flag is off) are kept too: this reads what is stored, it is not an enrol check.
// A failed lookup or an unknown shape gives []. syncStates does not write after a failed lookup.
function storedList(raw) {
  const list = Array.isArray(raw) ? raw : String(raw == null ? "" : raw).split(/[,\s]+/);
  const have = [];
  for (const item of list) {
    const slug = String(item || "").trim().toLowerCase();
    if (slug && !have.includes(slug)) have.push(slug);
  }
  return have;
}

// Union of state lists. Known slugs come out in STATE_ORDER, unknown ones after, in first-seen order.
export function mergeStates(...lists) {
  const have = [];
  for (const raw of lists) for (const slug of storedList(raw)) if (!have.includes(slug)) have.push(slug);
  return [...STATE_ORDER.filter((slug) => have.includes(slug)), ...have.filter((slug) => !STATE_ORDER.includes(slug))];
}

export function existingStates(result) {
  if (!result || !result.ok) return [];
  const data = result.data || {};
  const props = data.properties || (data.data && data.data.properties) || {};
  let raw = props.states;
  if (raw && typeof raw === "object" && !Array.isArray(raw)) raw = raw.value;
  return mergeStates(raw);
}

// States the contact is opted in to by topic. The digest send filters on topics, so this is the
// truth for who gets which digest. Reads GET /contacts/{email}/topics: { data: [{ id, subscription }] }.
export function topicOptedStates(result, env) {
  if (!result || !result.ok) return [];
  const data = result.data || {};
  const rows = Array.isArray(data) ? data : Array.isArray(data.data) ? data.data : Array.isArray(data.topics) ? data.topics : [];
  const optedIds = new Set(rows.filter((row) => row && row.subscription === "opt_in").map((row) => String(row.id || "")));
  const found = [];
  for (const slug of STATE_ORDER) {
    const ids = [topicId(env, slug), LIVE_TOPIC_IDS[slug]].filter(Boolean);
    if (ids.some((id) => optedIds.has(id))) found.push(slug);
  }
  return found;
}

// Segment ids this confirmation would touch. South Australia, Tasmania, Western Australia and the Northern Territory are topic-only.
// A request that names only closed states does not fall back to the Victoria segment.
// No chosen state follows sign-up (signupChoice): Victoria. It does not join the deleted Queensland segment.
export function segmentPlan(env, states, recordStates) {
  const picked = chosenStates(states, env);
  const held = heldSignupStates(states, env);
  const sa = { send: false, reason: "not_used", segmentId: "", calledResend: false };
  if (!picked.length && held.length) return { enrol: [], refuse: "not_open", segmentIds: [], sa, allInsteadOfQld: false };
  const want = picked.length ? picked : ["vic"];
  const segmentIds = [];
  if (!recordStates || want.includes("vic")) segmentIds.push(env.RESEND_SEGMENT_ID);
  const nswId = String((env && env.RESEND_SEGMENT_NSW_ID) || "").trim();
  if (recordStates && want.includes("nsw") && nswId) segmentIds.push(nswId);
  const qldConfigured = String(env && env.RESEND_SEGMENT_QLD_ID != null ? env.RESEND_SEGMENT_QLD_ID : "").trim();
  const qldId = qldSegmentId(env);
  // An empty id used to write QLD_SEGMENT_ID. That segment was deleted. "none" and "deleted" still skip the write.
  const allInsteadOfQld = Boolean(recordStates && want.includes("qld") && !qldConfigured);
  if (recordStates && want.includes("qld") && qldId && qldConfigured) segmentIds.push(qldId);
  return { enrol: want, refuse: "", segmentIds, sa, allInsteadOfQld };
}

function notOpen() {
  return { ok: false, status: 400, data: { name: "signup_not_open", message: "Those digests are not open. No address was added." } };
}

// Resend state topics (private, opt_out). The digests send with topic_id, so a contact
// that is in a segment but not opted in to its state topic gets no digest.
// Topic ids are not secrets. RESEND_TOPIC_<STATE>_ID overrides each one when set.
// SA, TAS, WA and NT have no built-in id: they stay topic-env-only and held until opened.
export const LIVE_TOPIC_IDS = {
  vic: "7911f74b-59eb-4c9c-ba63-e6c8f344d6f7",
  nsw: "166c5fbd-9691-4dbc-9b62-b6c600b0e076",
  qld: "268e2f38-88e7-4d84-8e35-b6a05823100c",
};

// Topics this confirmation opts into. Never opt_out. Only the chosen open states.
export function chosenTopicOptIns(env, slugs) {
  const topics = [];
  for (const slug of slugs) {
    const id = topicId(env, slug) || LIVE_TOPIC_IDS[slug] || "";
    if (!id) continue;
    topics.push({ id, subscription: "opt_in" });
  }
  return topics;
}

async function patchTopics(env, email, doFetch, topics) {
  if (!topics.length) return { ok: true, status: 200, data: {} };
  // The body is a bare array of { id, subscription } (Resend REST and SDK). A { topics } wrapper is rejected.
  const opted = await resend(env, `/contacts/${encodeURIComponent(email)}/topics`, "PATCH", topics, doFetch);
  if (!opted.ok && opted.status !== 409) return opted;
  return { ...opted, ok: true };
}

async function addAllSegment(env, email, doFetch) {
  const allId = allSegmentId(env);
  if (!allId) return { ok: true, status: 200, data: {}, skipped: true };
  const added = await resend(env, segmentPath(email, allId), "POST", undefined, doFetch);
  if (!added.ok && added.status !== 409) return added;
  return { ...added, ok: true };
}

// Queensland confirm with no segment id. Joins the all-subscribers segment and does not add a topic.
async function addFallbackAllSegment(env, email, doFetch) {
  const allId = allSegmentId(env) || ALL_SEGMENT_FALLBACK;
  const added = await resend(env, segmentPath(email, allId), "POST", undefined, doFetch);
  if (!added.ok && added.status !== 409) return added;
  return { ...added, ok: true };
}

// Legacy segment writes. 404 means that segment is already gone, so the confirm continues.
async function addLegacySegments(env, email, doFetch, segmentIds, created) {
  const ids = (segmentIds || []).filter(Boolean);
  if (!ids.length) return { ok: true, status: 200, data: created.data || {} };
  let added = created;
  for (const id of ids) {
    added = await resend(env, segmentPath(email, id), "POST", undefined, doFetch);
    if (!added.ok && added.status !== 409 && added.status !== 404) return added;
  }
  return { ok: true, status: added.status, data: added.data || created.data || {} };
}

// Resend allows about 2 requests a second, and a confirm makes several calls in a row, so a
// read can come back 429. Retry the read; a read that still fails is not treated as "no states".
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function resendRead(env, path, doFetch) {
  let out = await resend(env, path, "GET", undefined, doFetch);
  for (let attempt = 1; attempt <= 3 && !out.ok && (out.status === 429 || out.status >= 500); attempt++) {
    await sleep(350 * attempt);
    out = await resend(env, path, "GET", undefined, doFetch);
  }
  return out;
}

// The states write is the one write this code depends on, so it is retried on a 429 as well.
// PATCHing the same value twice is harmless.
async function resendPatchStates(env, path, body, doFetch) {
  let out = await resend(env, path, "PATCH", body, doFetch);
  for (let attempt = 1; attempt <= 3 && !out.ok && out.status === 429; attempt++) {
    await sleep(350 * attempt);
    out = await resend(env, path, "PATCH", body, doFetch);
  }
  return out;
}

// Store the contact's states property. POST /contacts is an upsert: for an email that already
// exists it answers 201 with the existing id (observed in the Resend API log on 6 Dec 2026), not
// 409, so nothing here may depend on the create status. The create body never carries `states`.
// After the create, always read the contact:
//   404                -> a new contact: exactly the chosen states.
//   read still failing -> leave the property as it was. Writing only the new choice would erase
//                         the states that were already there.
//   found              -> the union of its stored property, its opted-in state topics and the
//                         new choice. Subscribing never removes a state.
// If the topic list cannot be read and there is no stored property to extend, the write is
// skipped too: the new choice alone would be a partial value.
// `created` is kept for callers; only its absence of a `states` field matters.
export async function syncStates(env, email, doFetch, want, created) {
  const target = `/contacts/${encodeURIComponent(email)}`;
  const existing = await resendRead(env, target, doFetch);
  let stored;
  if (existing.status === 404) {
    stored = mergeStates(want);
  } else if (!existing.ok) {
    return { ok: false, skipped: "lookup_failed", states: [] };
  } else {
    const topics = await resendRead(env, `${target}/topics?limit=100`, doFetch);
    const had = existingStates(existing);
    if (!topics.ok && !had.length) return { ok: false, skipped: "topics_lookup_failed", states: [] };
    stored = mergeStates(had, topicOptedStates(topics, env), want);
  }
  const written = await resendPatchStates(env, target, { properties: { states: stored.join(",") } }, doFetch);
  return { ok: written.ok, states: stored };
}

// Create the contact, then add them to the segment for each chosen open state.
// 409 means that step already happened. states is stored only when the confirmation
// link named the states. A missing contact property must not undo the signup.
// NSW joins RESEND_SEGMENT_NSW_ID when that variable is set, and is not added to the Victoria segment.
// QLD joins RESEND_SEGMENT_QLD_ID when that variable is set, and is not added to the Victoria segment.
// An empty Queensland segment id joins the all-subscribers segment instead of the deleted Queensland segment.
// That fallback does not add a topic. Only the states already chosen are opted in.
// A Queensland id of none or deleted skips that write. A 404 on a legacy segment does not fail the confirm.
// South Australia, Tasmania, Western Australia and the Northern Territory are topic-only: no segment is created for them.
// When a VIC, NSW or QLD topic id is set, the contact is also opted into that topic.
async function confirmLegacy(env, email, doFetch, states, recordStates) {
  const plan = segmentPlan(env, states, recordStates);
  if (plan.refuse === "not_open") return notOpen();
  const want = plan.enrol;
  const token = env.CONFIRM_SECRET ? await makeUnsubscribeToken(email, env.CONFIRM_SECRET) : "";
  const contact = { email, unsubscribed: false };
  if (token) contact.properties = { unsubscribe_token: token };
  let created = await resend(env, "/contacts", "POST", contact, doFetch);
  if (!created.ok && created.status === 422 && token) {
    created = await resend(env, "/contacts", "POST", { email, unsubscribed: false }, doFetch);
  }
  if (!created.ok && created.status !== 409) return created;
  if (created.status === 409 && token) {
    await resend(env, `/contacts/${encodeURIComponent(email)}`, "PATCH", { properties: { unsubscribe_token: token } }, doFetch);
  }
  if (recordStates) await syncStates(env, email, doFetch, want, created);
  const topics = chosenTopicOptIns(env, want);
  const opted = await patchTopics(env, email, doFetch, topics);
  if (!opted.ok) return opted;
  if (plan.allInsteadOfQld) {
    const added = await addFallbackAllSegment(env, email, doFetch);
    if (!added.ok) return added;
  }
  if (want.some((slug) => slug === "sa" || slug === "tas" || slug === "wa" || slug === "nt")) {
    const added = await addAllSegment(env, email, doFetch);
    if (!added.ok) return added;
  }
  return addLegacySegments(env, email, doFetch, plan.segmentIds, created);
}

function optInTopics(topics) {
  return topics.map((topic) => ({ id: topic.id, subscription: "opt_in" }));
}

// ONE_LIST_MODE on: the contact joins the all-subscribers segment and opts in to
// the chosen state topics. A 409 updates those topics with opt_in only.
// SIGNUP_WRITE_LEGACY_SEGMENTS=1 also writes the old per-state segments.
async function confirmOneList(env, email, doFetch, states, recordStates) {
  const plan = segmentPlan(env, states, recordStates);
  if (plan.refuse === "not_open") return notOpen();
  const want = plan.enrol;
  const planned = topicPlan(env, want);
  const allId = allSegmentId(env);
  const topicOnly = want.length > 0 && want.every((slug) => slug === "sa" || slug === "tas" || slug === "wa" || slug === "nt");
  if (planned.missing.length || !planned.topics.length || (!allId && !topicOnly)) {
    return { ok: false, status: 503, data: { name: "one_list_not_configured", message: "State topics are not configured." } };
  }
  const topicPayload = optInTopics(planned.topics);
  const token = env.CONFIRM_SECRET ? await makeUnsubscribeToken(email, env.CONFIRM_SECRET) : "";
  const contact = { email, unsubscribed: false, topics: topicPayload };
  if (allId) contact.segments = [{ id: allId }];
  if (token) contact.properties = { unsubscribe_token: token };
  let created = await resend(env, "/contacts", "POST", contact, doFetch);
  if (!created.ok && created.status === 422 && token) {
    const retry = { email, unsubscribed: false, topics: topicPayload };
    if (allId) retry.segments = [{ id: allId }];
    created = await resend(env, "/contacts", "POST", retry, doFetch);
  }
  if (!created.ok && created.status !== 409) return created;
  if (created.status === 409 && token) {
    await resend(env, `/contacts/${encodeURIComponent(email)}`, "PATCH", { properties: { unsubscribe_token: token } }, doFetch);
  }
  if (recordStates) await syncStates(env, email, doFetch, want, created);
  if (created.status === 409) {
    const opted = await patchTopics(env, email, doFetch, topicPayload);
    if (!opted.ok) return opted;
    if (allId) {
      const added = await resend(env, segmentPath(email, allId), "POST", undefined, doFetch);
      if (!added.ok && added.status !== 409) return added;
    }
  } else if (want.some((slug) => slug === "sa" || slug === "tas" || slug === "wa" || slug === "nt")) {
    const opted = await patchTopics(env, email, doFetch, topicPayload);
    if (!opted.ok) return opted;
  }
  if (legacySegmentWrite(env)) {
    const legacy = await addLegacySegments(env, email, doFetch, plan.segmentIds, created);
    if (!legacy.ok) return legacy;
  }
  return { ok: true, status: created.status === 409 ? 200 : created.status, data: created.data || {} };
}

export async function confirmSubscription(env, email, doFetch = fetch, states = ["vic"], recordStates = false) {
  if (oneListMode(env)) return confirmOneList(env, email, doFetch, states, recordStates);
  return confirmLegacy(env, email, doFetch, states, recordStates);
}

async function tokenFrom(request) {
  const fromQuery = new URL(request.url).searchParams.get("token");
  if (fromQuery) return fromQuery;
  if (request.method !== "POST") return "";
  const form = await request.formData().catch(() => null);
  return String((form && form.get("token")) || "");
}

// GET only checks the link and shows a button. Nothing is confirmed until the POST.
export async function onRequestGet({ request, env }) {
  try {
    if (!signupsReady(env)) return soon();
    const token = await tokenFrom(request);
    const parsed = await readToken(token, env.CONFIRM_SECRET, env);
    if (!parsed) return page("Link not valid", "That confirmation link is invalid or has expired. Please sign up again.", 400);
    if (parsed.notOpen) return page("Not open yet", "Those digests are not open. No address was added.", 400);
    return buttonPage("Confirm your subscription", `Press the button to confirm the free weekly CampConditions.au digest for ${statePhrase(parsed.states)}.`, "Confirm my subscription", "/api/confirm?token=" + encodeURIComponent(token));
  } catch {
    return page("Could not confirm", failureMessage(null), 503);
  }
}

export async function onRequestPost({ request, env }) {
  try {
    if (!signupsReady(env)) return soon();
    const token = await tokenFrom(request);
    const parsed = await readToken(token, env.CONFIRM_SECRET, env);
    if (!parsed) return page("Link not valid", "That confirmation link is invalid or has expired. Please sign up again.", 400);
    if (parsed.notOpen) return page("Not open yet", "Those digests are not open. No address was added.", 400);
    const result = await confirmSubscription(env, parsed.email, fetch, parsed.states, parsed.explicit);
    if (!result.ok && result.data && result.data.name === "signup_not_open") {
      return page("Not open yet", "Those digests are not open. No address was added.", 400);
    }
    if (!result.ok) return page("Could not confirm", failureMessage(result), 503);
    const extras = confirmShareExtras();
    extras.after = `<p><a href="/summer/">Your free Summer Camp Check Kit: one page of official links for VIC, NSW, NT, QLD, SA, TAS and WA.</a></p>${extras.after}`;
    return page("You're confirmed", `Thanks — you're confirmed for the free weekly CampConditions.au digest for ${statePhrase(parsed.states)}. The first one goes out on Thursday.`, 200, extras);
  } catch {
    return page("Could not confirm", failureMessage(null), 503);
  }
}
