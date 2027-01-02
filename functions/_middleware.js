// Cloudflare Pages `_headers` applies to every host that serves this deployment.
// campconditions.au must stay indexable, so the duplicate-host rule lives here
// and only matches *.pages.dev (the project host and preview hosts).
// Preview URLs stay reachable. The response body is left alone, including the
// Cloudflare Web Analytics beacon.

import { CAMP_REDIRECTS } from "./_lib/camp-redirects.js";

const NOINDEX = "noindex, nofollow";

export function pagesDevHost(hostname) {
  const host = String(hostname || "").trim().toLowerCase().replace(/:\d+$/, "");
  return host.endsWith(".pages.dev");
}

export function robotsHeaderForHost(hostname) {
  return pagesDevHost(hostname) ? NOINDEX : "";
}

// Security headers for every response. Static files also get these from the
// generated _headers (scripts/build.py SECURITY_HEADERS); this covers the pages the
// Functions render (confirm, unsubscribe, Trip Check). Keep the two lists the same:
// scripts/test.py compares them. The CSP is report-only: it is NOT enforced.
export const SECURITY_HEADERS = {
  "X-Frame-Options": "DENY",
  "X-Content-Type-Options": "nosniff",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=(), accelerometer=(), gyroscope=(), magnetometer=()",
  "Content-Security-Policy-Report-Only": "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://challenges.cloudflare.com https://static.cloudflareinsights.com; style-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com; img-src 'self' data: https://cdnjs.cloudflare.com https://tile.openstreetmap.org https://*.tile.openstreetmap.org; font-src 'self'; connect-src 'self' https://cloudflareinsights.com https://challenges.cloudflare.com; frame-src https://challenges.cloudflare.com; frame-ancestors 'none'; form-action 'self'; base-uri 'self'; object-src 'none'",
};

export function headersToAdd(hostname, existing) {
  const out = {};
  for (const [name, value] of Object.entries(SECURITY_HEADERS)) {
    if (!existing || !existing.has(name)) out[name] = value;
  }
  const tag = robotsHeaderForHost(hostname);
  if (tag) out["X-Robots-Tag"] = tag;
  return out;
}

export async function onRequest(context) {
  const response = await context.next();
  if (response.status === 404 && (context.request.method === "GET" || context.request.method === "HEAD")) {
    const url = new URL(context.request.url);
    const target = campRedirectFor(url.pathname);
    if (target) {
      const headers = new Headers({ Location: url.origin + target + url.search });
      const add = headersToAdd(url.hostname, headers);
      for (const [name, value] of Object.entries(add)) headers.set(name, value);
      return new Response(null, { status: 301, headers });
    }
  }
  const add = headersToAdd(new URL(context.request.url).hostname, response.headers);
  if (!Object.keys(add).length) return response;
  try {
    for (const [name, value] of Object.entries(add)) response.headers.set(name, value);
    return response;
  } catch (err) {
    const headers = new Headers(response.headers);
    for (const [name, value] of Object.entries(add)) headers.set(name, value);
    return new Response(response.body, {
      status: response.status,
      statusText: response.statusText,
      headers,
    });
  }
}

// Old camp URLs whose 301 is recorded in _redirects but sits past the first 100
// rules, which is all Cloudflare Pages applies. When the static site answers 404
// for such a URL, send the recorded 301 to the equivalent camp page instead.
export function campRedirectFor(pathname, map = CAMP_REDIRECTS) {
  if (!map || typeof pathname !== "string") return "";
  if (Object.prototype.hasOwnProperty.call(map, pathname)) return map[pathname];
  return "";
}
