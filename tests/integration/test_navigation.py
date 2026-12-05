import pytest
from flask.testing import FlaskClient

from app.extensions import db
from app.models import Post, PostKind, User
from tests.conftest import MakeUser, login_as


@pytest.fixture
def post(make_user: MakeUser) -> Post:
    post = Post(
        user=make_user("maria_g", venmo_handle="@maria-g"),
        kind=PostKind.NEED,
        title="Rent",
        body="Short on rent.",
        goal_cents=5_000,
    )
    db.session.add(post)
    db.session.commit()
    return post


def back_pill(client: FlaskClient, url: str, referrer: str | None = None) -> str:
    headers = {"Referer": referrer} if referrer else {}
    page = client.get(url, headers=headers).get_data(as_text=True)
    start = page.index('class="back-pill"')
    return page[start : page.index("</a>", start)]


@pytest.mark.parametrize(
    ("referrer", "href", "label"),
    [
        (None, "/feed", "Feed"),
        ("http://localhost/feed?through=0-1-2", "/feed?through=0-1-2", "Feed"),
        ("http://localhost/feed/page?after=0-1-2", "/feed/page?after=0-1-2", "Feed"),
        ("http://localhost/leaders?scope=global", "/leaders?scope=global", "Leaders"),
        ("http://localhost/u/dev_tom", "/u/dev_tom", "dev_tom"),
        ("http://localhost/rules", "/feed", "Feed"),
        ("https://evil.example/feed", "/feed", "Feed"),
        ("not a url", "/feed", "Feed"),
    ],
)
def test_back_names_and_returns_to_where_you_came_from(
    client: FlaskClient, post: Post, referrer: str | None, href: str, label: str
) -> None:
    # Back on a post goes where you were, so that page keeps its place (#322).
    pill = back_pill(client, f"/posts/{post.id}", referrer)
    assert f'href="{href}"' in pill
    assert f'<span class="back-label">{label}</span>' in pill


def test_detail_screens_trade_the_circles_for_back(client: FlaskClient, post: Post) -> None:
    for url in (f"/posts/{post.id}", f"/posts/{post.id}/chip-in", f"/posts/{post.id}/chat"):
        page = client.get(url).get_data(as_text=True)
        assert 'aria-label="Main"' not in page
        assert "site-footer" not in page
        assert '<body class="page post-page' in page and " detail" in page


def test_visitors_reach_the_poster_from_the_action_bar(
    client: FlaskClient, post: Post, make_user: MakeUser
) -> None:
    login_as(client, make_user("dev_tom"))
    page = client.get(f"/posts/{post.id}").get_data(as_text=True)
    bar = page[page.index('class="action-bar"') :]
    assert f'href="/posts/{post.id}/chat"' in bar
    assert f'href="/posts/{post.id}/chip-in"' in bar


def test_an_owed_update_is_the_owners_action(client: FlaskClient, post: Post) -> None:
    owner: User = post.user
    login_as(client, owner)
    assert 'class="action-bar"' not in client.get(f"/posts/{post.id}").get_data(as_text=True)


def test_plus_opens_the_composer(client: FlaskClient, make_user: MakeUser) -> None:
    login_as(client, make_user())
    page = client.get("/leaders").get_data(as_text=True)
    assert '<div class="nav-post">' in page
    assert 'href="/posts/new"><svg class="icon" aria-hidden="true"><use href="#i-plus"/>' in page
