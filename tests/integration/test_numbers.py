from datetime import UTC, datetime, timedelta

from flask.testing import FlaskClient

from app.demo import DEMO_EMAIL_DOMAIN
from app.extensions import db
from app.models import Donation, DonationStatus, PaymentMethod, Post, PostKind, User
from app.numbers import count, week_start, weekly
from tests.conftest import MakeUser, login_as

# A Wednesday, so the week began on Monday the 14th.
NOW = datetime(2026, 12, 16, 15, 0, tzinfo=UTC)
THIS_WEEK = datetime(2026, 12, 14, tzinfo=UTC)
LAST_WEEK = THIS_WEEK - timedelta(weeks=1)


def make_post(user: User, created_at: datetime) -> Post:
    post = Post(
        user=user,
        kind=PostKind.NEED,
        title="Help with rent",
        body="Short on rent this month.",
        goal_cents=10_000,
        created_at=created_at,
    )
    db.session.add(post)
    db.session.commit()
    return post


def make_gift(
    post: Post, donor: User, created_at: datetime, confirmed_at: datetime | None = None
) -> Donation:
    gift = Donation(
        post=post,
        donor=donor,
        amount_cents=2_500,
        method=PaymentMethod.VENMO,
        status=DonationStatus.CONFIRMED if confirmed_at else DonationStatus.PENDING,
        created_at=created_at,
        resolved_at=confirmed_at,
    )
    db.session.add(gift)
    db.session.commit()
    return gift


def test_week_starts_on_monday_utc() -> None:
    assert week_start(NOW) == THIS_WEEK
    assert week_start(THIS_WEEK) == THIS_WEEK
    assert week_start(THIS_WEEK - timedelta(seconds=1)) == LAST_WEEK


def test_each_week_counts_what_happened_in_it(make_user: MakeUser) -> None:
    poster = make_user("pat", created_at=LAST_WEEK + timedelta(days=1))
    giver = make_user("gia", created_at=THIS_WEEK + timedelta(hours=1))
    make_user("uma", verified=False, created_at=THIS_WEEK + timedelta(hours=2))
    post = make_post(poster, LAST_WEEK + timedelta(days=2))
    make_post(poster, LAST_WEEK + timedelta(days=3))
    # Recorded last week, confirmed this week: it's a gift then and money now.
    make_gift(post, giver, LAST_WEEK + timedelta(days=4), THIS_WEEK + timedelta(days=1))
    make_gift(post, giver, THIS_WEEK + timedelta(days=1))

    this_week, last_week, *older = weekly(NOW)

    assert this_week.start == THIS_WEEK.date()
    assert (this_week.signups, this_week.verified) == (2, 1)
    assert (this_week.posts, this_week.posters) == (0, 0)
    assert (this_week.gifts, this_week.confirmed, this_week.confirmed_cents) == (1, 1, 2_500)
    assert this_week.givers == 1
    assert (last_week.signups, last_week.verified) == (1, 1)
    assert (last_week.posts, last_week.posters) == (2, 1)
    assert (last_week.gifts, last_week.confirmed, last_week.confirmed_cents) == (1, 0, 0)
    assert len(older) == 6
    assert all((week.signups, week.posts, week.gifts) == (0, 0, 0) for week in older)

    total = count()
    assert total.start is None
    assert (total.signups, total.posts, total.gifts, total.confirmed) == (3, 2, 2, 1)


def test_a_disputed_gift_is_not_confirmed(make_user: MakeUser) -> None:
    post = make_post(make_user("pat"), THIS_WEEK)
    gift = make_gift(post, make_user("gia"), THIS_WEEK, THIS_WEEK + timedelta(hours=1))
    gift.status = DonationStatus.DISPUTED
    db.session.commit()

    total = count()

    assert (total.gifts, total.confirmed, total.confirmed_cents, total.givers) == (1, 0, 0, 0)


def test_demo_accounts_are_left_out(make_user: MakeUser) -> None:
    demo = make_user("demo_maria")
    demo.email = f"demo_maria{DEMO_EMAIL_DOMAIN}"
    db.session.commit()
    real = make_user("gia")
    demo_post = make_post(demo, THIS_WEEK)
    make_gift(demo_post, real, THIS_WEEK, THIS_WEEK)
    make_gift(make_post(real, THIS_WEEK), demo, THIS_WEEK, THIS_WEEK)

    total = count()

    assert (total.signups, total.posts, total.posters) == (1, 1, 1)
    assert (total.gifts, total.confirmed, total.confirmed_cents, total.givers) == (0, 0, 0, 0)


def test_the_page_shows_the_numbers_and_the_queue_links_to_it(
    client: FlaskClient, make_user: MakeUser
) -> None:
    admin = make_user("boss", is_admin=True)
    post = make_post(make_user("pat"), admin.created_at)
    make_gift(post, admin, admin.created_at, admin.created_at)
    login_as(client, admin)

    page = client.get("/admin/numbers")

    assert page.status_code == 200
    assert "All time" in page.text
    assert "(so far)" in page.text
    assert "$25" in page.text
    assert page.text.count("<tr>") == 10  # the heading, all time, and 8 weeks
    assert 'href="/admin/numbers"' in client.get("/admin").text
