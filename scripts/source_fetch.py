"""Fetch one source with a few retries and, for boundary-style layers, a last good copy.

Used by scripts/build.py. Kept separate so the retry and fallback rules can be tested
without running a build.

- A transient failure (HTTP 5xx, 408, 429, a timeout, a dropped connection, an
  unreadable body, or an ArcGIS error body with a 5xx code) is retried, with a short
  wait, up to `attempts` times in total. Anything else (a 404, bad JSON that is not a
  truncation) fails at once.
- If every attempt fails and the source is allowed a last good copy, the most recent
  saved copy is used, the source is marked ok false with a "fallback" note in
  status.json, and a warning is printed.
- With no saved copy the result is None, exactly as before, so the build's checks for
  an empty core source still block the deploy.
"""
import http.client
import json
import socket
import ssl
import sys
import time
import urllib.error

import urllib.parse


def npws_visitor_areas_url(base, subtype, offset=0):
    """The query URL for one page of the NPWS Visitor Area camping layer.

    build.py requests this URL, and the committed seed copy is looked up by it, so both
    use this one function. Changing a parameter here changes the seed's file name: refresh
    the seed (see data/last-good-seed/README.md) in the same change.
    """
    query = urllib.parse.urlencode({
        "where": f"SubtypeCD={int(subtype)}",
        "outFields": "OBJECTID,SubtypeCD,SAPEquipID,SAPFLID,AssetName,AssetType,AssetStyle",
        "returnGeometry": "true",
        "outSR": "4326",
        "f": "json",
        "resultOffset": str(offset),
        "resultRecordCount": "5000",
    })
    return base.rstrip("/") + "/query?" + query


# Wait before each retry, in seconds: a short pause, then a longer one.
DEFAULT_BACKOFF = (5, 15)


class ServiceError(ValueError):
    """An HTTP 200 whose JSON body is an error (ArcGIS does this)."""

    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def is_transient(exc):
    """True for failures that usually clear on their own."""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code >= 500 or exc.code in (408, 429)
    if isinstance(exc, urllib.error.URLError):
        return True
    if isinstance(exc, (TimeoutError, socket.timeout, ConnectionError, http.client.HTTPException, ssl.SSLError)):
        return True
    if isinstance(exc, ServiceError):
        return exc.code is None or int(exc.code) >= 500 or int(exc.code) in (408, 429)
    # An HTML error page or a cut-off body instead of JSON.
    return isinstance(exc, json.JSONDecodeError)


def call_with_retry(func, attempts=1, backoff=DEFAULT_BACKOFF, sleep=None, label="source"):
    """Run func(); retry transient failures. Returns (result, retries_used). Raises the last error."""
    attempts = max(1, int(attempts))
    for index in range(attempts):
        try:
            return func(), index
        except Exception as exc:
            if index + 1 >= attempts or not is_transient(exc):
                exc.retries_used = index
                raise
            wait = backoff[min(index, len(backoff) - 1)] if backoff else 0
            print(f"WARN {label} {str(exc)[:120]}; retry {index + 1} of {attempts - 1} in {wait}s", file=sys.stderr)
            (sleep or time.sleep)(wait)


def fetch_json(name, url, timeout, *, read, src, stamp, last_good=False, use_copy=None, save=None, load=None,
               attempts=1, backoff=DEFAULT_BACKOFF, sleep=None, valid=None):
    """Fetch and parse JSON. Records the outcome in src[name] and returns the document or None.

    read(url, timeout) returns bytes. With last_good true, an error body is a failure and each
    good response is saved with save(url, doc). When every attempt fails, load(url) ->
    (doc, fetched) supplies the saved copy if use_copy is true (it defaults to last_good).
    valid(url, doc), when given, must return true for a usable response. An HTTP 200 that is
    not usable (for example a layer answering with no features) is treated like a 503: it is
    retried, never saved as a good copy, and falls back to the saved copy.
    """
    if use_copy is None:
        use_copy = last_good
    def once():
        doc = json.loads(read(url, timeout))
        if last_good and isinstance(doc, dict) and doc.get("error"):
            err = doc.get("error")
            code = err.get("code") if isinstance(err, dict) else None
            raise ServiceError(f"service error: {str(err)[:150]}", code)
        if valid is not None and not valid(url, doc):
            raise ServiceError("empty or unusable response")
        return doc

    try:
        doc, retries = call_with_retry(once, attempts, backoff, sleep, name)
        if last_good and save:
            save(url, doc)
        src[name] = {"ok": True, "url": url, "fetched": stamp}
        if retries:
            src[name]["retries"] = retries
        return doc
    except Exception as exc:
        src[name] = {"ok": False, "url": url, "error": str(exc)[:200]}
        retries = getattr(exc, "retries_used", 0)
        if retries:
            src[name]["retries"] = retries
        print("WARN", name, exc, file=sys.stderr)
        if use_copy and load:
            doc, fetched = load(url)
            if doc is not None:
                src[name]["fallback"] = "last good boundary copy fetched " + fetched
                print(f"WARN {name}: using last good boundary copy fetched {fetched}", file=sys.stderr)
                return doc
            print(f"WARN {name}: no last good copy to fall back on", file=sys.stderr)
        return None
