import re
from typing import Any

from flask import current_app, url_for

# The one-tap links (verify, reset, gift answer) carry their token in the path.
TOKEN_IN_PATH = re.compile(r"/(verify|reset|gifts/answer)/[^/?#\s]+")


def without_tokens(text: str) -> str:
    """Cut one-tap link tokens out of a path, URL, or log line before it's logged or reported."""
    return TOKEN_IN_PATH.sub(r"/\1/[token]", text)


def site_url(endpoint: str, **values: Any) -> str:
    """An absolute link built from APP_URL, never the request's Host header (#150).

    Links go into emails and to Stripe, so a forged Host must not steer them.
    """
    base: str = current_app.config["APP_URL"]
    return base.rstrip("/") + url_for(endpoint, **values)
