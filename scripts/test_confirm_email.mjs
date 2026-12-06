import { confirmationMessage } from "../functions/api/subscribe.js";

function fail(message) {
  console.error(message);
  process.exit(1);
}

function stripUrls(text) {
  return String(text || "").replace(/https?:\/\/\S+/g, " ");
}

function wordCount(text) {
  return (stripUrls(text).match(/[A-Za-z0-9']+/g) || []).length;
}

function confirmCount(text) {
  return (String(text || "").match(/\bconfirm\b/gi) || []).length;
}

function visibleHtml(html) {
  return String(html || "").replace(/<title>[\s\S]*?<\/title>/i, " ").replace(/<[^>]+>/g, " ");
}

const unsub = "https://campconditions.au/api/unsubscribe?e=reader%40example.com&t=abc";
const link = "https://campconditions.au/api/confirm?token=abc";
const m = confirmationMessage("https://campconditions.au", link, unsub, ["vic"], "reader@example.com");
const need = ["CampConditions.au", "https://campconditions.au/privacy/", "Unsubscribe"];
const opener = "Someone, hopefully you, asked for the weekly CampConditions digest for Victoria, sent to reader@example.com.";

for (const blob of [m.html, m.text]) {
  for (const bit of need) {
    if (!blob.includes(bit)) fail("missing " + bit);
  }
  if (blob.includes("mailto:campconditions@outlook.com?subject=Unsubscribe")) fail("old mailto unsubscribe");
  if (blob.includes("Victoria digest")) fail("Victoria digest phrasing");
  const lower = blob.toLowerCase();
  for (const banned of ["donate", "donation", "always", "forever"]) {
    if (lower.includes(banned)) fail("banned " + banned);
  }
}

if (!m.text.includes(opener)) fail("opener text");
if (!m.html.includes(opener.replace(/'/g, "&#39;"))) fail("opener html");
if (!m.text.includes(unsub) || !m.html.includes(unsub.replace(/&/g, "&amp;"))) fail("unsubscribe url");
if (!m.html.includes("digest for Victoria") || !m.text.includes("digest for Victoria")) fail("state phrase");
if (!m.html.includes("background:#2f5d3a") || !m.html.includes(">Confirm my subscription</a>")) fail("button");
if (!m.html.includes('src="https://campconditions.au/assets/brand/logo-160.png"') || !m.html.includes('width="56"') || !m.html.includes('height="56"')) fail("logo");
if (m.html.split("api/confirm?token=abc").length < 4) fail("confirm link copies");
if (!m.text.includes("Confirm my subscription:\n" + link)) fail("plain-text button line");
if (!m.text.includes("copy this link into your browser:\n" + link)) fail("plain-text fallback link");
if (m.html.includes("api.resend.com")) fail("resend url in html");

const both = confirmationMessage("https://campconditions.au", link, unsub, ["nsw", "vic"], "reader@example.com");
if (!both.html.includes("digest for Victoria and New South Wales") || both.text.includes("Victoria digest")) fail("two-state phrase");

if (m.headers["List-Unsubscribe"] !== "<" + unsub + ">") fail("List-Unsubscribe");
if (m.headers["List-Unsubscribe-Post"] !== "List-Unsubscribe=One-Click") fail("List-Unsubscribe-Post");

const words = wordCount(m.text);
if (words < 150 || words > 200) fail("word count " + words);
const textConfirms = confirmCount(stripUrls(m.text));
const htmlConfirms = confirmCount(stripUrls(visibleHtml(m.html)));
if (textConfirms > 2 || htmlConfirms > 2) {
  fail("confirm count text=" + textConfirms + " html=" + htmlConfirms);
}

const noEmail = confirmationMessage("https://campconditions.au", link, unsub, ["vic"], "");
if (!noEmail.text.includes("Someone, hopefully you, asked for the weekly CampConditions digest for Victoria.")) fail("no-email opener");
if (noEmail.text.includes("sent to")) fail("no-email must omit sent to");

import { confirmReplyTo, confirmationSendBody, onRequestPost } from "../functions/api/subscribe.js";

if (confirmReplyTo() !== "campconditions@outlook.com" || confirmReplyTo({}) !== "campconditions@outlook.com" || confirmReplyTo({ CONFIRM_REPLY_TO: "" }) !== "campconditions@outlook.com") fail("reply-to defaults when unset");
if (confirmReplyTo({ CONFIRM_REPLY_TO: "not-an-email" }) !== "campconditions@outlook.com") fail("reply-to defaults when invalid");
if (confirmReplyTo({ CONFIRM_REPLY_TO: "campconditions@outlook.com" }) !== "campconditions@outlook.com") fail("reply-to keeps the default when set to it");
if (confirmReplyTo({ CONFIRM_REPLY_TO: "other@example.com" }) !== "other@example.com") fail("CONFIRM_REPLY_TO overrides the default");

const baseSend = {
  from: "CampConditions.au <digest@mail.campconditions.au>",
  to: ["reader@example.com"],
  subject: "Confirm your CampConditions.au digest",
  html: m.html,
  text: m.text,
  headers: m.headers,
};
const defaultBody = confirmationSendBody({ ...baseSend, replyTo: confirmReplyTo({}) });
if (defaultBody.reply_to !== "campconditions@outlook.com") fail("payload uses the default reply_to");
if (defaultBody.from !== baseSend.from || defaultBody.subject !== baseSend.subject) fail("from and subject must stay the same");
if (defaultBody.headers["List-Unsubscribe"] !== m.headers["List-Unsubscribe"]) fail("headers must stay the same");
const overrideBody = confirmationSendBody({ ...baseSend, replyTo: confirmReplyTo({ CONFIRM_REPLY_TO: "other@example.com" }) });
if (overrideBody.reply_to !== "other@example.com") fail("payload reply_to when override is set");
if (overrideBody.from !== baseSend.from || overrideBody.subject !== baseSend.subject) fail("from and subject must stay the same with override");

const sendEnv = {
  RESEND_API_KEY: "test",
  CONFIRM_SECRET: "secret-secret-secret",
  FROM_EMAIL: "CampConditions.au <digest@mail.campconditions.au>",
  SITE_URL: "https://campconditions.au",
  RESEND_SEGMENT_ID: "seg",
  SIGNUP_OPEN_WA: "1",
  RESEND_TOPIC_WA_ID: "wa-topic",
};

async function postedPayload(env) {
  const payloads = [];
  globalThis.fetch = async (_url, init) => {
    payloads.push(JSON.parse(init.body));
    return new Response(JSON.stringify({ id: "e1" }), { status: 200 });
  };
  const res = await onRequestPost({
    request: new Request("https://campconditions.au/api/subscribe", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ email: "reader@example.com", states: ["wa"], choose_states: "1" }),
    }),
    env,
  });
  if (res.status !== 200) fail("subscribe status " + res.status);
  return payloads[0];
}

const without = await postedPayload(sendEnv);
if (!without || without.reply_to !== "campconditions@outlook.com") fail("send uses default reply_to when CONFIRM_REPLY_TO is unset");
if (without.from !== sendEnv.FROM_EMAIL || without.subject !== "Confirm your CampConditions.au digest") fail("from/subject unchanged with default reply-to");
if (!without.headers || without.headers["List-Unsubscribe-Post"] !== "List-Unsubscribe=One-Click") fail("List-Unsubscribe headers still sent");

const withReply = await postedPayload({ ...sendEnv, CONFIRM_REPLY_TO: "other@example.com" });
if (!withReply || withReply.reply_to !== "other@example.com") fail("send uses CONFIRM_REPLY_TO override");
if (withReply.from !== sendEnv.FROM_EMAIL || withReply.subject !== "Confirm your CampConditions.au digest") fail("from/subject unchanged with override");
