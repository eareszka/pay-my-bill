from datetime import datetime

from app.models import as_utc, utcnow


def format_ago(value: datetime, now: datetime | None = None) -> str:
    """How long ago, the short way a feed says it: now, 5m, 3h, 2d, then the date."""
    seconds = int(((now or utcnow()) - as_utc(value)).total_seconds())
    if seconds < 60:
        return "now"
    if seconds < 3600:
        return f"{seconds // 60}m"
    if seconds < 86400:
        return f"{seconds // 3600}h"
    if seconds < 7 * 86400:
        return f"{seconds // 86400}d"
    return f"{value:%b} {value.day}"
