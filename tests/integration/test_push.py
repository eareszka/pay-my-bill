"""Push notifications to the iOS app (#261, ADR 0025)."""

import json
from collections.abc import Callable
from datetime import timedelta

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import select

from app import push
from app.accounts import anonymize
from app.extensions import db
from app.models import (
    Block,
    Donation,
    DonationStatus,
    PaymentMethod,
    Post,
    PostKind,
    PostStatus,
    PushDevice,
    User,
    utcnow,
)
from app.routes.gifts import send_reminders
from app.routes.posts import send_update_reminders
from tests.conftest import MakeUser, login_as

APP_UA = {"User-Agent": "Mozilla/5.0 (iPhone) YearnlyApp"}
TOKEN = "a1" * 32
OTHER_TOKEN = "b2" * 32

Reply = Callable[[httpx.Request], httpx.Response]


class Apple:
    """A stand-in for Apple's push service that records what it was sent."""

    def __init__(self, public_key: ec.EllipticCurvePublicKey) -> None:
        self.public_key = public_key
        self.sent: list[httpx.Request] = []
        self.reply: Reply = lambda _: httpx.Response(200)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.sent.append(request)
        return self.reply(request)

    def payloads(self) -> list[dict[str, object]]:
        return [json.loads(r.content) for r in self.sent]


@pytest.fixture
def apple(app: Flask) -> Apple:
    key = ec.generate_private_key(ec.SECP256R1())
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    app.config.update(APNS_KEY_ID="KEY1234567", APNS_TEAM_ID="TEAM123456", APNS_KEY_P8=pem)
    push._jwt_cache.clear()
    fake = Apple(key.public_key())
    app.extensions["apns_client"] = httpx.Client(transport=httpx.MockTransport(fake))
    return fake


@pytest.fixture
def poster(make_user: MakeUser) -> User:
    user = make_user("maria_g", venmo_handle="@maria-g", rules_accepted_at=utcnow())
    db.session.add(PushDevice(user_id=user.id, token=TOKEN))
    db.session.commit()
    return user


@pytest.fixture
def donor(make_user: MakeUser) -> User:
    return make_user("dev_tom")


@pytest.fixture
def post(poster: User) -> Post:
    post = Post(user=poster, kind=PostKind.NEED, title="Rent", body="Short.", goal_cents=30_000)
    db.session.add(post)
    db.session.commit()
    return post


def devices() -> list[tuple[int, str]]:
    return [(d.user_id, d.token) for d in db.session.scalars(select(PushDevice))]


def test_off_without_a_key(app: Flask, poster: User) -> None:
    assert not push.enabled()
    assert push.notify(poster.id, "Hi", "There", "/activity") == 0


def test_sends_a_signed_alert_to_each_device(app: Flask, apple: Apple, poster: User) -> None:
    db.session.add(PushDevice(user_id=poster.id, token=OTHER_TOKEN))
    db.session.commit()
    assert push.notify(poster.id, "dev_tom sent you a gift", "$20 via Venmo.", "/activity") == 2
    first = apple.sent[0]
    assert first.url == f"https://api.push.apple.com/3/device/{TOKEN}"
    assert first.headers["apns-topic"] == "app.yearnly.ios"
    assert first.headers["apns-push-type"] == "alert"
    bearer = first.headers["authorization"].removeprefix("bearer ")
    claims = jwt.decode(bearer, apple.public_key, algorithms=["ES256"])
    assert claims["iss"] == "TEAM123456"
    assert jwt.get_unverified_header(bearer)["kid"] == "KEY1234567"
    assert apple.payloads()[0] == {
        "aps": {
            "alert": {"title": "dev_tom sent you a gift", "body": "$20 via Venmo."},
            "sound": "default",
        },
        "url": "/activity",
    }


def test_sandbox_host_for_development_builds(app: Flask, apple: Apple, poster: User) -> None:
    app.config["APNS_SANDBOX"] = True
    push.notify(poster.id, "Hi", "There", "/")
    assert apple.sent[0].url.host == "api.sandbox.push.apple.com"


@pytest.mark.parametrize(
    "reply",
    [
        httpx.Response(410, json={"reason": "Unregistered"}),
        httpx.Response(400, json={"reason": "BadDeviceToken"}),
    ],
)
def test_a_dead_token_is_forgotten(
    app: Flask, apple: Apple, poster: User, reply: httpx.Response
) -> None:
    apple.reply = lambda _: reply
    assert push.notify(poster.id, "Hi", "There", "/") == 0
    assert devices() == []


def test_other_failures_keep_the_device(app: Flask, apple: Apple, poster: User) -> None:
    apple.reply = lambda _: httpx.Response(429, json={"reason": "TooManyRequests"})
    push.notify(poster.id, "Hi", "There", "/")
    assert devices() == [(poster.id, TOKEN)]


@pytest.mark.parametrize("change", ["off", "banned", "deleted"])
def test_no_push_when_the_person_shouldnt_get_one(
    app: Flask, apple: Apple, poster: User, change: str
) -> None:
    if change == "off":
        poster.push_on = False
    elif change == "banned":
        poster.banned_at = utcnow()
    else:
        poster.email = "deleted-1@deleted.invalid"
    db.session.commit()
    assert push.notify(poster.id, "Hi", "There", "/") == 0
    assert apple.sent == []


def test_a_failed_push_is_logged_not_raised(
    app: Flask, apple: Apple, poster: User, caplog: pytest.LogCaptureFixture
) -> None:
    def boom(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    apple.reply = boom
    push.notify_safely(poster.id, "Hi", "There", "/")
    assert "Push not sent: ConnectError" in caplog.text


def test_a_gift_pushes_to_the_poster(
    client: FlaskClient, apple: Apple, post: Post, donor: User
) -> None:
    login_as(client, donor)
    client.post(f"/posts/{post.id}/gifts", data={"amount": "20", "method": "venmo"})
    [sent] = apple.payloads()
    assert sent["aps"] == {
        "alert": {
            "title": "dev_tom sent you a gift",
            "body": "$20 via Venmo. Check, then confirm it in Activity.",
        },
        "sound": "default",
    }
    assert sent["url"] == "/activity"


def test_no_push_about_a_blocked_person(
    client: FlaskClient, apple: Apple, post: Post, poster: User, donor: User
) -> None:
    db.session.add(Block(blocker_id=poster.id, blocked_id=donor.id))
    db.session.commit()
    from app.routes.gifts import send_gift_notice

    gift = Donation(post=post, donor=donor, amount_cents=500, method=PaymentMethod.VENMO)
    db.session.add(gift)
    db.session.commit()
    with client.application.test_request_context():
        send_gift_notice(gift)
    assert apple.sent == []


def test_waiting_gifts_reminder_pushes_once(
    app: Flask, apple: Apple, post: Post, donor: User
) -> None:
    db.session.add(
        Donation(
            post=post,
            donor=donor,
            amount_cents=500,
            method=PaymentMethod.VENMO,
            created_at=utcnow() - timedelta(days=4),
        )
    )
    db.session.commit()
    assert send_reminders() == 1
    assert send_reminders() == 0
    [sent] = apple.payloads()
    assert sent["aps"]["alert"]["title"] == "Gifts waiting for you to confirm"  # type: ignore[index]


def test_results_update_reminder_pushes(
    app: Flask, apple: Apple, poster: User, donor: User
) -> None:
    when = utcnow() - timedelta(days=3)
    post = Post(
        user=poster,
        kind=PostKind.NEED,
        title="Rent",
        body="Short.",
        goal_cents=9_000,
        status=PostStatus.CLOSED,
        closed_at=when,
    )
    post.donations.append(
        Donation(
            donor=donor,
            amount_cents=2_000,
            method=PaymentMethod.VENMO,
            status=DonationStatus.CONFIRMED,
            resolved_at=when,
        )
    )
    db.session.add(post)
    db.session.commit()
    assert send_update_reminders() == 1
    [sent] = apple.payloads()
    assert sent["url"] == f"/posts/{post.id}#update"


def test_app_registers_a_device(client: FlaskClient, donor: User) -> None:
    login_as(client, donor)
    assert client.post("/push/devices", data={"token": TOKEN}).status_code == 204
    assert devices() == [(donor.id, TOKEN)]
    assert client.post("/push/devices", data={"token": TOKEN}).status_code == 204
    assert devices() == [(donor.id, TOKEN)]


def test_a_token_moves_to_whoever_logs_in(client: FlaskClient, poster: User, donor: User) -> None:
    login_as(client, donor)
    client.post("/push/devices", data={"token": TOKEN})
    assert devices() == [(donor.id, TOKEN)]


@pytest.mark.parametrize("token", ["", "not-hex", "ab" * 8, "a" * 300])
def test_bad_tokens_are_refused(client: FlaskClient, donor: User, token: str) -> None:
    login_as(client, donor)
    assert client.post("/push/devices", data={"token": token}).status_code == 400
    assert devices() == []


def test_registering_needs_a_login(client: FlaskClient) -> None:
    assert client.post("/push/devices", data={"token": TOKEN}).status_code == 302
    assert devices() == []


def test_registering_needs_a_csrf_token(app: Flask, client: FlaskClient, donor: User) -> None:
    app.config["WTF_CSRF_ENABLED"] = True
    login_as(client, donor)
    client.post("/push/devices", data={"token": TOKEN})
    assert devices() == []


def test_logout_forgets_this_phone(client: FlaskClient, poster: User) -> None:
    login_as(client, poster)
    client.post("/logout", data={"push_token": TOKEN})
    assert devices() == []


def test_logout_only_forgets_your_own_device(
    client: FlaskClient, poster: User, donor: User
) -> None:
    login_as(client, donor)
    client.post("/logout", data={"push_token": TOKEN})
    assert devices() == [(poster.id, TOKEN)]


def test_deleting_the_account_forgets_its_devices(app: Flask, poster: User) -> None:
    anonymize(poster)
    db.session.commit()
    assert devices() == []


def test_settings_switch_only_in_the_app(client: FlaskClient, donor: User) -> None:
    login_as(client, donor)
    assert b"Turn off push notifications" not in client.get("/profile").data
    page = client.get("/profile", headers=APP_UA).data
    assert b"Turn off push notifications" in page
    assert b"data-push-token" in page


def test_settings_switch_turns_push_off_and_on(client: FlaskClient, donor: User) -> None:
    login_as(client, donor)
    client.post("/push/settings", data={"push_on": "0"})
    assert donor.push_on is False
    assert b"Turn on push notifications" in client.get("/profile", headers=APP_UA).data
    client.post("/push/settings", data={"push_on": "1"})
    assert donor.push_on is True


def test_the_app_asks_once_right_after_a_gift(client: FlaskClient, post: Post, donor: User) -> None:
    login_as(client, donor)
    assert b'data-ask=""' in client.get("/feed", headers=APP_UA).data
    client.post(f"/posts/{post.id}/gifts", data={"amount": "5", "method": "venmo"}, headers=APP_UA)
    assert b'data-ask="1"' in client.get("/feed", headers=APP_UA).data
    assert b'data-ask=""' in client.get("/feed", headers=APP_UA).data


def test_the_website_never_loads_push(client: FlaskClient, post: Post, donor: User) -> None:
    login_as(client, donor)
    client.post(f"/posts/{post.id}/gifts", data={"amount": "5", "method": "venmo"})
    assert b"js/push.js" not in client.get("/feed").data


def test_one_phones_network_error_doesnt_stop_the_others(
    app: Flask, apple: Apple, poster: User
) -> None:
    third = "c3" * 32
    db.session.add_all(
        [
            PushDevice(user_id=poster.id, token=OTHER_TOKEN),
            PushDevice(user_id=poster.id, token=third),
        ]
    )
    db.session.commit()

    def reply(request: httpx.Request) -> httpx.Response:
        if TOKEN in str(request.url):
            return httpx.Response(410, json={"reason": "Unregistered"})
        if OTHER_TOKEN in str(request.url):
            raise httpx.ReadTimeout("slow")
        return httpx.Response(200)

    apple.reply = reply
    assert push.notify(poster.id, "Hi", "There", "/") == 1
    assert sorted(t for _, t in devices()) == sorted([OTHER_TOKEN, third])


def test_a_phone_idle_past_the_login_gets_none(app: Flask, apple: Apple, poster: User) -> None:
    [device] = db.session.scalars(select(PushDevice))
    device.last_seen_at = utcnow() - timedelta(days=91)
    db.session.commit()
    assert push.notify(poster.id, "Hi", "There", "/") == 0
    assert apple.sent == []


def test_a_password_reset_forgets_every_phone(client: FlaskClient, poster: User) -> None:
    from app.tokens import RESET_PASSWORD, make_token, password_digest

    token = make_token(poster.id, password_digest(poster.password_hash), RESET_PASSWORD)
    client.post(
        f"/reset/{token}",
        data={"password": "a-new-long-pass-123", "confirm": "a-new-long-pass-123"},
    )
    assert devices() == []
