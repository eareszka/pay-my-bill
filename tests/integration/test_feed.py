import re
from datetime import timedelta

import pytest
from flask.testing import FlaskClient

from app.extensions import db
from app.feed import PAGE_SIZE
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

MORE = re.compile(r'class="feed-more[^"]*" href="([^"]+)"')


def add_post(
    user: User,
    title: str,
    kind: PostKind = PostKind.NEED,
    status: PostStatus = PostStatus.OPEN,
    hours_ago: int = 0,
) -> Post:
    post = Post(
        user=user,
        kind=kind,
        title=title,
        body="A short story about it.",
        goal_cents=12_050,
        status=status,
        created_at=utcnow() - timedelta(hours=hours_ago),
    )
    db.session.add(post)
    db.session.commit()
    return post


def titles(page: str) -> list[str]:
    return re.findall(r'<span class="sr-only">(?:Need|Want): </span>([^<]+)</a></h2>', page)


def more_link(page: str) -> str | None:
    found = MORE.search(page)
    return found.group(1).replace("&amp;", "&") if found else None


def many_posts(user: User, count: int) -> list[Post]:
    return [add_post(user, f"Post number {i:02}", hours_ago=count - i) for i in range(count)]


def test_feed_lists_posts_newest_after_the_top(client: FlaskClient, make_user: MakeUser) -> None:
    user = make_user(venmo_handle="@maria-g")
    add_post(user, "The top ticket", hours_ago=9)
    add_post(user, "Older need", hours_ago=5)
    add_post(user, "Newest want", kind=PostKind.WANT, hours_ago=1)
    page = client.get("/feed").get_data(as_text=True)
    assert titles(page) == ["The top ticket", "Newest want", "Older need"]
    assert '<span class="sr-only">Want: </span>Newest want' in page
    assert "$0</strong> of $120.50" in page


@pytest.mark.parametrize(
    "status", [PostStatus.PENDING_REVIEW, PostStatus.REMOVED, PostStatus.FUNDED, PostStatus.CLOSED]
)
def test_feed_hides_non_open_posts(
    client: FlaskClient, make_user: MakeUser, status: PostStatus
) -> None:
    add_post(make_user(), "Hidden post", status=status)
    page = client.get("/feed").get_data(as_text=True)
    assert "Hidden post" not in page
    assert "No open posts here yet." in page


@pytest.mark.parametrize(
    ("kind", "shown", "hidden"),
    [("want", "A want", "A need"), ("need", "A need", "A want")],
)
def test_feed_filters_by_kind(
    client: FlaskClient, make_user: MakeUser, kind: str, shown: str, hidden: str
) -> None:
    user = make_user()
    add_post(user, "A want", kind=PostKind.WANT)
    add_post(user, "A need", kind=PostKind.NEED)
    page = client.get(f"/feed?kind={kind}").get_data(as_text=True)
    assert shown in page
    assert hidden not in page
    assert f'href="/feed?kind={kind}" aria-current="page"' in page


def test_unknown_kind_shows_all(client: FlaskClient, make_user: MakeUser) -> None:
    user = make_user()
    add_post(user, "A want", kind=PostKind.WANT)
    add_post(user, "A need")
    assert set(titles(client.get("/feed?kind=loan").get_data(as_text=True))) == {"A want", "A need"}


@pytest.mark.parametrize("old", ["0", "-3", "abc", "99999999999999999999", "4", "2"])
def test_old_stack_positions_open_the_top(
    client: FlaskClient, make_user: MakeUser, old: str
) -> None:
    # Links from the one-ticket stack (?n=) still open the feed, at the top (ADR 0021).
    user = make_user()
    for i in range(3):
        add_post(user, f"Post number {i}", hours_ago=3 - i)
    page = client.get(f"/feed?n={old}").get_data(as_text=True)
    assert titles(page) == titles(client.get("/feed").get_data(as_text=True))


def test_pages_follow_one_another_without_repeats(client: FlaskClient, make_user: MakeUser) -> None:
    posts = many_posts(make_user(), 2 * PAGE_SIZE + 5)
    first = client.get("/feed").get_data(as_text=True)
    seen = titles(first)
    assert len(seen) == PAGE_SIZE
    link = more_link(first)
    assert link and link.startswith("/feed/page?after=")
    second = client.get(link).get_data(as_text=True)
    seen += titles(second)
    third = client.get(more_link(second) or "").get_data(as_text=True)
    seen += titles(third)
    assert more_link(third) is None
    assert "You've seen every open post." in third
    assert sorted(seen) == sorted(post.title for post in posts)
    assert len(seen) == len(set(seen))


def test_a_post_added_mid_scroll_never_shifts_the_next_page(
    client: FlaskClient, make_user: MakeUser
) -> None:
    user = make_user()
    many_posts(user, PAGE_SIZE + 3)
    first = client.get("/feed").get_data(as_text=True)
    add_post(user, "Brand new post")
    rest = titles(client.get(more_link(first) or "").get_data(as_text=True))
    assert not set(rest) & set(titles(first))
    assert len(titles(first)) + len(rest) == PAGE_SIZE + 3
    assert "Brand new post" not in rest


def test_a_page_comes_as_a_fragment_for_the_script(
    client: FlaskClient, make_user: MakeUser
) -> None:
    many_posts(make_user(), PAGE_SIZE + 2)
    link = more_link(client.get("/feed").get_data(as_text=True)) or ""
    fragment = client.get(link + "&fragment=1").get_data(as_text=True)
    assert "<html" not in fragment
    assert len(titles(fragment)) == 2
    assert "You've seen every open post." in fragment
    whole = client.get(link).get_data(as_text=True)
    assert "<html" in whole
    assert "Back to the top" in whole


def test_through_rebuilds_every_card_it_had_loaded(
    client: FlaskClient, make_user: MakeUser
) -> None:
    many_posts(make_user(), 2 * PAGE_SIZE + 3)
    first = client.get("/feed").get_data(as_text=True)
    second = client.get(more_link(first) or "").get_data(as_text=True)
    last = re.findall(r'data-cursor="([^"]+)"', second)[-1]
    rebuilt = client.get(f"/feed?through={last}").get_data(as_text=True)
    assert titles(rebuilt) == titles(first) + titles(second)
    rest = client.get(more_link(rebuilt) or "").get_data(as_text=True)
    assert len(titles(rest)) == 3


@pytest.mark.parametrize(
    "bad", ["", "junk", "1-2", "loans-5-6", "rent-x-1", "rent-1-0", f"rent-1-{2**31}", "rent-1-1_0"]
)
def test_a_bad_cursor_is_not_found(client: FlaskClient, bad: str) -> None:
    assert client.get(f"/feed/page?after={bad}").status_code == 404


def test_an_out_of_range_top_card_is_ignored(
    client: FlaskClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Postgres's INTEGER can't hold it, so there it would be an error, not a filter (#362).
    from app import feed

    tops = []
    real = feed.page_after

    def spy(*args: object) -> object:
        tops.append(args[-1])
        return real(*args)

    monkeypatch.setattr(feed, "page_after", spy)
    # "1_0" is ten to int(), but not an id a link of ours would carry.
    for top in (2**31, 0, "1_0", 7):
        assert client.get(f"/feed/page?after=rent-1-5&t={top}").status_code == 200
    assert tops == [None, None, None, 7]


def test_a_reload_after_its_cards_closed_still_offers_the_rest(
    client: FlaskClient, make_user: MakeUser
) -> None:
    posts = many_posts(make_user(), PAGE_SIZE + 4)
    first = client.get("/feed").get_data(as_text=True)
    through = re.findall(r'data-cursor="([^"]+)"', first)[-1]
    for post in posts[-PAGE_SIZE:]:
        post.status = PostStatus.CLOSED
    db.session.commit()
    reload = client.get(f"/feed?through={through}").get_data(as_text=True)
    assert "You've seen every open post." not in reload
    rest = client.get(more_link(reload) or "").get_data(as_text=True)
    assert len(titles(reload)) + len(titles(rest)) == 4


@pytest.mark.parametrize(("before", "between"), [(None, "less"), ("less", "more")])
def test_a_page_cursor_survives_show_less_and_undo(
    client: FlaskClient, make_user: MakeUser, before: str | None, between: str
) -> None:
    # Show less, or its Undo, can happen between two pages (#322); the next page still comes.
    many_posts(make_user(), PAGE_SIZE + 5)
    if before:
        client.post(f"/feed/{before}/other", data={"next": "/feed"})
    first = client.get("/feed").get_data(as_text=True)
    client.post(f"/feed/{between}/other", data={"next": "/feed"})
    rest = titles(client.get(more_link(first) or "").get_data(as_text=True))
    assert len(rest) == 5
    assert len(set(titles(first)) | set(rest)) == PAGE_SIZE + 5


def test_a_bad_through_opens_the_top(client: FlaskClient, make_user: MakeUser) -> None:
    add_post(make_user(), "Only post")
    assert titles(client.get("/feed?through=junk").get_data(as_text=True)) == ["Only post"]


def test_card_says_who_what_and_where(client: FlaskClient, make_user: MakeUser) -> None:
    post = add_post(make_user(city="Tampa", state="FL"), "Only post")
    page = client.get("/feed").get_data(as_text=True)
    card = page[page.index('class="post-card"') :]
    assert "Need · Other · <time" in card
    assert "</time> · Tampa, FL</span>" in card
    assert f'href="/posts/{post.id}" data-open' in card
    assert 'href="/u/alice"' in card
    assert card.index('class="who-name"') < card.index('class="post-title"')
    assert card.index('class="post-title"') < card.index('class="meter"')


def test_card_offers_chip_in_and_chat_to_others(client: FlaskClient, make_user: MakeUser) -> None:
    post = add_post(make_user(venmo_handle="@they-pay"), "Only post")
    login_as(client, make_user("donor"))
    page = client.get("/feed").get_data(as_text=True)
    assert f'href="/posts/{post.id}/chip-in"' in page
    assert f'href="/posts/{post.id}/chat" aria-label="Chat with alice"' in page
    assert "Report this post" in page
    assert "Block alice" in page


def test_your_own_card_offers_your_tools(client: FlaskClient, make_user: MakeUser) -> None:
    owner = make_user(venmo_handle="@maria-g")
    post = add_post(owner, "Only post")
    login_as(client, owner)
    page = client.get("/feed").get_data(as_text=True)
    assert f'href="/posts/{post.id}/chip-in"' not in page
    assert "Your post" in page
    assert f'href="/posts/{post.id}/edit"' in page
    assert "Block alice" not in page


def test_logged_out_cards_have_no_block(client: FlaskClient, make_user: MakeUser) -> None:
    add_post(make_user(), "Only post")
    page = client.get("/feed").get_data(as_text=True)
    assert "Report this post" in page
    assert "Block alice" not in page


def test_card_story_is_shortened(client: FlaskClient, make_user: MakeUser) -> None:
    post = add_post(make_user(), "Only post")
    post.body = "word " * 100
    db.session.commit()
    assert "word " * 70 not in client.get("/feed").get_data(as_text=True)


def test_empty_state_for_logged_out_visitor(client: FlaskClient) -> None:
    page = client.get("/feed").get_data(as_text=True)
    assert "No open posts here yet." in page
    assert "to post one" in page


def test_empty_state_for_members_offers_posting(client: FlaskClient, make_user: MakeUser) -> None:
    login_as(client, make_user())
    assert 'href="/posts/new">Post a want or need' in client.get("/feed").get_data(as_text=True)


def test_layout_has_mobile_viewport(client: FlaskClient) -> None:
    viewport = b'name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"'
    assert viewport in client.get("/feed").data


@pytest.mark.parametrize(
    ("raised", "width"),
    [(0, 0), (1, 1), (100, 1), (5_000, 50), (9_100, 91), (9_999, 99), (10_000, 100)],
)
def test_progress_bar_only_looks_full_when_funded(
    client: FlaskClient, make_user: MakeUser, raised: int, width: int
) -> None:
    poster, donor = make_user(), make_user("dev_tom")
    post = Post(user=poster, kind=PostKind.NEED, title="Rent", body="Short.", goal_cents=10_000)
    if raised:
        post.donations.append(
            Donation(
                donor=donor,
                amount_cents=raised,
                method=PaymentMethod.VENMO,
                status=DonationStatus.CONFIRMED,
            )
        )
    db.session.add(post)
    db.session.commit()
    assert f'<i style="--p: {width}%">' in client.get(f"/posts/{post.id}").get_data(as_text=True)


@pytest.mark.parametrize(("kind", "name"), [("", "For you"), ("need", "Needs"), ("want", "Wants")])
def test_the_title_names_the_feed_and_switches_it(
    client: FlaskClient, kind: str, name: str
) -> None:
    page = client.get(f"/feed?kind={kind}").get_data(as_text=True)
    assert f'<h1 class="sr-only">{name}</h1>' in page
    assert f'<summary class="screen-title"><span>{name}</span>' in page
    for other in ("/feed", "/feed?kind=need", "/feed?kind=want"):
        assert f'href="{other}"' in page


def test_feed_loads_its_scripts_and_no_footer(client: FlaskClient, make_user: MakeUser) -> None:
    add_post(make_user(), "Only post")
    page = client.get("/feed").get_data(as_text=True)
    assert "js/feed.js" in page
    assert "js/viewer.js" in page
    assert "site-footer" not in page
