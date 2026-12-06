import re
import smtplib
from datetime import timedelta
from unittest.mock import patch

import pytest
from flask import Flask
from flask.testing import FlaskClient
from itsdangerous import URLSafeTimedSerializer
from werkzeug.security import check_password_hash
from werkzeug.test import TestResponse

from app.auth import MAX_RESET_EMAILS
from app.extensions import db
from app.models import LoginAttempt, User, utcnow
from app.tokens import RESET_PASSWORD, make_token, password_digest
from tests.conftest import PASSWORD, MakeUser

NEW = "brand-new-pass"


def reset_link(caplog: pytest.LogCaptureFixture) -> str:
    match = re.search(r"http://localhost(/reset/\S+)", caplog.text)
    assert match is not None
    return match.group(1)


def test_login_links_to_reset(client: FlaskClient) -> None:
    assert b'href="/reset"' in client.get("/login").data
    assert client.get("/reset").status_code == 200


def test_same_reply_whether_or_not_the_account_exists(
    client: FlaskClient, make_user: MakeUser, caplog: pytest.LogCaptureFixture
) -> None:
    make_user("alice")
    known = client.post("/reset", data={"email": "alice@example.com"}, follow_redirects=True)
    unknown = client.post("/reset", data={"email": "nobody@example.com"}, follow_redirects=True)
    assert known.status_code == unknown.status_code == 200
    assert b"If an account uses that email" in known.data
    assert b"If an account uses that email" in unknown.data
    assert b"Check your spam or junk folder" in known.data
    assert caplog.text.count("Reset your Yearnly password") == 1


def test_invalid_email_shows_form_error(client: FlaskClient) -> None:
    resp = client.post("/reset", data={"email": "not-an-email"})
    assert resp.status_code == 200
    assert b"Enter a valid email address." in resp.data


def test_link_sets_new_password_once_and_notifies(
    client: FlaskClient, make_user: MakeUser, caplog: pytest.LogCaptureFixture
) -> None:
    user = make_user("alice", verified=False)
    client.post("/reset", data={"email": "alice@example.com"})
    link = reset_link(caplog)
    assert b"Choose a new password" in client.get(link).data

    resp = client.post(link, data={"password": NEW, "confirm": NEW})
    assert resp.status_code == 302
    assert resp.location.endswith("/login")
    db.session.refresh(user)
    assert check_password_hash(user.password_hash, NEW)
    assert not check_password_hash(user.password_hash, PASSWORD)
    assert user.is_verified
    assert "Your Yearnly password changed" in caplog.text

    reused = client.get(link)
    assert reused.status_code == 302
    assert reused.location.endswith("/reset")

    login = client.post("/login", data={"identifier": "alice", "password": NEW})
    assert login.status_code == 302


def test_mismatched_passwords_are_refused(
    client: FlaskClient, make_user: MakeUser, caplog: pytest.LogCaptureFixture
) -> None:
    make_user("alice")
    client.post("/reset", data={"email": "alice@example.com"})
    resp = client.post(reset_link(caplog), data={"password": NEW, "confirm": "other-pass"})
    assert resp.status_code == 200
    assert b"Passwords must match." in resp.data


def test_expired_link_is_refused(client: FlaskClient, make_user: MakeUser) -> None:
    user = make_user("alice")
    token = make_token(user.id, password_digest(user.password_hash), RESET_PASSWORD)
    later = utcnow() + timedelta(hours=2)
    with patch("itsdangerous.timed.time.time", return_value=later.timestamp()):
        resp = client.get(f"/reset/{token}", follow_redirects=True)
    assert b"invalid, expired, or already used" in resp.data


def test_garbage_and_deleted_accounts_are_refused(client: FlaskClient, make_user: MakeUser) -> None:
    assert client.get("/reset/garbage").status_code == 302
    user = make_user("gone")
    user.email = "x@deleted.invalid"
    db.session.commit()
    token = make_token(user.id, password_digest(user.password_hash), RESET_PASSWORD)
    assert client.get(f"/reset/{token}").location.endswith("/reset")
    client.post("/reset", data={"email": "x@deleted.invalid"})


def test_requests_are_rate_limited(client: FlaskClient) -> None:
    for _ in range(6):
        client.post("/reset", data={"email": "a@example.com"})
    resp = client.post("/reset", data={"email": "a@example.com"})
    assert resp.status_code == 429
    assert "Retry-After" in resp.headers


def ask_reset(client: FlaskClient, email: str, n: int) -> TestResponse:
    """Ask for a reset link from a different network address each time."""
    return client.post(
        "/reset", data={"email": email}, environ_base={"REMOTE_ADDR": f"203.0.113.{n}"}
    )


def reset_rows() -> list[LoginAttempt]:
    return (
        db.session.query(LoginAttempt)
        .filter(LoginAttempt.identifier.startswith("reset-sent:"))
        .all()
    )


def test_reset_emails_are_capped_per_account_from_any_address(
    client: FlaskClient, make_user: MakeUser, caplog: pytest.LogCaptureFixture
) -> None:
    # A new address for every request, so only the account's own cap can stop them (#345).
    make_user("alice")
    replies = [ask_reset(client, "alice@example.com", n) for n in range(MAX_RESET_EMAILS + 2)]
    assert caplog.text.count("Reset your Yearnly password") == MAX_RESET_EMAILS
    # Past the cap, the reply is the same as any other, so it doesn't say the account exists.
    assert all(r.status_code == 302 and r.location == "/login" for r in replies)
    after = client.get("/login").get_data(as_text=True)
    assert "If an account uses that email" in after


def test_links_sent_before_the_cap_still_work(
    client: FlaskClient, make_user: MakeUser, caplog: pytest.LogCaptureFixture
) -> None:
    # Past the cap no new email goes out, but the inbox already holds the hour's links.
    # Each lasts an hour and works until the password changes, so the owner can still
    # reset while someone else keeps asking (#345).
    user = make_user("alice")
    for n in range(MAX_RESET_EMAILS + 1):
        ask_reset(client, "alice@example.com", n)
    assert caplog.text.count("Reset your Yearnly password") == MAX_RESET_EMAILS
    first = reset_link(caplog)
    assert client.post(first, data={"password": NEW, "confirm": NEW}).status_code == 302
    db.session.refresh(user)
    assert check_password_hash(user.password_hash, NEW)


def test_the_reset_email_cap_lifts_after_an_hour(
    client: FlaskClient, make_user: MakeUser, caplog: pytest.LogCaptureFixture
) -> None:
    make_user("alice")
    for n in range(MAX_RESET_EMAILS):
        ask_reset(client, "alice@example.com", n)
    for row in reset_rows():
        row.created_at = utcnow() - timedelta(minutes=61)
    db.session.commit()
    ask_reset(client, "alice@example.com", 99)
    assert caplog.text.count("Reset your Yearnly password") == MAX_RESET_EMAILS + 1


def test_reset_email_rows_never_lock_anyone_out(client: FlaskClient, make_user: MakeUser) -> None:
    make_user("alice")
    for n in range(MAX_RESET_EMAILS + 1):
        ask_reset(client, "alice@example.com", n)
    rows = reset_rows()
    assert len(rows) == MAX_RESET_EMAILS
    assert all(row.ip is None for row in rows)
    assert (
        client.post("/login", data={"identifier": "alice", "password": PASSWORD}).status_code == 302
    )


def test_logins_typed_as_the_marker_do_not_use_up_reset_emails(
    client: FlaskClient, make_user: MakeUser, caplog: pytest.LogCaptureFixture
) -> None:
    user = make_user("alice")
    for _ in range(MAX_RESET_EMAILS + 1):
        client.post("/login", data={"identifier": f"reset-sent:{user.id}", "password": "x"})
    ask_reset(client, "alice@example.com", 1)
    assert caplog.text.count("Reset your Yearnly password") == 1


def test_reset_clears_a_login_lockout(
    client: FlaskClient, make_user: MakeUser, caplog: pytest.LogCaptureFixture
) -> None:
    make_user("alice")
    for _ in range(7):
        client.post("/login", data={"identifier": "alice", "password": "wrong-guess"})
    assert (
        client.post("/login", data={"identifier": "alice", "password": PASSWORD}).status_code == 429
    )
    client.post("/reset", data={"email": "alice@example.com"})
    client.post(reset_link(caplog), data={"password": NEW, "confirm": NEW})
    assert db.session.query(LoginAttempt).filter_by(succeeded=True).count() == 1
    assert client.post("/login", data={"identifier": "alice", "password": NEW}).status_code == 302


def test_mail_failure_keeps_the_same_reply(client: FlaskClient, make_user: MakeUser) -> None:
    make_user("alice")
    with patch("app.mail.send_email", side_effect=smtplib.SMTPException("down")):
        resp = client.post("/reset", data={"email": "alice@example.com"}, follow_redirects=True)
    assert b"If an account uses that email" in resp.data


def test_reset_ends_sessions_from_before_it(
    app: Flask, client: FlaskClient, caplog: pytest.LogCaptureFixture
) -> None:
    # Someone signs up with alice's email and stays logged in (#130).
    squatter = app.test_client()
    squatter.post(
        "/signup",
        data={
            "username": "squatter",
            "email": "alice@example.com",
            "password": PASSWORD,
            "confirm": PASSWORD,
            "adult": "y",
            "rules": "y",
        },
    )
    user = db.session.query(User).filter_by(email="alice@example.com").one()
    assert squatter.get("/profile").status_code == 200

    # Alice claims the account through her inbox.
    client.post("/reset", data={"email": "alice@example.com"})
    client.post(reset_link(caplog), data={"password": NEW, "confirm": NEW})
    db.session.refresh(user)
    assert user.is_verified

    resp = squatter.get("/profile")
    assert resp.status_code == 302
    assert "/login" in resp.location
    assert (
        client.post("/login", data={"identifier": "alice@example.com", "password": NEW}).status_code
        == 302
    )
    assert client.get("/profile").status_code == 200


def test_session_without_current_version_is_anonymous(
    client: FlaskClient, make_user: MakeUser
) -> None:
    user = make_user("alice")
    for stale in (str(user.id), f"{user.id}:{user.session_version + 1}", f"{user.id}:"):
        with client.session_transaction() as session:
            session["_user_id"] = stale
        assert client.get("/profile").status_code == 302


def test_link_does_not_carry_the_password_hash(
    client: FlaskClient, make_user: MakeUser, caplog: pytest.LogCaptureFixture
) -> None:
    user = make_user("alice")
    client.post("/reset", data={"email": "alice@example.com"})
    token = reset_link(caplog).removeprefix("/reset/")
    # Signed, not encrypted: anyone can read the payload without the key (#134).
    valid, payload = URLSafeTimedSerializer("not-the-key").loads_unsafe(token)
    assert not valid
    assert payload == [user.id, password_digest(user.password_hash)]
    assert "scrypt" not in str(payload)


def test_link_bound_to_the_raw_hash_is_refused(client: FlaskClient, make_user: MakeUser) -> None:
    user = make_user("alice")
    token = make_token(user.id, user.password_hash, RESET_PASSWORD)
    assert client.get(f"/reset/{token}").location.endswith("/reset")


def test_claiming_an_unverified_account_clears_its_handles(
    client: FlaskClient, make_user: MakeUser, caplog: pytest.LogCaptureFixture
) -> None:
    # Set up by someone else before the email's owner claimed it (#133).
    user = make_user(
        "alice",
        verified=False,
        venmo_handle="squatter",
        cashapp_handle="squatter",
        paypal_handle="squatter",
        city="Madison",
        state="WI",
    )
    client.post("/reset", data={"email": "alice@example.com"})
    resp = client.post(
        reset_link(caplog), data={"password": NEW, "confirm": NEW}, follow_redirects=True
    )
    assert b"we cleared its payment handles and city" in resp.data
    db.session.refresh(user)
    assert user.is_verified
    assert (user.cashapp_handle, user.venmo_handle, user.paypal_handle) == (None, None, None)
    assert (user.city, user.state) == (None, None)


def test_claiming_a_bare_unverified_account_says_nothing_extra(
    client: FlaskClient, make_user: MakeUser, caplog: pytest.LogCaptureFixture
) -> None:
    make_user("alice", verified=False)
    client.post("/reset", data={"email": "alice@example.com"})
    resp = client.post(
        reset_link(caplog), data={"password": NEW, "confirm": NEW}, follow_redirects=True
    )
    assert b"Your password is changed" in resp.data
    assert b"we cleared" not in resp.data


def test_reset_keeps_a_verified_accounts_handles(
    client: FlaskClient, make_user: MakeUser, caplog: pytest.LogCaptureFixture
) -> None:
    user = make_user("alice", venmo_handle="alice-v", city="Madison", state="WI")
    client.post("/reset", data={"email": "alice@example.com"})
    resp = client.post(
        reset_link(caplog), data={"password": NEW, "confirm": NEW}, follow_redirects=True
    )
    assert b"we cleared" not in resp.data
    db.session.refresh(user)
    assert (user.venmo_handle, user.city, user.state) == ("alice-v", "Madison", "WI")
