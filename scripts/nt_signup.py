#!/usr/bin/env python3
"""Northern Territory digest signup. The form is on only when release.signup is true."""
import html

import states

COMING_SOON = "NT weekly email coming soon"


def forms_allowed():
    """On only when release.signup is true, as for Western Australia.

    The Worker is a second lock: it enrols NT only when SIGNUP_OPEN_NT and
    RESEND_TOPIC_NT_ID are both set.
    """
    return states.signup_allowed(states.by_slug("nt"))


def coming_soon_html():
    return f'<p class="muted nt-signup-soon">{html.escape(COMING_SOON)}.</p>'
