import re
from pathlib import Path

import pytest
from flask import Flask, g
from flask.testing import FlaskClient
from werkzeug.test import TestResponse

from app import create_app
from app.extensions import db
from app.security import SIGNED_IN_AS, content_security_policy
from tests.conftest import MakeUser, login_as


def test_every_response_sends_security_headers(client: FlaskClient) -> None:
    for path in ("/", "/login", "/no-such-page"):
        headers = client.get(path).headers
        policy = headers["Content-Security-Policy"]
        assert "script-src 'self'" in policy
        assert "frame-ancestors 'none'" in policy
        assert "form-action 'self' https://*.stripe.com;" in policy
        assert headers["X-Frame-Options"] == "DENY"
        assert headers["X-Content-Type-Options"] == "nosniff"
        assert headers["Referrer-Policy"] == "same-origin"
        # Tests run on http://localhost, so no HSTS.
        assert "Strict-Transport-Security" not in headers


def test_signed_in_pages_are_never_stored(client: FlaskClient, make_user: MakeUser) -> None:
    # Back on a shared device can't bring up the last person's pages (#344).
    login_as(client, make_user("sam", is_admin=True))
    for path in ("/feed", "/profile", "/activity", "/admin", "/no-such-page"):
        resp = client.get(path)
        assert resp.status_code in (200, 404), path
        assert resp.headers["Cache-Control"] == "no-store", path


def test_other_responses_keep_their_own_caching(client: FlaskClient, make_user: MakeUser) -> None:
    # The logged-out front door is kept briefly so a prefetched step opens at once (#219).
    assert client.get("/").headers["Cache-Control"] == "private, max-age=60"
    assert "Cache-Control" not in client.get("/login").headers
    login_as(client, make_user())
    g.pop("_login_user", None)  # requests in a test share g (AGENTS.md)
    # Load the signed-in user first, so the static responses below see one in g.
    assert client.get("/feed").headers["Cache-Control"] == "no-store"
    assert client.get("/static/css/app.css").headers["Cache-Control"] == "no-cache"
    assert client.get("/sw.js").headers["Cache-Control"] == "no-cache"


def test_responses_that_never_load_the_user_skip_the_check(
    client: FlaskClient, make_user: MakeUser
) -> None:
    # A response that never used the account doesn't look it up or change its caching.
    login_as(client, make_user())
    resp = client.get("/health")
    assert "Cache-Control" not in resp.headers
    assert not resp.headers.getlist("Set-Cookie")


def set_cookies(resp: TestResponse, name: str) -> list[str]:
    return [c for c in resp.headers.getlist("Set-Cookie") if c.startswith(f"{name}=")]


def marker_in(resp: TestResponse) -> str:
    match = re.search(r'<meta name="signed-in-as" content="([\w-]+)">', resp.get_data(as_text=True))
    assert match is not None
    return match.group(1)


def test_signed_in_pages_carry_the_logins_name(client: FlaskClient, make_user: MakeUser) -> None:
    # A copy Back brings out of the page cache compares it with the cookie, which logout
    # clears, and reloads if they differ (#344, static/js/signed-in.js).
    assert "signed-in-as" not in client.get("/login").get_data(as_text=True)
    login_as(client, make_user())
    g.pop("_login_user", None)  # requests in a test share g (AGENTS.md)
    first = client.get("/profile")
    mark = marker_in(first)
    [cookie] = set_cookies(first, SIGNED_IN_AS)
    assert cookie.startswith(f"{SIGNED_IN_AS}={mark};")
    # Scripts can read it; other sites' requests don't carry it.
    assert "HttpOnly" not in cookie
    assert "SameSite=Lax" in cookie
    # The same login keeps its name, and the cookie isn't sent again.
    later = client.get("/activity")
    assert marker_in(later) == mark
    assert not set_cookies(later, SIGNED_IN_AS)
    g.pop("_login_user", None)
    assert not set_cookies(client.get("/static/css/app.css"), SIGNED_IN_AS)
    [gone] = set_cookies(client.post("/logout"), SIGNED_IN_AS)
    assert "Max-Age=0" in gone


def test_another_account_or_a_reset_gets_another_name(
    client: FlaskClient, make_user: MakeUser
) -> None:
    alice, bob = make_user("alice"), make_user("bob")
    login_as(client, alice)
    first = marker_in(client.get("/profile"))
    client.post("/logout")
    login_as(client, bob)
    g.pop("_login_user", None)
    assert marker_in(client.get("/profile")) != first
    client.post("/logout")
    # A password reset ends alice's sessions by bumping their version.
    alice.end_sessions()
    db.session.commit()
    login_as(client, alice)
    g.pop("_login_user", None)
    assert marker_in(client.get("/profile")) != first


def test_pages_rendered_at_once_agree_on_the_name(app: Flask, make_user: MakeUser) -> None:
    # Two tabs opened together right after login get the same name (no race to store one).
    user = make_user()
    tabs = [app.test_client(), app.test_client()]
    for tab in tabs:
        login_as(tab, user)
    names = []
    for tab in tabs:
        g.pop("_login_user", None)
        names.append(marker_in(tab.get("/profile")))
    assert names[0] == names[1]


def test_photos_may_come_from_the_r2_origin() -> None:
    policy = content_security_policy("https://pub-abc.r2.dev/some/path")
    assert "img-src 'self' blob: https://pub-abc.r2.dev;" in policy
    assert "img-src 'self' blob:;" in content_security_policy("")
    # Our own photo domain (#289) is just another R2_PUBLIC_URL.
    policy = content_security_policy("https://photos.yearnly.app/")
    assert "img-src 'self' blob: https://photos.yearnly.app;" in policy


@pytest.mark.parametrize(
    ("app_url", "secure"), [("https://pay.example", True), ("http://localhost:5000", False)]
)
def test_cookie_and_hsts_follow_app_url(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, app_url: str, secure: bool
) -> None:
    monkeypatch.setenv("APP_URL", app_url)
    app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "PHOTO_DIR": str(tmp_path),
        }
    )
    assert app.config["SESSION_COOKIE_SECURE"] is secure
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"
    # CSRF is on here, so the login form writes a session cookie.
    resp = app.test_client().get("/login")
    cookie = resp.headers["Set-Cookie"]
    assert "SameSite=Lax" in cookie
    assert ("; Secure" in cookie) is secure
    assert ("Strict-Transport-Security" in resp.headers) is secure
    if secure:
        assert resp.headers["Strict-Transport-Security"] == "max-age=31536000; includeSubDomains"
