#!/usr/bin/env python3
"""Western Australia digest signup. The form is on only when release.signup is true."""
import html

import states

COMING_SOON = "WA weekly email coming soon"


def forms_allowed():
    return states.signup_allowed(states.by_slug("wa"))


def coming_soon_html():
    return f'<p class="muted wa-signup-soon">{html.escape(COMING_SOON)}.</p>'
