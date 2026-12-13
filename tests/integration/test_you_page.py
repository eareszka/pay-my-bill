from datetime import timedelta
from typing import Any

import pytest
from flask.testing import FlaskClient

from app.extensions import db
from app.models import (
    Donation,
    DonationStatus,
    PaymentMethod,
    Post,
    PostKind,
    PostStatus,
    User,
    utcnow,
)
from tests.conftest import MakeUser, login_as


@pytest.fixture
def poster(make_user: MakeUser) -> User:
    return make_user("maria_g", venmo_handle="@maria-g")


@pytest.fixture
def donor(make_user: MakeUser) -> User:
    return make_user("dev_tom", cashapp_handle="$devtom")


def add_post(owner: User, title: str = "Rent", **fields: Any) -> Post:
    post = Post(
        user=owner, kind=PostKind.NEED, title=title, body="Short.", goal_cents=9_000, **fields
    )
    db.session.add(post)
    db.session.commit()
    return post


def add_gift(post: Post, donor: User, **fields: Any) -> Donation:
    fields.setdefault("status", DonationStatus.PENDING)
    gift = Donation(
        post=post, donor=donor, amount_cents=2_000, method=PaymentMethod.VENMO, **fields
    )
    db.session.add(gift)
    db.session.commit()
    return gift


def test_you_opens_your_profile_and_the_bell_counts(
    client: FlaskClient, poster: User, donor: User
) -> None:
    # The count of gifts waiting moved from your circle to the bell (#334).
    add_gift(add_post(poster), donor)
    login_as(client, poster)
    page = client.get("/feed").get_data(as_text=True)
    assert 'class="nav-user" href="/u/maria_g"' in page
    you = page.split('class="nav-user"')[1].split("</a>")[0]
    assert 'class="badge"' not in you
    bell = page.split('class="nav-bell"')[1].split("</a>")[0]
    assert '<span class="badge" aria-hidden="true">1</span>' in bell
    assert 'href="/gifts"' not in page


def test_owner_sees_tabs_settings_and_to_confirm(
    client: FlaskClient, poster: User, donor: User
) -> None:
    add_gift(add_post(poster), donor)
    login_as(client, poster)
    page = client.get("/u/maria_g").get_data(as_text=True)
    assert 'aria-current="page"' in page.split('aria-label="Main"')[1]
    assert '<a href="/u/maria_g" aria-current="page">Posts</a>' in page
    assert '<a href="/u/maria_g?tab=chipped">Chipped in</a>' in page
    # Your own profile has a gear for Settings, and no Back, "…" menu or action bar (#324).
    gear = page.split('class="icon-btn topbar-gear"')[1].split("</a>")[0]
    assert 'href="/profile"' in gear and '<span class="sr-only">Settings</span>' in gear
    assert "back-pill" not in page
    assert "Report maria_g" not in page
    assert 'class="action-bar"' not in page
    # What needs you lives under the bell now (#334), not on your profile.
    assert "To confirm" not in page
    assert "To confirm" in client.get("/activity").get_data(as_text=True)


def test_chipped_in_tab_lists_my_gifts(client: FlaskClient, poster: User, donor: User) -> None:
    add_gift(add_post(poster, "Textbook"), donor, status=DonationStatus.CONFIRMED)
    login_as(client, donor)
    page = client.get("/u/dev_tom?tab=chipped").get_data(as_text=True)
    assert '<a href="/u/dev_tom?tab=chipped" aria-current="page">Chipped in</a>' in page
    assert ">Textbook</a>" in page
    assert 'chip-confirmed">Confirmed' in page
    assert "Your posts" not in page


def test_visitors_see_posts_but_not_gifts(client: FlaskClient, poster: User, donor: User) -> None:
    add_post(donor, "Bus pass")
    add_gift(add_post(poster, "Textbook"), donor, status=DonationStatus.CONFIRMED)
    login_as(client, poster)
    page = client.get("/u/dev_tom?tab=chipped").get_data(as_text=True)
    assert "Bus pass" in page
    assert "Textbook" not in page
    assert "Chipped in" not in page
    assert "topbar-gear" not in page
    assert "Report dev_tom" in page


def test_posts_say_what_comes_next(client: FlaskClient, poster: User, donor: User) -> None:
    add_post(poster, "Groceries")
    due = add_post(poster, "Gas", status=PostStatus.FUNDED, closed_at=utcnow())
    add_gift(due, donor, status=DonationStatus.CONFIRMED, resolved_at=utcnow())
    late = utcnow() - timedelta(days=20)
    overdue = add_post(poster, "Bill", status=PostStatus.CLOSED, closed_at=late)
    add_gift(overdue, donor, status=DonationStatus.CONFIRMED, resolved_at=late)
    login_as(client, poster)
    page = client.get("/u/maria_g").get_data(as_text=True)
    assert '<span class="chip">Open until ' in page
    assert '<span class="chip">Update due by ' in page
    assert '<span class="chip chip-disputed">Update overdue</span>' in page
    assert f'href="/posts/{overdue.id}#update"><svg' in page
    # Only an open ask shows how far along it is.
    assert page.count('class="meter"') == 2


def test_visitors_never_see_update_status(client: FlaskClient, poster: User, donor: User) -> None:
    late = utcnow() - timedelta(days=20)
    overdue = add_post(poster, "Bill", status=PostStatus.CLOSED, closed_at=late)
    add_gift(overdue, donor, status=DonationStatus.CONFIRMED, resolved_at=late)
    page = client.get("/u/maria_g").get_data(as_text=True)
    assert '<span class="chip chip-expired">Closed</span>' in page
    assert "Update overdue" not in page
    assert "Post update" not in page


def test_unverified_owner_can_open_their_page(client: FlaskClient, make_user: MakeUser) -> None:
    login_as(client, make_user("newbie", verified=False))
    assert client.get("/u/newbie").status_code == 200


def test_unverified_profiles_stay_hidden(client: FlaskClient, make_user: MakeUser) -> None:
    make_user("newbie", verified=False)
    assert client.get("/u/newbie").status_code == 404


def test_settings_links_back_to_your_profile(client: FlaskClient, poster: User) -> None:
    login_as(client, poster)
    page = client.get("/profile").get_data(as_text=True)
    # Settings is a detail screen (#324): Back names your profile, and the circles step aside.
    assert 'class="back-pill" href="/u/maria_g"' in page
    assert '<span class="back-label">maria_g</span>' in page
    assert '<h1 class="settings-title">Settings</h1>' in page
    assert 'class="nav-user"' not in page


def test_see_your_gifts_opens_activity(client: FlaskClient, poster: User, donor: User) -> None:
    post = add_post(poster)
    add_gift(post, donor)
    login_as(client, donor)
    page = client.get(f"/posts/{post.id}/chip-in").get_data(as_text=True)
    assert 'href="/activity#your-gifts">See your gifts</a>' in page


def test_profile_card_shows_the_person(client: FlaskClient, make_user: MakeUser) -> None:
    make_user("maria_g", city="Tampa", state="FL", bio="Nurse, mom of two.", venmo_handle="@mg")
    login_as(client, make_user("dev_tom"))
    page = client.get("/u/maria_g").get_data(as_text=True)
    card = page.split('class="card profile-card"')[1].split("</section>")[0]
    assert '<span class="avatar avatar-xl" aria-hidden="true">M</span>' in card
    assert '<h1 class="profile-name" id="profile-name">maria_g</h1>' in card
    assert "Tampa, FL" in card
    assert "Level 1 · 0 people helped</p>" in card
    assert "Nurse, mom of two." in card
    assert '<li><span class="handle-app">Venmo</span> @mg</li>' in card


def test_visitor_gets_back_menu_and_their_open_ask(
    client: FlaskClient, poster: User, donor: User
) -> None:
    add_post(poster, "Old bill", status=PostStatus.CLOSED, closed_at=utcnow() - timedelta(days=5))
    rent = add_post(poster, "Rent")
    login_as(client, donor)
    page = client.get("/u/maria_g").get_data(as_text=True)
    assert 'class="back-pill"' in page
    menu = page.split('class="menu-panel"')[1].split("</details>")[0]
    assert 'href="/report/user/maria_g"' in menu and "Report maria_g" in menu
    assert 'action="/u/maria_g/block"' in menu
    bar = page.split('class="action-bar"')[1].split("</nav>")[0]
    assert f'href="/posts/{rent.id}/chat"' in bar
    assert f'href="/posts/{rent.id}/chip-in"' in bar
    # A closed ask's card offers no Chip in.
    assert page.count('class="btn chip-in-pill"') == 1


def test_visitor_gets_no_action_bar_without_an_open_ask(
    client: FlaskClient, poster: User, donor: User
) -> None:
    add_post(poster, "Old bill", status=PostStatus.CLOSED, closed_at=utcnow() - timedelta(days=5))
    login_as(client, donor)
    assert 'class="action-bar"' not in client.get("/u/maria_g").get_data(as_text=True)


def test_settings_groups_and_about(client: FlaskClient, poster: User) -> None:
    login_as(client, poster)
    page = client.get("/profile").get_data(as_text=True)
    for heading in ("Profile", "Getting paid", "Showing you less", "Blocked people", "About"):
        assert f">{heading}</h2>" in page
    for href in ("/rules", "/terms", "/privacy", "/support"):
        assert f'class="settings-row" href="{href}"' in page
    assert 'action="/logout"' in page
    assert 'href="/profile?delete=1#delete"' in page
    # About replaces the footer once you're signed in.
    assert 'class="site-footer"' not in client.get("/rules").get_data(as_text=True)
