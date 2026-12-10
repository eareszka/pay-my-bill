"""The app's push devices and switch (#261, ADR 0025)."""

from flask import Blueprint, abort, flash, redirect, request, url_for
from flask_login import current_user
from werkzeug.wrappers import Response

from app import push
from app.auth import login_required
from app.extensions import db

bp = Blueprint("push", __name__, url_prefix="/push")


@bp.post("/devices")
@login_required
def add_device() -> tuple[str, int]:
    """The iOS shell posts its token here once notifications are allowed."""
    token = (request.form.get("token") or "").strip()
    if not push.valid_token(token):
        abort(400)
    push.remember(current_user, token)
    return "", 204


@bp.post("/settings")
@login_required
def settings() -> Response:
    current_user.push_on = request.form.get("push_on") == "1"
    db.session.commit()
    flash(
        "Push notifications are on." if current_user.push_on else "Push notifications are off.",
        "success",
    )
    return redirect(url_for("profile.edit", _anchor="push"))
