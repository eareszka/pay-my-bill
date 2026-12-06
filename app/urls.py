import re
from typing import Any

from flask import current_app, url_for

# The one-tap links (verify, reset, gift answer) carry their token in the path, and a login
# link's ?next= carries it percent-encoded. Tokens are URL-safe base64 with dots, so a match
# stops at a quote or bracket in a message, and /verify/pending and /verify/resend keep their
# names (#342).
_SLASH = "(?:/|%2[fF])"
_URLSAFE_CHAR = "[A-Za-z0-9_.-]"
TOKEN_IN_PATH = re.compile(
    f"(?P<route>{_SLASH}(?:verify|reset|gifts{_SLASH}answer){_SLASH})"
    f"(?!(?:pending|resend)(?!{_URLSAFE_CHAR})){_URLSAFE_CHAR}+"
)


def without_tokens(text: str) -> str:
    """Cut one-tap link tokens out of a path, URL, or log line before it's logged or reported."""
    return TOKEN_IN_PATH.sub(r"\g<route>[token]", text)


def site_url(endpoint: str, **values: Any) -> str:
    """An absolute link built from APP_URL, never the request's Host header (#150).

    Links go into emails and to Stripe, so a forged Host must not steer them.
    """
    base: str = current_app.config["APP_URL"]
    return base.rstrip("/") + url_for(endpoint, **values)
