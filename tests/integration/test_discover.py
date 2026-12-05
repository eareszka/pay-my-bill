import re
from datetime import timedelta

import pytest
from flask.testing import FlaskClient

from app.extensions import db
from app.models import (
    Block,
    Donation,
    DonationStatus,
    PaymentMethod,
    Post,
    PostCategory,
    PostKind,
    PostStatus,
    User,
    utcnow,
)
from tests.conftest import MakeUser, login_as


def add_post(owner: User, title: str, body: str = "Short.", **fields: object) -> Post:
    post = Post(user=owner, kind=PostKind.NEED, title=title, body=body, goal_cents=10_000, **fields)
    db.session.add(post)
    db.session.commit()
    return post


def asks(page: str) -> list[str]:
    return re.findall(r'<span class="sr-only">(?:Need|Want): </span>([^<]+)</a></h2>', page)


def people(page: str) -> list[str]:
    section = page[page.index('id="people-title"') :] if 'id="people-title"' in page else ""
    return re.findall(r'class="person-row" href="/u/([^"]+)"', section)


@pytest.fixture
def viewer(make_user: MakeUser) -> User:
    return make_user("viewer", city="Tampa", state="FL")


def test_discover_is_open_to_everyone(client: FlaskClient) -> None:
    page = client.get("/discover").get_data(as_text=True)
    assert '<h1 class="screen-title">Discover</h1>' in page
    assert 'role="search"' in page
    assert "Top helpers this week" in page


def test_search_finds_open_asks_by_their_words(client: FlaskClient, make_user: MakeUser) -> None:
    owner = make_user("maria_g")
    add_post(owner, "Electric bill help", "The power company sent a big bill.")
    add_post(owner, "Rent due", "Short on RENT this month.")
    add_post(owner, "Closed rent post", status=PostStatus.CLOSED)
    assert asks(client.get("/discover?q=rent").get_data(as_text=True)) == ["Rent due"]
    assert asks(client.get("/discover?q=POWER").get_data(as_text=True)) == ["Electric bill help"]


@pytest.mark.parametrize("words", ["%", "_", "\\", "100%"])
def test_search_treats_wildcards_as_plain_text(
    client: FlaskClient, make_user: MakeUser, words: str
) -> None:
    add_post(make_user("maria_g"), "Plain title")
    assert asks(client.get(f"/discover?q={words}").get_data(as_text=True)) == []


def test_search_finds_people_but_not_hidden_ones(client: FlaskClient, make_user: MakeUser) -> None:
    make_user("dev_tom")
    make_user("dev_unverified", verified=False)
    make_user("dev_banned", banned_at=utcnow())
    gone = make_user("dev_gone")
    gone.email = "dev_gone@deleted.invalid"
    db.session.commit()
    assert people(client.get("/discover?q=dev").get_data(as_text=True)) == ["dev_tom"]


def test_search_never_crosses_a_block(
    client: FlaskClient, make_user: MakeUser, viewer: User
) -> None:
    blocked = make_user("dev_tom")
    add_post(blocked, "Rent due")
    db.session.add(Block(blocker_id=blocked.id, blocked_id=viewer.id))
    db.session.commit()
    login_as(client, viewer)
    page = client.get("/discover?q=dev").get_data(as_text=True)
    assert people(page) == []
    assert asks(client.get("/discover?q=rent").get_data(as_text=True)) == []


def test_one_letter_asks_for_more(client: FlaskClient) -> None:
    assert "Type at least two letters" in client.get("/discover?q=r").get_data(as_text=True)


def test_nothing_found_says_what_to_try(client: FlaskClient) -> None:
    page = client.get("/discover?q=zebra").get_data(as_text=True)
    assert "Nothing matches “zebra”." in page


def test_browse_by_kind_of_ask(client: FlaskClient, make_user: MakeUser) -> None:
    owner = make_user("maria_g")
    add_post(owner, "Rent due", category=PostCategory.RENT)
    add_post(owner, "New game", category=PostCategory.FUN)
    page = client.get("/discover?category=rent").get_data(as_text=True)
    assert asks(page) == ["Rent due"]
    assert 'href="/discover?category=rent" aria-current="page"' in page
    assert asks(client.get("/discover?category=nope").get_data(as_text=True)) == []


def test_rails_show_almost_there_newcomers_and_near_you(
    client: FlaskClient, make_user: MakeUser, viewer: User
) -> None:
    owner = make_user("maria_g", city="Tampa", state="FL", created_at=utcnow() - timedelta(days=9))
    donor = make_user("dev_tom", created_at=utcnow() - timedelta(days=9))
    close = add_post(owner, "Nearly funded")
    db.session.add(
        Donation(
            post=close,
            donor=donor,
            amount_cents=9_000,
            method=PaymentMethod.VENMO,
            status=DonationStatus.CONFIRMED,
            resolved_at=utcnow(),
        )
    )
    add_post(make_user("first_timer", state="WA"), "First ask")
    db.session.commit()
    login_as(client, viewer)
    page = client.get("/discover").get_data(as_text=True)
    almost = page[page.index("Almost there") : page.index("Near you")]
    assert "Nearly funded" in almost
    near = page[page.index("Near you") : page.index("New here")]
    assert "Nearly funded" in near and "First ask" not in near
    newcomers = page[page.index("New here") : page.index("Top helpers")]
    assert "First ask" in newcomers


def test_near_you_asks_for_a_region(client: FlaskClient, make_user: MakeUser) -> None:
    login_as(client, make_user("nowhere"))
    assert "Add your city and state" in client.get("/discover").get_data(as_text=True)
