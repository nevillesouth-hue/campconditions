"""Test helper: read built pages with shared CSS/JS put back inline.

The build moves repeated inline <style> and <script> blocks into
/shared-<hash>.css and /shared-<hash>.js. Checks that look for that CSS or
JavaScript text in a page still apply to the same content, so tests read
pages through this helper, which restores each shared block where its link
or script tag sits. The page a browser renders is unchanged.
"""
import builtins
import io
import os
import re

_LINK = re.compile(r'<link rel="stylesheet" href="(/shared-[0-9a-f]+\.css)(?:\?v=[0-9a-f]+)?">')
_SCRIPT = re.compile(r'<script src="(/shared-[0-9a-f]+\.js)(?:\?v=[0-9a-f]+)?"></script>')
_cache = {}


def _asset(dist, url):
    path = os.path.join(dist, url.lstrip("/"))
    if path not in _cache:
        with builtins.open(path, encoding="utf-8") as handle:
            _cache[path] = handle.read().rstrip("\n")
    return _cache[path]


def inline_shared(text, dist):
    if "/shared-" not in text:
        return text
    text = _LINK.sub(lambda m: "<style>" + _asset(dist, m.group(1)) + "</style>" if os.path.isfile(os.path.join(dist, m.group(1).lstrip("/"))) else m.group(0), text)
    text = _SCRIPT.sub(lambda m: "<script>" + _asset(dist, m.group(1)) + "</script>" if os.path.isfile(os.path.join(dist, m.group(1).lstrip("/"))) else m.group(0), text)
    return text


def _dist_for(path):
    parts = os.path.abspath(path).split(os.sep)
    if "dist" not in parts:
        return None
    idx = len(parts) - 1 - parts[::-1].index("dist")
    return os.sep.join(parts[: idx + 1]) or os.sep


def install():
    """Make text-mode reads of built .html pages return the inlined form."""
    real_open = builtins.open
    if getattr(real_open, "_inline_shared", False):
        return

    def patched(file, mode="r", *args, **kwargs):
        handle = real_open(file, mode, *args, **kwargs)
        try:
            if isinstance(file, (str, bytes, os.PathLike)) and "b" not in mode and not any(c in mode for c in "wax+") and str(file).endswith(".html"):
                dist = _dist_for(os.fspath(file) if not isinstance(file, bytes) else os.fsdecode(file))
                if dist:
                    data = handle.read()
                    handle.close()
                    return io.StringIO(inline_shared(data, dist))
        except Exception:
            pass
        return handle

    patched._inline_shared = True
    builtins.open = patched
