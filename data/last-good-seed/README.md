# Seed copies for sources with a last good copy

A file here is a last resort for a source listed in `LAST_GOOD_SOURCES` in `scripts/build.py`.
The build uses it only when the live fetch fails after its retries and the Actions cache
(`data/.last-good`) has no usable copy. It is named after the SHA-256 of the exact request URL,
holds `{"url", "fetched", "doc"}`, and is ignored if its `url` does not match the request.

`<sha256>.json` here is the NPWS Visitor Area camping layer (730 camping areas, 10 Dec 2026).

To refresh it: after a successful build, copy `data/.last-good/<sha256>.json` over the file here
(same name). It is safe to leave it as is; a stale seed is only ever used when both the live
layer and the cache fail, and the build then says so in its log and in status.json `sources`.
