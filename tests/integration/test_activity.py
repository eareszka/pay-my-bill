from datetime import timedelta

import pytest
from flask.testing import FlaskClient

from app.extensions import db
from app.models import (
    Donation,
    DonationStatus,
    PaymentMethod,
    Post,
    PostKind,
    PostStatus,
    User,
    utcnow,
)
from tests.conftest import MakeUser, login_as


@pytest.fixture
def poster(make_user: MakeUser) -> User:
    # Old enough that gifts to them count toward rewards (MIN_ACCOUNT_AGE_DAYS).
    return make_user(
        "maria_g",
        venmo_handle="@maria-g",
        created_at=utcnow() - timedelta(days=10),
        gifts_seen_at=utcnow() - timedelta(days=1),
    )


@pytest.fixture
def donor(make_user: MakeUser) -> User:
    return make_user(
        "dev_tom",
        cashapp_handle="$devtom",
        created_at=utcnow() - timedelta(days=10),
        gifts_seen_at=utcnow() - timedelta(days=1),
    )


def add_post(owner: User, title: str = "Rent", **fields: object) -> Post:
    post = Post(
        user=owner, kind=PostKind.NEED, title=title, body="Short.", goal_cents=30_000, **fields
    )
    db.session.add(post)
    db.session.commit()
    return post


def add_gift(post: Post, donor: User, cents: int = 2_000, **fields: object) -> Donation:
    gift = Donation(
        post=post, donor=donor, amount_cents=cents, method=PaymentMethod.VENMO, **fields
    )
    db.session.add(gift)
    db.session.commit()
    return gift


def test_activity_needs_a_login(client: FlaskClient) -> None:
    assert client.get("/activity").location.startswith("/login")


def test_nothing_needs_you_yet(client: FlaskClient, poster: User) -> None:
    login_as(client, poster)
    page = client.get("/activity").get_data(as_text=True)
    assert '<h1 class="screen-title">Activity</h1>' in page
    assert "Nothing needs you right now." in page
    assert "No gifts yet." in page


def test_gifts_to_confirm_come_first_and_resolve_here(
    client: FlaskClient, poster: User, donor: User
) -> None:
    gift = add_gift(add_post(poster), donor)
    login_as(client, poster)
    page = client.get("/activity").get_data(as_text=True)
    assert "To confirm" in page
    assert f'action="/gifts/{gift.id}/confirm"' in page
    assert f'href="/activity?dispute={gift.id}#gift-{gift.id}">Didn\'t get it</a>' in page
    asking = client.get(f"/activity?dispute={gift.id}").get_data(as_text=True)
    assert f'action="/gifts/{gift.id}/dispute"' in asking
    assert f'href="/activity#gift-{gift.id}">Cancel</a>' in asking
    resp = client.post(f"/gifts/{gift.id}/confirm")
    assert resp.location == "/activity"
    assert gift.status is DonationStatus.CONFIRMED
    assert "To confirm" not in client.get("/activity").get_data(as_text=True)


def test_the_bell_counts_what_waits(client: FlaskClient, poster: User, donor: User) -> None:
    add_gift(add_post(poster), donor)
    login_as(client, poster)
    page = client.get("/feed").get_data(as_text=True)
    bell = page[page.index('class="nav-bell"') :]
    assert '<span class="badge" aria-hidden="true">1</span>' in bell[: bell.index("</a>")]
    assert 'class="nav-user"' in page and 'href="/activity"' in page


def test_updates_owed_link_to_the_form(client: FlaskClient, poster: User, donor: User) -> None:
    post = add_post(poster, status=PostStatus.CLOSED, closed_at=utcnow() - timedelta(days=1))
    add_gift(post, donor, status=DonationStatus.CONFIRMED, resolved_at=utcnow() - timedelta(days=1))
    login_as(client, poster)
    page = client.get("/activity").get_data(as_text=True)
    assert "Updates owed" in page
    assert f'href="/posts/{post.id}#update">Post update</a>' in page
    assert "Due by " in page


def test_gift_news_shows_once(client: FlaskClient, poster: User, donor: User) -> None:
    add_gift(add_post(poster), donor, status=DonationStatus.CONFIRMED, resolved_at=utcnow())
    login_as(client, donor)
    page = client.get("/activity").get_data(as_text=True)
    assert "maria_g confirmed your $20." in page
    assert "You've helped 1 person." in page
    assert "confirmed your" not in client.get("/activity").get_data(as_text=True)


def test_your_gifts_list_what_you_sent(client: FlaskClient, poster: User, donor: User) -> None:
    add_gift(add_post(poster, "Electric bill"), donor)
    login_as(client, donor)
    page = client.get("/activity").get_data(as_text=True)
    assert 'id="your-gifts"' in page
    assert "Electric bill" in page
    assert "Waiting" in page


def test_old_gift_links_land_here(client: FlaskClient, poster: User) -> None:
    login_as(client, poster)
    assert client.get("/gifts").location == "/activity"
    assert client.get("/gifts?tab=chipped").location == "/activity#your-gifts"
    assert client.get("/gifts?dispute=4&x=1").location == "/activity?dispute=4"
