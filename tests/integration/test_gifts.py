import logging
import re
import smtplib
from datetime import timedelta

import pytest
from flask.testing import FlaskClient
from sqlalchemy import select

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
from app.routes.gifts import MAX_CLAIMS_PER_DAY
from tests.conftest import MakeUser, login_as


@pytest.fixture
def post(make_user: MakeUser) -> Post:
    owner = make_user("maria_g", cashapp_handle="$mariag", venmo_handle="@maria-g")
    post = Post(
        user=owner, kind=PostKind.NEED, title="Rent", body="Short on rent.", goal_cents=30_000
    )
    db.session.add(post)
    db.session.commit()
    return post


@pytest.fixture
def donor(make_user: MakeUser) -> User:
    return make_user("dev_tom")


def gifts() -> list[Donation]:
    return list(db.session.scalars(select(Donation)))


def send(client: FlaskClient, post: Post, amount: str = "20", method: str = "venmo"):  # type: ignore[no-untyped-def]
    return client.post(f"/posts/{post.id}/gifts", data={"amount": amount, "method": method})


def test_record_gift_emails_poster(
    client: FlaskClient, post: Post, donor: User, caplog: pytest.LogCaptureFixture
) -> None:
    login_as(client, donor)
    with caplog.at_level(logging.INFO):
        resp = send(client, post, "$12.50")
    assert resp.status_code == 302
    assert resp.location == f"/posts/{post.id}/chip-in"
    [gift] = gifts()
    assert (gift.donor, gift.amount_cents, gift.method, gift.status) == (
        donor,
        1_250,
        PaymentMethod.VENMO,
        DonationStatus.PENDING,
    )
    assert post.raised_cents == 0
    assert "dev_tom sent you a gift" in caplog.text
    assert 'dev_tom says they sent you $12.50 via Venmo for "Rent"' in caplog.text
    assert "http://localhost/gifts" in caplog.text


def add_claims(
    donor: User,
    poster: User,
    count: int,
    *,
    hours_ago: float = 0,
    method: PaymentMethod = PaymentMethod.VENMO,
) -> None:
    """Gifts the donor already recorded on another post."""
    other = Post(user=poster, kind=PostKind.NEED, title="Bills", body="Short.", goal_cents=30_000)
    db.session.add(other)
    for _ in range(count):
        db.session.add(
            Donation(
                post=other,
                donor=donor,
                amount_cents=500,
                method=method,
                status=DonationStatus.CONFIRMED,
                created_at=utcnow() - timedelta(hours=hours_ago),
            )
        )
    db.session.commit()


def test_the_20th_gift_of_the_day_is_recorded(
    client: FlaskClient,
    post: Post,
    donor: User,
    make_user: MakeUser,
    caplog: pytest.LogCaptureFixture,
) -> None:
    add_claims(donor, make_user("sam"), MAX_CLAIMS_PER_DAY - 1)
    login_as(client, donor)
    with caplog.at_level(logging.INFO):
        resp = send(client, post)
    assert resp.location == f"/posts/{post.id}/chip-in"
    assert len(gifts()) == MAX_CLAIMS_PER_DAY
    assert "dev_tom sent you a gift" in caplog.text


def test_the_21st_gift_of_the_day_is_refused(
    client: FlaskClient,
    post: Post,
    donor: User,
    make_user: MakeUser,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Each claim emails the poster, so a giver gets 20 a day (#346).
    add_claims(donor, make_user("sam"), MAX_CLAIMS_PER_DAY)
    login_as(client, donor)
    with caplog.at_level(logging.INFO):
        resp = send(client, post)
    assert resp.location == f"/posts/{post.id}/chip-in"
    assert len(gifts()) == MAX_CLAIMS_PER_DAY
    assert "sent you a gift" not in caplog.text
    page = client.get(f"/posts/{post.id}/chip-in").get_data(as_text=True)
    assert "up to 20 Cash App, Venmo, or PayPal gifts in 24 hours. Try this one again" in page


def test_older_gifts_and_card_gifts_do_not_count_toward_the_day(
    client: FlaskClient, post: Post, donor: User, make_user: MakeUser
) -> None:
    sam = make_user("sam")
    add_claims(donor, sam, MAX_CLAIMS_PER_DAY, hours_ago=25)
    add_claims(donor, sam, MAX_CLAIMS_PER_DAY, method=PaymentMethod.CARD)
    login_as(client, donor)
    send(client, post)
    assert len(gifts()) == 2 * MAX_CLAIMS_PER_DAY + 1


def test_form_shown_to_logged_in_donor(client: FlaskClient, post: Post, donor: User) -> None:
    login_as(client, donor)
    page = client.get(f"/posts/{post.id}/chip-in").get_data(as_text=True)
    assert f'action="/posts/{post.id}/gifts"' in page
    assert '<select id="method" name="method" required><option value="">Choose app</option>' in page
    assert '<option value="cashapp">Cash App</option>' in page
    assert '<button type="submit" disabled hidden aria-hidden="true"></button>' in page
    assert 'data-method="venmo"' in page
    assert "I sent it" in page


def test_logged_out_visitor_gets_login_link(client: FlaskClient, post: Post) -> None:
    page = client.get(f"/posts/{post.id}/chip-in").get_data(as_text=True)
    assert f"/login?next=/posts/{post.id}/chip-in" in page
    assert "I sent it" not in page
    assert send(client, post).location.startswith("/login")
    assert gifts() == []


def test_unverified_donor_sent_to_verify(
    client: FlaskClient, post: Post, make_user: MakeUser
) -> None:
    login_as(client, make_user("newbie", verified=False))
    assert send(client, post).location == "/verify/pending"
    assert gifts() == []


def test_poster_cannot_gift_themselves(client: FlaskClient, post: Post) -> None:
    login_as(client, post.user)
    assert send(client, post).status_code == 403
    assert gifts() == []


@pytest.mark.parametrize(
    ("status", "code"),
    [(PostStatus.FUNDED, 302), (PostStatus.CLOSED, 302), (PostStatus.REMOVED, 404)],
)
def test_only_open_posts_take_gifts(
    client: FlaskClient, post: Post, donor: User, status: PostStatus, code: int
) -> None:
    post.status = status
    post.closed_at = utcnow() - timedelta(days=2)
    db.session.commit()
    login_as(client, donor)
    assert send(client, post).status_code == code
    assert gifts() == []


def test_missing_post(client: FlaskClient, donor: User) -> None:
    login_as(client, donor)
    assert client.post("/posts/999/gifts").status_code == 404
    assert client.post(f"/posts/{2**31}/gifts").status_code == 404


@pytest.mark.parametrize(
    ("amount", "method", "message"),
    [
        ("0", "venmo", "The amount has to be more than $0"),
        ("300.01", "venmo", "Gifts to this post can be up to $300"),
        ("5,50", "venmo", "Enter an amount like 20 or 12.50"),
        ("", "venmo", "Enter an amount."),
        ("20", "paypal", "Not a valid choice"),
        ("20", "", "Pick the app you used"),
    ],
)
def test_bad_gift_rejected(
    client: FlaskClient, post: Post, donor: User, amount: str, method: str, message: str
) -> None:
    login_as(client, donor)
    resp = send(client, post, amount, method)
    page = resp.get_data(as_text=True)
    assert resp.status_code == 400
    assert message in page
    assert len(re.findall(r'class="error"[^>]*(?<! hidden)>', page)) == 1
    assert gifts() == []


def test_gift_saved_when_email_fails(
    client: FlaskClient,
    post: Post,
    donor: User,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def fail(*_: object) -> None:
        raise smtplib.SMTPException("down")

    monkeypatch.setattr("app.mail.send_email", fail)
    login_as(client, donor)
    assert send(client, post).status_code == 302
    assert len(gifts()) == 1
    assert "Could not send 'dev_tom sent you a gift'" in caplog.text


def test_gift_up_to_goal_allowed(client: FlaskClient, post: Post, donor: User) -> None:
    login_as(client, donor)
    assert send(client, post, "300").status_code == 302
    assert [g.amount_cents for g in gifts()] == [30_000]


def test_one_pending_gift_per_donor_per_post(client: FlaskClient, post: Post, donor: User) -> None:
    login_as(client, donor)
    assert send(client, post, "10").status_code == 302
    resp = send(client, post, "5")
    assert resp.location == f"/posts/{post.id}/chip-in"
    assert len(gifts()) == 1
    assert "already have a gift waiting" in client.get(resp.location).get_data(as_text=True)
    gifts()[0].status = DonationStatus.CONFIRMED
    db.session.commit()
    assert send(client, post, "5").status_code == 302
    assert len(gifts()) == 2


def test_csrf_tokens_do_not_expire(client: FlaskClient) -> None:
    assert client.application.config["WTF_CSRF_TIME_LIMIT"] is None


def test_gift_field_errors_are_linked(client: FlaskClient, post: Post, donor: User) -> None:
    login_as(client, donor)
    page = client.get(f"/posts/{post.id}").get_data(as_text=True)
    assert "aria-invalid" not in page
    page = send(client, post, "0", "").get_data(as_text=True)
    assert 'aria-describedby="chip-amount-hint chip-amount-error" aria-invalid="true"' in page
    assert 'aria-describedby="method-error" aria-invalid="true"' in page
    assert '<small class="error" id="method-error">Pick the app you used.</small>' in page


def test_objectionable_payer_name_is_refused(client: FlaskClient, post: Post, donor: User) -> None:
    # The poster sees the name when confirming the gift (#355).
    login_as(client, donor)
    resp = client.post(
        f"/posts/{post.id}/gifts",
        data={"amount": "20", "method": "venmo", "payer_name": "Free porn"},
    )
    assert resp.status_code == 400
    assert "Some of that wording isn" in resp.get_data(as_text=True)
    assert gifts() == []
