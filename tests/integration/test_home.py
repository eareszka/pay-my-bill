import re

import pytest
from flask.testing import FlaskClient

from tests.conftest import MakeUser, login_as

STORIES = [("help", 3, "/how/ask"), ("ask", 3, "/how/help")]


def visible_text(page: str) -> str:
    return re.sub(r"<[^>]+>", " ", page)


def step_url(path: str, step: int) -> str:
    return f"/how/{path}" + (f"/{step}" if step > 1 else "")


def page_at(client: FlaskClient, url: str) -> str:
    return client.get(url).get_data(as_text=True)


def test_new_visitors_get_just_the_two_doors(client: FlaskClient) -> None:
    page = page_at(client, "/")
    assert '<a class="home-door home-door-help" href="/how/help">' in page
    assert '<a class="home-door home-door-ask" href="/how/ask">' in page
    assert '<a class="btn home-signup" href="/signup">Sign up</a>' in page
    assert 'Already have an account? <a href="/login">Log in</a>' in page
    assert "how-step" not in page
    assert 'aria-label="Main"' not in page


@pytest.mark.parametrize(("path", "total", "other"), STORIES)
def test_each_story_goes_one_step_at_a_time(
    client: FlaskClient, path: str, total: int, other: str
) -> None:
    assert client.get(f"/how/{path}/1").location.endswith(f"/how/{path}")
    assert '<a class="how-back" href="/">' in page_at(client, f"/how/{path}")
    for step in range(1, total + 1):
        page = page_at(client, step_url(path, step))
        assert page.count('<figcaption class="tag how-tag">Example</figcaption>') == 1
        assert page.count('<li class="on">') == step
        assert f'<a class="how-switch how-switch-{other[5:]}" href="{other}">' in page
        if step < total:
            assert f'href="/how/{path}/{step + 1}"><span class="sr-only">Next</span>' in page
        else:
            assert f'href="/how/{path}/{total - 1}"><svg' in page


@pytest.mark.parametrize(("path", "total", "other"), STORIES)
def test_every_step_keeps_sign_up_and_log_in_at_the_foot(
    client: FlaskClient, path: str, total: int, other: str
) -> None:
    for step in range(1, total + 1):
        page = page_at(client, step_url(path, step))
        way_in = page.split('<div class="home-way-in how-way-in">')[1]
        assert f'<a class="btn home-signup" href="/signup?from={path}">Sign up</a>' in way_in
        assert 'Already have an account? <a href="/login">Log in</a>' in way_in


def test_logged_in_stories_have_no_way_in(client: FlaskClient, make_user: MakeUser) -> None:
    login_as(client, make_user("maria_g"))
    assert "how-way-in" not in page_at(client, "/how/help/2")


@pytest.mark.parametrize(("path", "total", "other"), STORIES)
def test_each_story_ends_on_sign_up_or_the_other_story(
    client: FlaskClient, path: str, total: int, other: str
) -> None:
    page = page_at(client, f"/how/{path}/{total}")
    assert "how-end" not in page
    assert f'href="{other}">' in page
    assert "Or see how" in page
    assert 'rel="next"' not in page


def test_a_logged_in_reader_ends_at_the_feed(client: FlaskClient, make_user: MakeUser) -> None:
    login_as(client, make_user("maria_g"))
    page = page_at(client, "/how/ask/3")
    assert '<a class="btn how-end" href="/feed">Go to the feed</a>' in page


@pytest.mark.parametrize("url", ["/how/help/0", "/how/help/5", "/how/ask/4", "/how/give"])
def test_steps_outside_a_story_are_not_found(client: FlaskClient, url: str) -> None:
    assert client.get(url).status_code == 404


def test_stories_never_say_donor_or_donation(client: FlaskClient) -> None:
    for path, total, _ in STORIES:
        for step in range(1, total + 1):
            text = visible_text(page_at(client, step_url(path, step))).lower()
            assert "donor" not in text
            assert "donation" not in text
            assert "charity" not in text


def test_logged_in_users_go_to_the_feed(client: FlaskClient, make_user: MakeUser) -> None:
    login_as(client, make_user("maria_g"))
    assert client.get("/").location == "/feed"


def test_old_feed_links_keep_working(client: FlaskClient) -> None:
    assert client.get("/?kind=need&n=2&x=1").location == "/feed?kind=need&n=2"
    assert client.get("/?n=3").location == "/feed?n=3"


def test_tracking_tags_still_show_the_doors(client: FlaskClient) -> None:
    assert client.get("/?utm_source=x&fbclid=y").status_code == 200


def test_logged_out_top_bar_has_a_filled_sign_up(client: FlaskClient) -> None:
    for url in ("/feed", "/leaders", "/rules"):
        assert '<a class="btn topbar-signup" href="/signup">Sign up</a>' in page_at(client, url)


@pytest.mark.parametrize("url", ["/", "/how/help", "/how/ask/3", "/signup", "/login", "/reset"])
def test_front_door_shows_only_the_way_in(client: FlaskClient, url: str) -> None:
    page = page_at(client, url)
    assert '<body class="page stage-page' in page and "front-door" in page
    assert '<header class="topbar">' not in page
    assert 'aria-label="Main"' not in page
    assert "site-footer" not in page


def test_log_in_is_the_sign_up_bubble(client: FlaskClient) -> None:
    page = page_at(client, "/login")
    assert '<div class="join-step join-step-help">' in page
    assert 'New here? <a href="/signup">Create an account</a>' in page


@pytest.mark.parametrize("url", ["/feed", "/leaders", "/rules"])
def test_other_logged_out_pages_keep_the_nav(client: FlaskClient, url: str) -> None:
    page = page_at(client, url)
    assert 'aria-label="Main"' in page
    assert "front-door" not in page
    # A scrolling feed never reaches a footer (#322); the other pages keep theirs.
    assert ("site-footer" in page) is (url != "/feed")


def test_logged_in_stories_keep_the_nav(client: FlaskClient, make_user: MakeUser) -> None:
    login_as(client, make_user("maria_g"))
    page = page_at(client, "/how/help")
    assert 'aria-label="Main"' in page and "front-door" not in page


def test_feed_is_open_to_everyone(client: FlaskClient) -> None:
    assert client.get("/feed").status_code == 200


def test_brand_goes_home(client: FlaskClient) -> None:
    assert '<a class="brand" href="/">Yearnly</a>' in page_at(client, "/rules")


@pytest.mark.parametrize(("path", "total", "other"), STORIES)
def test_sign_up_from_a_story_keeps_the_way_back(
    client: FlaskClient, path: str, total: int, other: str
) -> None:
    page = page_at(client, f"/signup?from={path}")
    assert f'<a class="how-switch how-switch-{path} join-back" href="/how/{path}/{total}">' in page
    assert other not in page.split("join-back")[1].split("</a>")[0]


def test_sign_up_ignores_an_unknown_story(client: FlaskClient) -> None:
    assert "join-back" not in page_at(client, "/signup?from=elsewhere")


def test_the_cut_help_step_goes_to_the_last_one(client: FlaskClient) -> None:
    resp = client.get("/how/help/4")
    assert resp.status_code == 301
    assert resp.location == "/how/help/3"


@pytest.mark.parametrize(("path", "total", "other"), STORIES)
def test_steps_are_a_headline_and_one_example(
    client: FlaskClient, path: str, total: int, other: str
) -> None:
    for step in range(1, total + 1):
        page = page_at(client, step_url(path, step))
        words = page.split('<div class="how-words">')[1].split("</div>")[0]
        assert "<p>" not in words
        assert page.count('class="tag how-tag"') == 1


def test_the_doors_arrive_from_a_blocking_head_script(client: FlaskClient) -> None:
    page = page_at(client, "/")
    head = page.split("</head>")[0]
    assert re.search(r'<script src="/static/js/how\.js(\?[^"]*)?"></script>', head)
    script = client.get("/static/js/how.js").get_data(as_text=True)
    assert 'classList.add("arrive")' in script
    css = client.get("/static/css/app.css").get_data(as_text=True)
    assert ".arrive .home-door { animation: door-rise" in css
    # A Windows checkout writes CRLF, so match either line ending.
    reduced = r"@media \(prefers-reduced-motion: reduce\) \{\r?\n  \.arrive \.home-door"
    assert re.search(reduced, css)
