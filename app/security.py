from secrets import token_urlsafe
from urllib.parse import urlsplit

from flask import Flask, current_app, g, request, session
from werkzeug.wrappers import Response

# Card gifts, Connect onboarding, and the Express dashboard post to us, then
# redirect to Stripe. Chrome checks form-action on every hop, and Stripe may
# bounce between its own hosts, so any Stripe host is allowed.
STRIPE_FORM_TARGETS = "https://*.stripe.com"
HSTS = "max-age=31536000; includeSubDomains"
# Names the current login in a cookie scripts can read. A signed-in page carries the same name,
# so a copy that Back brings out of the browser's page cache can tell its login is over (#344).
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


def signed_in_marker() -> str:
    """A random name for this login, made when its first signed-in page renders (#344)."""
    marker: str = session.setdefault(SIGNED_IN_AS, token_urlsafe(12))
    return marker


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
    marker = session.get(SIGNED_IN_AS)
    if marker and request.cookies.get(SIGNED_IN_AS) != marker:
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
