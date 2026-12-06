import hmac
from base64 import urlsafe_b64encode
from urllib.parse import urlsplit

from flask import Flask, current_app, g, request
from flask_login import current_user
from werkzeug.wrappers import Response

# Card gifts, Connect onboarding, and the Express dashboard post to us, then
# redirect to Stripe. Chrome checks form-action on every hop, and Stripe may
# bounce between its own hosts, so any Stripe host is allowed.
STRIPE_FORM_TARGETS = "https://*.stripe.com"
HSTS = "max-age=31536000; includeSubDomains"
# Names the signed-in session in a cookie scripts can read. A signed-in page carries the same
# name, so a copy that Back brings out of the browser's page cache can tell its login is over
# (#344). Both it and the session cookie last until the browser closes.
SIGNED_IN_AS = "signed_in_as"


def _origin(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}" if parts.scheme and parts.netloc else ""


def content_security_policy(photo_url: str) -> str:
    # blob: lets the new-post photo boxes preview the poster's own picks (#279).
    images = " ".join(filter(None, ("'self'", "blob:", _origin(photo_url))))
    return "; ".join(
        (
            "default-src 'self'",
            f"img-src {images}",
            # The progress meter sets its fill with a style attribute.
            "style-src 'self'",
            "style-src-attr 'unsafe-inline'",
            "script-src 'self'",
            "object-src 'none'",
            "base-uri 'none'",
            f"form-action 'self' {STRIPE_FORM_TARGETS}",
            "frame-ancestors 'none'",
        )
    )


def marker_for(session_id: str) -> str:
    """The name of a signed-in session (#344): the user id and session version, keyed.

    Every page of the session gets the same name, even pages rendered at the same moment,
    while another account or a password reset (which bumps the version) gets a new one.
    """
    secret = current_app.config["SECRET_KEY"]
    key = secret if isinstance(secret, bytes) else str(secret).encode()
    digest = hmac.digest(key, f"{SIGNED_IN_AS}:{session_id}".encode(), "sha256")
    return urlsafe_b64encode(digest[:12]).decode()


def signed_in_marker() -> str:
    """For base.html: the signed-in visitor's name (#344)."""
    return marker_for(current_user.get_id())


def keep_private(response: Response) -> None:
    """Keep signed-in pages out of the browser's caches, and track the login's name (#344).

    Only a user this request already loaded counts, so a response that never touched the
    account (a static file, /health) costs no database query and keeps its own caching.
    """
    user = g.get("_login_user")
    if user is None:
        return
    cookie = {"secure": current_app.config["SESSION_COOKIE_SECURE"], "samesite": "Lax"}
    if not user.is_authenticated:
        if SIGNED_IN_AS in request.cookies:
            response.delete_cookie(SIGNED_IN_AS, **cookie)
        return
    response.headers.setdefault("Cache-Control", "no-store")
    marker = marker_for(user.get_id())
    if request.cookies.get(SIGNED_IN_AS) != marker:
        response.set_cookie(SIGNED_IN_AS, marker, **cookie)


def init_app(app: Flask) -> None:
    https = app.config["APP_URL"].startswith("https://")
    policy = content_security_policy(app.config["R2_PUBLIC_URL"])
    app.jinja_env.globals["signed_in_marker"] = signed_in_marker

    @app.after_request
    def headers(response: Response) -> Response:
        response.headers.setdefault("Content-Security-Policy", policy)
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        if https:
            response.headers.setdefault("Strict-Transport-Security", HSTS)
        keep_private(response)
        return response
