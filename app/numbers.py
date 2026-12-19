"""Weekly usage numbers for the owner, counted from our own tables (#407).

No third-party analytics and no cookie: the privacy policy promises neither. Demo accounts,
their posts, and gifts to or from them are left out.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import ColumnElement, func, select

from app.demo import DEMO_EMAIL_DOMAIN
from app.extensions import db
from app.models import Donation, DonationStatus, Post, User, utcnow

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
    demo_users = select(User.id).where(User.email.endswith(DEMO_EMAIL_DOMAIN))
    demo_posts = select(Post.id).where(Post.user_id.in_(demo_users))
    real_gift = (Donation.donor_id.not_in(demo_users), Donation.post_id.not_in(demo_posts))

    signups, verified = db.session.execute(
        select(func.count(User.id), func.count(User.email_verified_at)).where(
            User.id.not_in(demo_users), *_within(User.created_at, start, end)
        )
    ).one()
    posts, posters = db.session.execute(
        select(func.count(Post.id), func.count(Post.user_id.distinct())).where(
            Post.user_id.not_in(demo_users), *_within(Post.created_at, start, end)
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
            *_within(Donation.resolved_at, start, end),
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
