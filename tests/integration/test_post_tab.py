from flask.testing import FlaskClient

from app.extensions import db
from app.models import MAX_OPEN_POSTS, Post, PostKind, PostStatus
from tests.conftest import MakeUser, login_as


def add_post(user_id: int, title: str, status: PostStatus = PostStatus.OPEN) -> None:
    db.session.add(
        Post(
            user_id=user_id,
            kind=PostKind.NEED,
            title=title,
            body="A story long enough.",
            goal_cents=5000,
            status=status,
        )
    )
    db.session.commit()


def test_requires_login(client: FlaskClient) -> None:
    assert client.get("/posts/").location == "/login?next=/posts/"


def test_your_posts_live_on_your_profile(client: FlaskClient, make_user: MakeUser) -> None:
    # "+" opens the composer itself (#322); the old Post tab sends you to your profile's posts.
    me, other = make_user("me"), make_user("other")
    add_post(me.id, "Mine in review", PostStatus.PENDING_REVIEW)
    add_post(other.id, "Not mine")
    login_as(client, me)
    assert client.get("/posts/").location == "/u/me"
    page = client.get("/u/me").get_data(as_text=True)
    assert "Mine in review" in page
    assert "Not mine" not in page


def test_at_the_limit_the_composer_says_why(client: FlaskClient, make_user: MakeUser) -> None:
    me = make_user(venmo_handle="@me")
    for n in range(MAX_OPEN_POSTS):
        add_post(me.id, f"Open {n}")
    login_as(client, me)
    page = client.get("/posts/new").get_data(as_text=True)
    assert f"You already have {MAX_OPEN_POSTS} open posts" in page


def test_plus_stays_current_on_the_composer(client: FlaskClient, make_user: MakeUser) -> None:
    login_as(client, make_user(venmo_handle="@me"))
    page = client.get("/posts/new").get_data(as_text=True)
    assert '<a href="/posts/new" aria-current="page"' in page
