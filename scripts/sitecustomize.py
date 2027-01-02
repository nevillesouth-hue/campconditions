"""Loaded by child test processes (PYTHONPATH includes scripts/) so they read shared CSS/JS inline."""
import os

if os.environ.get("CC_TEST_INLINE_SHARED") == "1":
    try:
        import inline_shared_for_tests
        inline_shared_for_tests.install()
    except Exception:
        pass
