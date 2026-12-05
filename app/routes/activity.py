"""Activity (#334): what needs you, behind the bell.

Gifts waiting for your confirmation, results updates you owe, news of gifts that were confirmed,
and every gift you've sent. It gathers what lived on your profile before the rebuild.
"""

from flask import Blueprint, render_template, request
from flask_login import current_user

from app.auth import login_required
from app.extensions import db
from app.models import User
from app.rewards import confirmed_gifts, progress
from app.routes.gifts import MY_GIFTS_LIMIT, gift_news, pending_for, sent_by
from app.routes.posts import posts_owing_update

bp = Blueprint("activity", __name__)


@bp.get("/activity")
@login_required
def index() -> str:
    user: User = current_user
    seen_before = user.gifts_seen_at
    news = gift_news(user)
    page = render_template(
        "activity/index.html",
        to_confirm=pending_for(user),
        disputing=request.args.get("dispute", type=int),
        owed=posts_owing_update(user),
        news=news,
        helped=progress(confirmed_gifts(user)).people_helped if news else 0,
        sent=sent_by(user),
        sent_limit=MY_GIFTS_LIMIT,
    )
    # The news counts as seen only once its page rendered, and a visit with none writes nothing.
    if user.gifts_seen_at != seen_before:
        db.session.commit()
    return page
