"""Where a detail screen's Back goes (#322).

Back names the screen you came from, so a post opened from someone's profile says "‹ dev_tom"
and returns there, scroll and all. Only this site's own pages count; anything else falls back
to the screen's usual parent.
"""

import re
from dataclasses import dataclass
from urllib.parse import urlsplit

from flask import request

PROFILE = re.compile(r"/u/([a-z0-9_.]{3,30})/?")
SECTIONS = {
    "/feed": "Feed",
    "/feed/page": "Feed",
    "/leaders": "Leaders",
    "/discover": "Discover",
    "/activity": "Activity",
}


@dataclass(frozen=True)
class Back:
    href: str
    label: str


def back_link(default_href: str, default_label: str) -> Back:
    referrer = urlsplit(request.referrer or "")
    if referrer.netloc != request.host or not referrer.path:
        return Back(default_href, default_label)
    href = referrer.path + (f"?{referrer.query}" if referrer.query else "")
    if referrer.path in SECTIONS:
        return Back(href, SECTIONS[referrer.path])
    profile = PROFILE.fullmatch(referrer.path)
    if profile:
        return Back(href, profile.group(1))
    return Back(default_href, default_label)
