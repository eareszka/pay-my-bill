import re
from typing import Any

from flask import (
    Blueprint,
    abort,
    current_app,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from flask_login import current_user
from werkzeug.wrappers import Response

from app import feed, show_less, stripe_pay
from app.door_photos import door_photos
from app.models import PostCategory, PostKind
from app.photos import LocalStore, store
from app.routes.auth import safe_next
from app.static_cache import front_door_page

bp = Blueprint("main", __name__)

PHOTO_KEY = re.compile(r"posts/[0-9a-f]{32}\.webp")


@bp.get("/")
def home() -> str | Response:
    # The how-it-works story is for new visitors (#120); everyone else, and old feed links, go on.
    # Tracking tags on a shared link (?utm_source=, ?fbclid=) still show the story.
    args: dict[str, Any] = {k: v for k, v in request.args.items() if k in ("kind", "n")}
    if current_user.is_authenticated or args:
        return redirect(url_for("main.index", **args))
    return front_door_page(
        render_template(
            "home.html",
            help_photos=door_photos(funded=False),
            ask_photos=door_photos(funded=True),
            prefetch=[url_for("main.how", path="help"), url_for("main.how", path="ask")],
        )
    )


# Each door opens its own story, one step per page, so Back and links work without JavaScript.
STORY_STEPS = {"help": 3, "ask": 3}
# Steps that were cut (#198) send old links to the story's last step.
RETIRED_STEPS = {("help", 4): 3}


@bp.get("/how/<any(help, ask):path>", defaults={"step": 1})
@bp.get("/how/<any(help, ask):path>/<int:step>")
def how(path: str, step: int) -> str | Response:
    total = STORY_STEPS[path]
    if (path, step) in RETIRED_STEPS:
        return redirect(url_for("main.how", path=path, step=RETIRED_STEPS[path, step]), 301)
    if not 1 <= step <= total:
        abort(404)
    other = "ask" if path == "help" else "help"
    # Each step carries three of its door's photos, so neighboring steps never show the same ones.
    pool = door_photos(funded=path == "ask")
    start = (step - 1) % 2 * 3
    html = render_template(
        "how/story.html",
        path=path,
        other=other,
        step=step,
        total=total,
        photos=pool[start : start + 3],
        prefetch=story_neighbors(path, step, total),
    )
    return front_door_page(html) if not current_user.is_authenticated else html


def story_neighbors(path: str, step: int, total: int) -> list[str]:
    # The pages one tap away, fetched ahead so Next and Back open at once (#219).
    if current_user.is_authenticated:
        return []
    back = url_for("main.how", path=path, step=step - 1) if step > 1 else url_for("main.home")
    if step < total:
        return [url_for("main.how", path=path, step=step + 1), back]
    return [back]  # Sign up carries a form token, so it's never kept or fetched ahead.


@bp.get("/feed")
def index() -> str:
    # A scrolling list of cards (ADR 0021). Old ?n= links from the one-ticket stack open the top.
    kind = request.args.get("kind", type=PostKind)
    less = show_less.chosen()
    through = feed.Cursor.parse(request.args.get("through"))
    page = feed.page_through(kind, less, through) if through else feed.first_page(kind, less)
    undo = request.args.get("undo", type=PostCategory)
    return render_template(
        "feed/index.html",
        page=page,
        kind=kind.value if kind else None,
        less=less,
        undo=undo if undo in less else None,
        continued=False,
        cursor=lambda post: feed.Cursor.of(post).dump(),
    )


@bp.get("/feed/page")
def feed_page() -> str:
    """The next page of cards: a fragment for feed.js, or a whole page without JavaScript."""
    kind = request.args.get("kind", type=PostKind)
    after = feed.Cursor.parse(request.args.get("after"))
    if after is None:
        abort(404)
    less = show_less.chosen()
    page = feed.page_after(kind, less, after, request.args.get("t", type=int))
    template = "feed/_page.html" if request.args.get("fragment") else "feed/index.html"
    return render_template(
        template,
        page=page,
        kind=kind.value if kind else None,
        less=less,
        undo=None,
        continued=True,
        cursor=lambda post: feed.Cursor.of(post).dump(),
    )


def category_or_404(value: str) -> PostCategory:
    if value not in show_less.VALUES:
        abort(404)
    return PostCategory(value)


def kept_or_back() -> Response:
    """The feed script folds the card where it is, so it needs only the cookie; a plain form
    post goes back to the page it came from (#322)."""
    if request.headers.get("X-Requested-With") == "fetch":
        return Response(status=204)
    return redirect(safe_next(request.form.get("next")))


@bp.post("/feed/less/<category>")
def less(category: str) -> Response:
    response = kept_or_back()
    show_less.save(show_less.chosen() | {category_or_404(category)}, response)
    return response


@bp.post("/feed/more/<category>")
def more(category: str) -> Response:
    response = kept_or_back()
    show_less.save(show_less.chosen() - {category_or_404(category)}, response)
    return response


def static_dir() -> str:
    return str(current_app.static_folder)


@bp.get("/manifest.webmanifest")
def manifest() -> Response:
    response = send_from_directory(
        static_dir(), "manifest.webmanifest", mimetype="application/manifest+json"
    )
    response.cache_control.no_cache = True
    return response


@bp.get("/sw.js")
def service_worker() -> Response:
    # Served from the root so it can catch every page; always rechecked so updates land.
    response = send_from_directory(static_dir(), "js/sw.js", mimetype="text/javascript")
    response.cache_control.no_cache = True
    return response


@bp.get("/offline")
def offline() -> str:
    return render_template("offline.html")


@bp.get("/rules")
def rules() -> str:
    return render_template("rules.html")


@bp.get("/terms")
def terms() -> str:
    return render_template("legal/terms.html", card_fee=stripe_pay.fee_terms())


@bp.get("/privacy")
def privacy() -> str:
    return render_template("legal/privacy.html")


@bp.get("/support")
def support() -> str:
    # The App Store listing links here (#264).
    return render_template("legal/support.html")


@bp.get("/media/<path:key>")
def media(key: str) -> Response:
    # Local photos only; in production they come straight from the R2 bucket.
    photo_store = store()
    if not isinstance(photo_store, LocalStore) or not PHOTO_KEY.fullmatch(key):
        abort(404)
    return send_from_directory(photo_store.root, key, mimetype="image/webp", max_age=31536000)
