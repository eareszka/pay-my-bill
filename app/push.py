"""Push notifications to the iOS app, sent straight to Apple's push service (ADR 0025, #261)."""

import contextlib
import re
import time
from concurrent.futures import Future, ThreadPoolExecutor

import httpx
import jwt
from flask import Flask, current_app, session
from sqlalchemy import delete, select

from app.extensions import db
from app.models import PushDevice, User, utcnow
from app.stripe_pay import in_app_shell

APNS_HOST = "https://api.push.apple.com"
APNS_SANDBOX_HOST = "https://api.sandbox.push.apple.com"
TOKEN_RE = re.compile(r"[0-9a-fA-F]{32,200}")
# Apple accepts a provider token for an hour; renew well before that.
JWT_MAX_AGE = 50 * 60
# Apple's reasons for a device token that will never work again.
DEAD_TOKEN_REASONS = {"BadDeviceToken", "DeviceTokenNotForTopic", "Unregistered"}

_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix="push")
_jwt_cache: dict[str, tuple[float, str]] = {}


def enabled() -> bool:
    cfg = current_app.config
    return bool(cfg["APNS_KEY_ID"] and cfg["APNS_TEAM_ID"] and cfg["APNS_KEY_P8"])


def valid_token(token: str) -> bool:
    return bool(TOKEN_RE.fullmatch(token))


def _provider_token() -> str:
    cfg = current_app.config
    key_id = cfg["APNS_KEY_ID"]
    cached = _jwt_cache.get(key_id)
    now = time.time()
    if cached and now - cached[0] < JWT_MAX_AGE:
        return cached[1]
    # Render keeps the .p8 as one line with "\n" in it when pasted that way.
    key = cfg["APNS_KEY_P8"].replace("\\n", "\n")
    token = jwt.encode(
        {"iss": cfg["APNS_TEAM_ID"], "iat": int(now)},
        key,
        algorithm="ES256",
        headers={"kid": key_id},
    )
    _jwt_cache[key_id] = (now, token)
    return token


def _client() -> httpx.Client:
    # One HTTP/2 connection, reused, as Apple asks. Tests put their own in app.extensions.
    client = current_app.extensions.get("apns_client")
    if client is None:
        client = httpx.Client(http2=True, timeout=10)
        current_app.extensions["apns_client"] = client
    return client


def wants_push(user: User) -> bool:
    return user.push_on and not user.is_banned and not user.is_deleted


def _send(token: str, title: str, body: str, path: str) -> bool:
    """Send one push. Returns False when Apple says the token is dead."""
    cfg = current_app.config
    host = APNS_SANDBOX_HOST if cfg["APNS_SANDBOX"] else APNS_HOST
    response = _client().post(
        f"{host}/3/device/{token}",
        json={"aps": {"alert": {"title": title, "body": body}, "sound": "default"}, "url": path},
        headers={
            "authorization": f"bearer {_provider_token()}",
            "apns-topic": cfg["APNS_TOPIC"],
            "apns-push-type": "alert",
            "apns-priority": "10",
        },
    )
    if response.status_code == httpx.codes.OK:
        return True
    reason = ""
    with contextlib.suppress(ValueError):
        reason = response.json().get("reason", "")
    if response.status_code == httpx.codes.GONE or reason in DEAD_TOKEN_REASONS:
        return False
    if reason == "ExpiredProviderToken":
        _jwt_cache.clear()
    current_app.logger.warning("Push not sent: %s %s", response.status_code, reason)
    return True


def notify(user_id: int, title: str, body: str, path: str) -> int:
    """Push to every device of one user. Returns how many pushes went out."""
    if not enabled():
        return 0
    user = db.session.get(User, user_id)
    if user is None or not wants_push(user):
        return 0
    tokens = list(db.session.scalars(select(PushDevice.token).where(PushDevice.user_id == user_id)))
    sent = 0
    dead = []
    for token in tokens:
        if _send(token, title, body, path):
            sent += 1
        else:
            dead.append(token)
    if dead:
        db.session.execute(delete(PushDevice).where(PushDevice.token.in_(dead)))
        db.session.commit()
    return sent


def notify_safely(user_id: int, title: str, body: str, path: str) -> None:
    """notify() for jobs: a push is best effort, so a failure is logged, never raised."""
    try:
        notify(user_id, title, body, path)
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Could not push %r", title)


def _deliver(app: Flask, user_id: int, title: str, body: str, path: str) -> None:
    with app.app_context():
        notify_safely(user_id, title, body, path)


def notify_later(user_id: int, title: str, body: str, path: str) -> Future[None] | None:
    """Push off the request path. A failure is logged, never raised, like send_later."""
    app: Flask = current_app._get_current_object()  # type: ignore[attr-defined]
    if not enabled():
        return None
    if app.config["MAIL_ASYNC"]:
        return _pool.submit(_deliver, app, user_id, title, body, path)
    _deliver(app, user_id, title, body, path)
    return None


def remember(user: User, token: str) -> None:
    """Point a device at this user, moving it from whoever had it before."""
    device = db.session.scalar(select(PushDevice).where(PushDevice.token == token))
    if device is None:
        db.session.add(PushDevice(user_id=user.id, token=token))
    else:
        device.user_id = user.id
        device.last_seen_at = utcnow()
    db.session.commit()


def forget(user: User, token: str) -> None:
    db.session.execute(
        delete(PushDevice).where(PushDevice.token == token, PushDevice.user_id == user.id)
    )
    db.session.commit()


def ask_for_push() -> None:
    """Have the app offer push on the next page, right after a gift or a post (#261)."""
    if in_app_shell():
        session["push_ask"] = True
