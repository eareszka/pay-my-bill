from pathlib import Path

import pytest
from flask.testing import FlaskClient

from app import create_app
from app.security import content_security_policy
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
    assert client.get("/static/css/app.css").headers["Cache-Control"] == "no-cache"
    assert client.get("/sw.js").headers["Cache-Control"] == "no-cache"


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
