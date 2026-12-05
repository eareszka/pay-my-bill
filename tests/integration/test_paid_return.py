from datetime import timedelta

import pytest
from flask.testing import FlaskClient

from app.extensions import db
from app.models import Donation, DonationStatus, PaymentMethod, Post, PostKind, User, utcnow
from tests.conftest import MakeUser, login_as


@pytest.fixture
def post(make_user: MakeUser) -> Post:
    post = Post(
        user=make_user("maria_g", venmo_handle="@maria-g"),
        kind=PostKind.NEED,
        title="Rent",
        body="Short on rent.",
        goal_cents=5_000,
    )
    db.session.add(post)
    db.session.commit()
    return post


@pytest.fixture
def donor(make_user: MakeUser) -> User:
    return make_user("dev_tom")


def card_gift(post: Post, donor: User, hours_ago: float = 0, **fields: object) -> Donation:
    values: dict[str, object] = {
        "method": PaymentMethod.CARD,
        "status": DonationStatus.CONFIRMED,
        "created_at": utcnow() - timedelta(hours=hours_ago),
        **fields,
    }
    gift = Donation(post=post, donor=donor, amount_cents=1_500, **values)
    db.session.add(gift)
    db.session.commit()
    return gift


def test_stripe_return_thanks_the_giver_while_it_confirms(
    client: FlaskClient, post: Post, donor: User
) -> None:
    # Stripe can send the giver back before its webhook lands (#327).
    login_as(client, donor)
    page = client.get(f"/posts/{post.id}?paid=1").get_data(as_text=True)
    assert "A card gift shows here once Stripe confirms it" in page


def test_stripe_return_says_the_gift_counted(client: FlaskClient, post: Post, donor: User) -> None:
    card_gift(post, donor)
    login_as(client, donor)
    page = client.get(f"/posts/{post.id}?paid=1").get_data(as_text=True)
    assert "Your $15 gift reached maria_g, and it's counted." in page


@pytest.mark.parametrize(
    ("hours_ago", "fields"),
    [
        (5, {}),
        (0, {"status": DonationStatus.PENDING}),
        (0, {"method": PaymentMethod.VENMO}),
    ],
)
def test_only_a_fresh_confirmed_card_gift_counts_as_this_one(
    client: FlaskClient, post: Post, donor: User, hours_ago: float, fields: dict[str, object]
) -> None:
    card_gift(post, donor, hours_ago, **fields)
    login_as(client, donor)
    page = client.get(f"/posts/{post.id}?paid=1").get_data(as_text=True)
    assert "A card gift shows here once Stripe confirms it" in page
    assert "reached maria_g" not in page


def test_no_thanks_without_the_return_or_a_login(
    client: FlaskClient, post: Post, donor: User
) -> None:
    assert "Thanks!" not in client.get(f"/posts/{post.id}?paid=1").get_data(as_text=True)
    login_as(client, donor)
    assert "Thanks!" not in client.get(f"/posts/{post.id}").get_data(as_text=True)
