"""Discover (#334): find an ask by its words or a person by name, or browse by kind of ask.

Read-only queries over what's already stored (owner, #320). Search sees only what the feed would:
open posts, never across a block, and people who are verified, not banned and not deleted.
"""

from flask import Blueprint, render_template, request
from flask_login import current_user
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import joinedload

from app import leaderboard
from app.blocks import visible_people, visible_posts
from app.extensions import db
from app.models import DELETED_EMAIL_DOMAIN, Post, PostCategory, User, open_posts

bp = Blueprint("discover", __name__)

QUERY_MIN = 2
QUERY_MAX = 80
RESULTS = 20
PEOPLE = 10
RAIL = 3


def _like(words: str) -> str:
    """A LIKE pattern that matches the words as typed, wildcards included."""
    escaped = words.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _open() -> Select[Post]:
    return select(Post).options(joinedload(Post.user)).where(open_posts(), visible_posts())


def _newest(query: Select[Post], limit: int) -> list[Post]:
    newest = query.order_by(Post.created_at.desc(), Post.id.desc()).limit(limit)
    return list(db.session.scalars(newest))


def search_posts(words: str) -> list[Post]:
    like = _like(words)
    matches = or_(Post.title.ilike(like, escape="\\"), Post.body.ilike(like, escape="\\"))
    return _newest(_open().where(matches), RESULTS)


def search_people(words: str) -> list[User]:
    # Usernames are stored in lowercase, so the shortest, closest names come first.
    query = (
        select(User)
        .where(
            User.username.ilike(_like(words.lower()), escape="\\"),
            User.email_verified_at.is_not(None),
            User.banned_at.is_(None),
            ~User.email.endswith(DELETED_EMAIL_DOMAIN),
            visible_people(),
        )
        .order_by(func.length(User.username), User.username)
        .limit(PEOPLE)
    )
    return list(db.session.scalars(query))


def by_category(category: PostCategory) -> list[Post]:
    return _newest(_open().where(Post.category == category), RESULTS)


def almost_there() -> list[Post]:
    """Open asks closest to their goal, by confirmed gifts (ADR 0004).

    Ranked in Python: fine at beta size, worth a query of its own if the feed grows large.
    """
    going = [post for post in db.session.scalars(_open()) if 0 < post.progress_percent < 100]
    return sorted(going, key=lambda post: (-post.progress_percent, -post.id))[:RAIL]


def new_posters() -> list[Post]:
    first_timers = select(Post.user_id).group_by(Post.user_id).having(func.count(Post.id) == 1)
    return _newest(_open().where(Post.user_id.in_(first_timers)), RAIL)


def near(viewer: User) -> list[Post]:
    """Asks from the viewer's own state (self-reported, never GPS), not their own."""
    if not viewer.state:
        return []
    query = _open().join(User, Post.user_id == User.id).where(User.state == viewer.state)
    return _newest(query.where(Post.user_id != viewer.id), RAIL)


@bp.get("/discover")
def index() -> str:
    words = (request.args.get("q") or "").strip()[:QUERY_MAX]
    category = request.args.get("category", type=PostCategory)
    viewer: User | None = current_user if current_user.is_authenticated else None
    context: dict[str, object] = {
        "q": words,
        "too_short": 0 < len(words) < QUERY_MIN,
        "category": category,
        "categories": list(PostCategory),
    }
    if len(words) >= QUERY_MIN:
        context.update(posts=search_posts(words), people=search_people(words))
    elif category:
        context.update(posts=by_category(category))
    elif not words:
        week = leaderboard.rank(leaderboard.Scope.GLOBAL, leaderboard.Period.WEEK, viewer)
        context.update(
            almost=almost_there(),
            newcomers=new_posters(),
            nearby=near(viewer) if viewer else [],
            region=viewer.state if viewer else None,
            helpers=week[:RAIL],
        )
    return render_template("discover/index.html", **context)
