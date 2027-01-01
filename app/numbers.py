"""Weekly usage numbers for the owner, counted from our own tables (#407).

No third-party analytics and no cookie: the privacy policy promises neither. Demo and banned
accounts, posts that aren't public, and gifts to or from any of them are left out.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import ColumnElement, func, or_, select

from app.demo import DEMO_EMAIL_DOMAIN
from app.extensions import db
from app.models import PUBLIC_STATUSES, Donation, DonationStatus, Post, User, utcnow

WEEKS = 8


@dataclass(frozen=True)
class Numbers:
    start: date | None  # the week's Monday (UTC); None for all time
    signups: int
    verified: int
    posts: int
    posters: int
    gifts: int
    confirmed: int
    confirmed_cents: int
    givers: int


def week_start(now: datetime) -> datetime:
    today = now.astimezone(UTC).date()
    monday = today - timedelta(days=today.weekday())
    return datetime.combine(monday, time.min, tzinfo=UTC)


def _within(column: Any, start: datetime | None, end: datetime | None) -> list[ColumnElement[bool]]:
    return ([column >= start] if start else []) + ([column < end] if end else [])


def count(start: datetime | None = None, end: datetime | None = None) -> Numbers:
    """What happened from start up to (not including) end. Either end may be open."""
    left_out = select(User.id).where(
        or_(User.email.endswith(DEMO_EMAIL_DOMAIN), User.banned_at.is_not(None))
    )
    # Posts in review or removed by an admin never reached the feed, so they aren't usage.
    real_post = (Post.user_id.not_in(left_out), Post.status.in_(PUBLIC_STATUSES))
    real_gift = (
        Donation.donor_id.not_in(left_out),
        Donation.post_id.in_(select(Post.id).where(*real_post)),
    )
    # A few confirmed gifts have no resolved_at; they fall back as the leaderboard's do.
    confirmed_at = func.coalesce(Donation.resolved_at, Donation.created_at)

    signups, verified = db.session.execute(
        select(func.count(User.id), func.count(User.email_verified_at)).where(
            User.id.not_in(left_out), *_within(User.created_at, start, end)
        )
    ).one()
    posts, posters = db.session.execute(
        select(func.count(Post.id), func.count(Post.user_id.distinct())).where(
            *real_post, *_within(Post.created_at, start, end)
        )
    ).one()
    gifts = db.session.scalar(
        select(func.count(Donation.id)).where(*real_gift, *_within(Donation.created_at, start, end))
    )
    # A gift counts in the week the poster confirmed it, not the week it was recorded (ADR 0004).
    confirmed, confirmed_cents, givers = db.session.execute(
        select(
            func.count(Donation.id),
            func.coalesce(func.sum(Donation.amount_cents), 0),
            func.count(Donation.donor_id.distinct()),
        ).where(
            *real_gift,
            Donation.status == DonationStatus.CONFIRMED,
            *_within(confirmed_at, start, end),
        )
    ).one()
    return Numbers(
        start=start.date() if start else None,
        signups=signups,
        verified=verified,
        posts=posts,
        posters=posters,
        gifts=gifts or 0,
        confirmed=confirmed,
        confirmed_cents=confirmed_cents,
        givers=givers,
    )


def weekly(now: datetime | None = None, weeks: int = WEEKS) -> list[Numbers]:
    """The last `weeks` Monday-to-Sunday weeks in UTC, newest first; the first is still running."""
    this_week = week_start(now or utcnow())
    starts = [this_week - timedelta(weeks=back) for back in range(weeks)]
    return [count(start, start + timedelta(weeks=1)) for start in starts]
