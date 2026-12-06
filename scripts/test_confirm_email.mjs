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
