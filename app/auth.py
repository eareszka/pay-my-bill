from collections.abc import Callable
from datetime import datetime, timedelta
from functools import wraps
from typing import Any, cast

import flask_login
from flask import abort, flash, redirect, request, url_for
from flask_login import current_user
from sqlalchemy import ColumnElement, delete, func, select
from werkzeug.wrappers import Response

from app.extensions import db, login_manager
from app.models import LoginAttempt, User, utcnow

MAX_FAILED_LOGINS = 5
MAX_FAILED_LOGINS_PER_IP = 20
LOGIN_WINDOW = timedelta(minutes=15)
# Signup's email plus two resends an hour, so one account can't drain the
# daily email quota (#14).
MAX_VERIFY_EMAILS = 3
VERIFY_EMAIL_WINDOW = timedelta(hours=1)
# Reset emails per account an hour, whatever network asks, so one inbox can't be flooded
# by requests spread across addresses (#345).
MAX_RESET_EMAILS = 3
RESET_EMAIL_WINDOW = timedelta(hours=1)
# Room for a household or campus network behind one address, not a farm of
# accounts or a stream of verification emails to strangers (#137).
MAX_SIGNUPS_PER_IP = 10
SIGNUP_WINDOW = timedelta(hours=1)
# The colon keeps it apart from every username, like "reset:" and "verify:".
SIGNUP_IDENTIFIER = "signup:"
# Far past the longest throttle window above, so pruning never lifts a limit (#15).
KEEP_ATTEMPTS = timedelta(days=7)


def prune_login_attempts() -> int:
    """Delete throttle rows no limit can still use; returns how many went."""
    result = db.session.execute(
        delete(LoginAttempt).where(LoginAttempt.created_at < utcnow() - KEEP_ATTEMPTS)
    )
    db.session.commit()
    return int(getattr(result, "rowcount", 0) or 0)


def load_user(user_id: str) -> User | None:
    id_, _, version = user_id.partition(":")
    try:
        user = db.session.get(User, int(id_))
    except ValueError:
        return None
    # A deleted or banned account's sessions end on their next request, and so
    # does any session from before the password was last reset.
    if user is None or user.is_deleted or user.is_banned or version != str(user.session_version):
        return None
    return user


def unauthorized() -> Response:
    flash("Please log in to continue.", "info")
    # A POST-only page can't be reopened with the GET that follows login.
    next_ = request.full_path.rstrip("?") if request.method == "GET" else None
    return redirect(url_for("auth.login", next=next_))


login_manager.user_loader(load_user)
login_manager.unauthorized_handler(unauthorized)


def _failures_since(since: datetime, *where: ColumnElement[bool]) -> int:
    count = db.session.scalar(
        select(func.count())
        .select_from(LoginAttempt)
        .where(*where, LoginAttempt.succeeded.is_(False), LoginAttempt.created_at >= since)
    )
    return count or 0


def begin_login_attempt(identifier: str, ip: str | None) -> LoginAttempt | None:
    """Record the attempt as failed, then return it unless the caller is rate-limited.

    Inserting before counting means concurrent requests can't all slip under the limit.
    """
    attempt = LoginAttempt(identifier=identifier, ip=ip, succeeded=False)
    db.session.add(attempt)
    db.session.commit()
    window_start = utcnow() - LOGIN_WINDOW
    same_caller = (LoginAttempt.identifier == identifier, LoginAttempt.ip == ip)
    last_success = db.session.scalar(
        select(func.max(LoginAttempt.created_at)).where(
            *same_caller, LoginAttempt.succeeded.is_(True), LoginAttempt.created_at >= window_start
        )
    )
    if (
        _failures_since(last_success or window_start, *same_caller) > MAX_FAILED_LOGINS
        or _failures_since(window_start, LoginAttempt.ip == ip) > MAX_FAILED_LOGINS_PER_IP
    ):
        return None
    return attempt


def _allow_email(user_id: int, kind: str, limit: int, window: timedelta) -> bool:
    """Record an email of this kind to the user, unless the window already holds the limit.

    The user's row is locked first, so requests at the same moment can't all count under
    the limit. Rows have no IP, so they never count toward the per-IP login throttle.
    """
    db.session.execute(select(User.id).where(User.id == user_id).with_for_update())
    identifier = f"{kind}:{user_id}"
    since = utcnow() - window
    # Only rows written here, which have no IP: a login typed as "verify:<id>" stores
    # the caller's IP, so it can't use up someone else's emails (#179).
    mine = (LoginAttempt.identifier == identifier, LoginAttempt.ip.is_(None))
    if _failures_since(since, *mine) >= limit:
        return False
    db.session.add(LoginAttempt(identifier=identifier, ip=None, succeeded=False))
    db.session.commit()
    return True


def allow_verification_email(user_id: int) -> bool:
    """Record a verification email for the user, unless they've hit the hourly limit."""
    return _allow_email(user_id, "verify", MAX_VERIFY_EMAILS, VERIFY_EMAIL_WINDOW)


def allow_reset_email(user_id: int) -> bool:
    """Record a password-reset email for the user, unless they've hit the hourly limit."""
    return _allow_email(user_id, "reset-sent", MAX_RESET_EMAILS, RESET_EMAIL_WINDOW)


def allow_signup(ip: str | None) -> bool:
    """Record a signup attempt from this address, then say whether it's under the limit.

    Rows are marked succeeded so they never count toward the login lockout.
    """
    db.session.add(LoginAttempt(identifier=SIGNUP_IDENTIFIER, ip=ip, succeeded=True))
    db.session.commit()
    count = db.session.scalar(
        select(func.count())
        .select_from(LoginAttempt)
        .where(
            LoginAttempt.identifier == SIGNUP_IDENTIFIER,
            LoginAttempt.ip == ip,
            LoginAttempt.created_at >= utcnow() - SIGNUP_WINDOW,
        )
    )
    return (count or 0) <= MAX_SIGNUPS_PER_IP


def mark_login_succeeded(attempt: LoginAttempt) -> None:
    attempt.succeeded = True
    db.session.commit()


def login_required[F: Callable[..., Any]](view: F) -> F:
    return cast(F, flask_login.login_required(view))


def admin_required[F: Callable[..., Any]](view: F) -> F:
    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        if not current_user.is_admin:
            abort(404)
        return view(*args, **kwargs)

    return login_required(cast(F, wrapped))


def verified_required[F: Callable[..., Any]](view: F) -> F:
    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        if not current_user.is_verified:
            return redirect(url_for("auth.verify_pending"))
        return view(*args, **kwargs)

    return login_required(cast(F, wrapped))
