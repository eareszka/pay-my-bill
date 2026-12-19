"""Every route's guard, read from the URL map (#364).

A new route fails here until it's sorted into a group below. A POST is public or sends a
logged-out visitor to log in, and so does a private page. An admin route is a 404 for anyone
else signed in, and a route that changes a post, or a gift on it, is a 404 for anyone but the
poster. Both also let the right person in, so each 404 is the guard's. Each route's own tests
cover what it does once let in.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from flask import Flask, g
from flask.testing import FlaskClient
from sqlalchemy import func, inspect, select
from werkzeug.routing import Rule

from app.extensions import db
from app.models import Donation, Post, Report, ReportReason, User
from tests.conftest import MakeUser, login_as
from tests.integration.test_gifts_page import add_gift, add_post

# POSTs anyone may send: the way in and out, the emailed gift answer (its link is the key),
# feed preferences kept in a cookie, and Stripe's signed webhook.
PUBLIC_POSTS = frozenset(
    {
        "auth.login",
        "auth.logout",
        "auth.reset_password",
        "auth.reset_request",
        "auth.signup",
        "card.webhook",
        "gifts.answer_post",
        "main.less",
        "main.more",
    }
)
# POSTs any signed-in user may send: they change only the sender's own account, settings, or
# block list, or file a report about someone.
SELF_POSTS = frozenset(
    {
        "auth.verify_resend",
        "posts.new",
        "profile.block",
        "profile.delete_account",
        "profile.edit",
        "profile.unblock",
        "push.add_device",
        "push.settings",
        "reports.user",
        "stripe.connect",
        "stripe.dashboard",
    }
)
# Pages anyone may open. The emailed links (verify, gift answer, reset) carry their own key.
PUBLIC_PAGES = frozenset(
    {
        "auth.login",
        "auth.reset_password",
        "auth.reset_request",
        "auth.signup",
        "auth.verify",
        "discover.index",
        "gifts.answer",
        "health.health",
        "leaders.index",
        "main.feed_page",
        "main.home",
        "main.how",
        "main.index",
        "main.manifest",
        "main.media",
        "main.offline",
        "main.privacy",
        "main.rules",
        "main.service_worker",
        "main.support",
        "main.terms",
        "posts.chat",
        "posts.chip_in",
        "posts.show",
        "profile.show",
        "static",
    }
)
# Pages only for someone logged in.
PRIVATE_PAGES = frozenset(
    {
        "activity.index",
        "admin.numbers",
        "admin.queue",
        "auth.verify_pending",
        "gifts.index",
        "posts.edit",
        "posts.mine",
        "posts.new",
        "profile.edit",
        "reports.post",
        "reports.user",
        "stripe.done",
        "stripe.refresh",
    }
)
# What someone else may do to a post: chip in, pay by card, react, or report it.
VISITOR_ACTIONS = frozenset({"card.checkout", "gifts.create", "posts.react", "reports.post"})
# What only the poster may do to a post, or to a gift on it, with any URL value it needs.
OWNER_ONLY: tuple[tuple[str, str, dict[str, str]], ...] = (
    ("posts.close", "POST", {}),
    ("posts.delete", "POST", {}),
    ("posts.delete_photo", "POST", {}),
    ("posts.delete_update_photo", "POST", {}),
    ("posts.edit", "GET", {}),
    ("posts.edit", "POST", {}),
    ("posts.update", "POST", {}),
    ("gifts.resolve", "POST", {"action": "confirm"}),
    ("gifts.resolve", "POST", {"action": "dispute"}),
)
# Every admin route.
ADMIN_ROUTES = (
    ("admin.queue", "GET"),
    ("admin.numbers", "GET"),
    ("admin.approve", "POST"),
    ("admin.ban", "POST"),
    ("admin.ban_cluster", "POST"),
    ("admin.dismiss", "POST"),
    ("admin.remove", "POST"),
    ("admin.remove_photo", "POST"),
    ("admin.remove_update_photo", "POST"),
)


@dataclass
class World:
    poster: User
    donor: User
    stranger: User
    post: Post
    gift: Donation
    report: Report

    def values(self) -> dict[str, Any]:
        """A value for every URL argument, naming this world's rows."""
        return {
            "action": "confirm",
            "category": "rent",
            "donation_id": self.gift.id,
            "filename": "app.css",
            "key": "none.webp",
            "kind": "kudos",
            "path": "help",
            "post_id": self.post.id,
            "report_id": self.report.id,
            "step": 1,
            "token": "x",
            "user_id": self.poster.id,
            "username": self.poster.username,
        }

    def state(self) -> tuple[object, ...]:
        """What a let-through request could change: every table's size, and every column of
        the world's post, gift, report, and poster."""
        db.session.expire_all()
        sizes = tuple(
            db.session.scalar(select(func.count()).select_from(table))
            for table in db.metadata.sorted_tables
        )
        rows = tuple(
            {attr.key: getattr(row, attr.key) for attr in inspect(row).mapper.column_attrs}
            for row in (self.post, self.gift, self.report, self.poster)
        )
        return sizes, rows


@pytest.fixture
def world(make_user: MakeUser) -> World:
    poster = make_user("maria_g", venmo_handle="@maria-g")
    donor, stranger = make_user("dev_tom"), make_user("kayla")
    post = add_post(poster)
    post.photo_key, post.update_photo_key = "a" * 32 + ".webp", "b" * 32 + ".webp"
    report = Report(reporter=donor, post=post, reason=ReportReason.SPAM)
    db.session.add(report)
    db.session.commit()
    return World(poster, donor, stranger, post, add_gift(post, donor), report)


def rules(app: Flask, method: str) -> Iterator[Rule]:
    """Each route that answers the method."""
    return (rule for rule in app.url_map.iter_rules() if method in (rule.methods or ()))


def path(app: Flask, endpoint: str, method: str, world: World, **chosen: str) -> str:
    rule = next(rule for rule in rules(app, method) if rule.endpoint == endpoint)
    values = {**world.values(), **chosen}
    arguments = {name: values[name] for name in rule.arguments}
    return app.url_map.bind("localhost").build(endpoint, arguments, method=method)


def sign_in(client: FlaskClient, user: User) -> None:
    # The test's app context outlives each request, and Flask-Login caches the user in g.
    g.pop("_login_user", None)
    login_as(client, user)


def sends_to_login(response: Any) -> bool:
    return response.status_code == 302 and response.location.startswith("/login")


def test_every_route_is_sorted(app: Flask) -> None:
    # A new route lands here first: decide who may use it, and add it to a group above.
    pages = {rule.endpoint for rule in rules(app, "GET")}
    assert pages == PUBLIC_PAGES | PRIVATE_PAGES
    assert not PUBLIC_PAGES & PRIVATE_PAGES
    owner_only = {endpoint for endpoint, _, _ in OWNER_ONLY}
    admin = {endpoint for endpoint, _ in ADMIN_ROUTES}
    assert {rule.endpoint for rule in app.url_map.iter_rules() if "admin" in rule.endpoint} == admin
    groups = [
        PUBLIC_POSTS,
        SELF_POSTS,
        VISITOR_ACTIONS,
        owner_only,
        admin - {"admin.queue", "admin.numbers"},
    ]
    posts = {rule.endpoint for rule in rules(app, "POST")}
    assert posts == set().union(*groups)
    assert sum(map(len, groups)) == len(posts), "a POST is in more than one group"
    # A route that names a row by id acts on someone's post, gift, or report, so signing in
    # isn't guard enough unless it's a public page: it's the poster's, a visitor's, or an admin's.
    by_id = {
        rule.endpoint
        for rule in app.url_map.iter_rules()
        if any(name.endswith("_id") for name in rule.arguments)
    }
    assert by_id - PUBLIC_PAGES <= owner_only | VISITOR_ACTIONS | admin


def test_logged_out_posts_go_to_log_in(app: Flask, client: FlaskClient, world: World) -> None:
    before = world.state()
    for rule in rules(app, "POST"):
        if rule.endpoint in PUBLIC_POSTS:
            continue
        response = client.post(path(app, rule.endpoint, "POST", world), data={"reason": "spam"})
        assert sends_to_login(response), rule.endpoint
    assert world.state() == before


def test_private_pages_go_to_log_in(app: Flask, client: FlaskClient, world: World) -> None:
    for endpoint in sorted(PRIVATE_PAGES):
        response = client.get(path(app, endpoint, "GET", world))
        assert sends_to_login(response), endpoint


@pytest.mark.parametrize(("endpoint", "method"), ADMIN_ROUTES)
def test_admin_routes_are_hidden_from_everyone_else(
    app: Flask,
    client: FlaskClient,
    world: World,
    make_user: MakeUser,
    endpoint: str,
    method: str,
) -> None:
    url = path(app, endpoint, method, world)
    before = world.state()
    for user in (world.poster, world.donor):
        sign_in(client, user)
        assert client.open(url, method=method).status_code == 404, user.username
    assert world.state() == before
    # An admin gets in, so the 404s came from the admin check. A cluster ban is a 404 unless
    # the queue flags the account, so test_farm_flags covers its admin side.
    if endpoint != "admin.ban_cluster":
        sign_in(client, make_user("boss", is_admin=True))
        assert client.open(url, method=method).status_code != 404


@pytest.mark.parametrize(
    ("endpoint", "method", "chosen"),
    [pytest.param(*case, id="-".join([*case[:2], *case[2].values()])) for case in OWNER_ONLY],
)
@pytest.mark.parametrize("who", ["stranger", "donor"])
def test_only_the_poster_changes_a_post_or_its_gifts(
    app: Flask,
    client: FlaskClient,
    world: World,
    endpoint: str,
    method: str,
    chosen: dict[str, str],
    who: str,
) -> None:
    before = world.state()
    url = path(app, endpoint, method, world, **chosen)
    form = {"note": "It went well. Thank you all so much!", "title": "Changed"}
    sign_in(client, getattr(world, who))
    assert client.open(url, method=method, data=form).status_code == 404
    assert world.state() == before
    # The poster isn't turned away, so the 404 came from the owner check.
    sign_in(client, world.poster)
    assert client.open(url, method=method, data=form).status_code != 404
