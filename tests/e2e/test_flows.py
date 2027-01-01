"""The main ways through Yearnly, driven in a real browser at phone and desktop sizes (#207).

Every page along the way gets a full-page screenshot and the design checks; a test fails if
the flow breaks or if any check finds something.
"""

import contextlib
import re
import time

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Route, expect
from sqlalchemy import select

from app.extensions import db
from app.models import Donation, PaymentMethod, Post, PostKind, PostStatus, User
from tests.conftest import jpeg
from tests.e2e.checks import assert_clean, long_motion
from tests.e2e.conftest import LiveServer, Ui, UiFactory

pytestmark = pytest.mark.e2e


def open_post_by_someone_else(live_server: LiveServer) -> int:
    """A seeded open post whose poster takes app payments."""
    with live_server.app.app_context():
        post = db.session.scalars(
            select(Post)
            .join(User, Post.user_id == User.id)
            .where(Post.status == PostStatus.OPEN, User.venmo_handle.is_not(None))
            .order_by(Post.id)
        ).first()
        assert post is not None, "the seed should have an open post with a Venmo handle"
        return post.id


def test_front_door(ui: Ui) -> None:
    ui.goto("/")
    page = ui.page
    expect(page.locator(".home-door-help")).to_be_visible()
    expect(page.locator(".home-door-ask")).to_be_visible()
    # The front door offers Sign up, Log in, and a look around (#196, #403), with no top bar (#205).
    expect(page.locator(".home-signup")).to_have_text("Sign up")
    expect(page.locator(".home-login")).to_have_text("Log in")
    expect(page.locator(".home-look")).to_be_in_viewport()
    ui.check("doors")
    assert_clean(ui)


def test_how_it_works_stories(ui: Ui) -> None:
    for path in ("help", "ask"):
        ui.goto("/")
        ui.page.click(f".home-door-{path}")
        ui.settle()
        for step in (1, 2, 3):
            suffix = f"/how/{path}" + (f"/{step}" if step > 1 else "")
            expect(ui.page).to_have_url(re.compile(re.escape(suffix) + "/?$"))
            # Sign up and Log in stay on screen on every step (2026-11-16).
            expect(ui.page.locator(".how-way-in .home-signup")).to_be_in_viewport()
            expect(ui.page.locator(".how-way-in .home-login")).to_be_in_viewport()
            ui.check(f"{path}-step{step}")
            if step < 3:
                ui.goto(f"/how/{path}/{step + 1}")
    assert_clean(ui)


def test_sign_up(ui: Ui, size: str) -> None:
    ui.goto("/signup")
    ui.check("form")
    page = ui.page
    name = f"newbie_{size}"
    page.fill("#username", name)
    page.fill("#email", f"{name}@example.com")
    page.fill("#password", "a-long-enough-password")
    page.fill("#confirm", "a-long-enough-password")
    page.check("#adult")
    ui.submit("form:has(#username) button[type=submit]")
    expect(page).to_have_url(re.compile("/verify/pending"))
    ui.check("verify-pending")
    assert_clean(ui)


def test_sign_up_from_each_story(ui: Ui) -> None:
    # Arriving from a How story, sign-up keeps that story's tail and the way back (#208).
    for story in ("help", "ask"):
        ui.goto(f"/signup?from={story}")
        expect(ui.page.locator("form button[type=submit]")).to_be_visible()
        ui.check(f"from-{story}")
    assert_clean(ui)


def test_sign_up_errors(ui: Ui) -> None:
    ui.goto("/signup")
    ui.submit("form:has(#username) button[type=submit]")
    expect(ui.page.locator(".error").first).to_be_visible()
    ui.check("errors")
    assert_clean(ui)


def test_log_in_to_the_feed(ui: Ui, live_server: LiveServer) -> None:
    user = live_server.make_user()
    ui.goto("/login")
    ui.check("form")
    ui.login(user)
    expect(ui.page).to_have_url(re.compile("/feed"))
    ui.check("feed")
    # Logged in, the front door sends you on to the feed.
    ui.goto("/")
    expect(ui.page).to_have_url(re.compile("/feed"))
    assert_clean(ui)


def test_log_in_with_a_wrong_password(ui: Ui, live_server: LiveServer) -> None:
    user = live_server.make_user("typo")
    ui.login(user, password="not-the-password")  # noqa: S106 - a deliberately wrong one
    expect(ui.page).to_have_url(re.compile("/login"))
    expect(ui.page.locator(".flash, .error").first).to_be_visible()
    ui.check("error")
    assert_clean(ui)


def test_reset_request_lands_on_log_in(ui: Ui, live_server: LiveServer) -> None:
    user = live_server.make_user("forgot")
    ui.goto("/reset")
    ui.page.fill("#email", f"{user}@example.com")
    ui.submit("form:has(#email) button[type=submit]")
    # The "check your email" message is a flash on the log-in page (#211 moved it).
    expect(ui.page).to_have_url(re.compile("/login"))
    expect(ui.page.locator(".flash").first).to_be_visible()
    ui.check("flash")
    assert_clean(ui)


def test_create_a_post(ui: Ui, live_server: LiveServer) -> None:
    user = live_server.make_user("poster")
    ui.login(user)
    ui.goto("/posts/new")
    ui.check("form")
    page = ui.page
    # One question per screen: picking an option moves on by itself, typed answers use Next.
    page.check("input[name=kind][value=need]")
    page.check("input[name=category][value=bills]")
    page.fill("#title", "Help with the power bill")
    page.click("[data-q-next]")
    page.fill("#body", "The power bill came in higher than usual this month.")
    page.click("[data-q-next]")
    page.fill("#goal", "80")
    page.click("[data-q-next]")
    page.locator("input[name=photos]").first.set_input_files(
        files=[{"name": "bill.jpg", "mimeType": "image/jpeg", "buffer": jpeg().getvalue()}]
    )
    expect(page.locator(".q-photo-box.has-file")).to_have_count(1)
    ui.check("photos")
    ui.submit("form:has(#title) button[type=submit]")
    expect(page.locator("h1")).to_contain_text("Help with the power bill")
    ui.check("detail")
    assert_clean(ui)


def test_chip_in_with_an_app(ui: Ui, live_server: LiveServer) -> None:
    donor = live_server.make_user("donor")
    post_id = open_post_by_someone_else(live_server)
    ui.login(donor)
    ui.goto(f"/posts/{post_id}")
    page = ui.page
    ui.check("post")
    # Chip in is the action bar's one filled pill, and opens as a sheet over the post (#322).
    page.click(".action-bar .action-primary")
    page.wait_for_url(re.compile(r"/posts/\d+/chip-in$"))
    # Stripe is off in e2e, so the pay-app path is the one shown.
    expect(page.locator("form.chip-in")).to_be_visible()
    ui.check("chip-in")
    page.fill("#chip-amount", "15")
    # The first option is the "Choose app" placeholder; pick the first real app.
    first_app = page.locator("#method option:not([value=''])").first.get_attribute("value")
    page.select_option("#method", first_app)
    ui.submit("form.chip-in .sent-row button[type=submit]")
    expect(page.locator("[data-gift-recorded]")).to_be_visible()
    ui.check("gift-recorded")
    assert_clean(ui)


def test_chip_in_logged_out(ui: Ui, live_server: LiveServer) -> None:
    ui.goto(f"/posts/{open_post_by_someone_else(live_server)}/chip-in")
    expect(ui.page.locator("#chip-in")).to_be_visible()
    ui.check("chip-in")
    assert_clean(ui)


def test_chat_mock(ui: Ui, live_server: LiveServer) -> None:
    ui.login(live_server.make_user("chatter"))
    ui.goto(f"/posts/{open_post_by_someone_else(live_server)}")
    ui.page.click(".action-bar .action-chat")
    ui.page.wait_for_url(re.compile(r"/posts/\d+/chat$"))
    expect(ui.page.locator(".chat-compose textarea")).to_be_disabled()
    ui.check("chat")
    assert_clean(ui)


def test_your_pages(ui: Ui, live_server: LiveServer) -> None:
    user = live_server.make_user("you")
    ui.login(user)
    for step, path in [
        ("profile", f"/u/{user}"),
        ("gifts", "/gifts"),
        ("settings", "/profile"),
        ("leaders", "/leaders"),
    ]:
        ui.goto(path)
        ui.check(step)
    assert_clean(ui)


def test_public_pages(ui: Ui) -> None:
    for step, path in [
        ("rules", "/rules"),
        ("terms", "/terms"),
        ("privacy", "/privacy"),
        ("reset", "/reset"),
        ("not-found", "/no-such-page"),
    ]:
        ui.goto(path)
        ui.check(step)
    assert_clean(ui)


def test_arrival_respects_reduced_motion(make_ui: UiFactory) -> None:
    ui = make_ui(reduced_motion="reduce")
    ui.page.goto(ui.base + "/")
    # Measure while the arrival would still be running, then again once it's settled.
    ui.page.wait_for_timeout(100)
    early = long_motion(ui.page)
    ui.settle()
    late = long_motion(ui.page)
    ui.check("arrival-reduced", focus=False, extra=early + late)
    assert_clean(ui)


def open_card(ui: Ui, index: int) -> str:
    """Open the feed card at index (0 is the follow-through pick); returns its post path."""
    link = ui.page.locator(".post-card .post-title a").nth(index)
    href = link.get_attribute("href")
    assert href
    link.click()
    ui.page.wait_for_url(re.compile(re.escape(href) + "$"))
    return href


def test_feed_scrolls_and_back_keeps_your_place(ui: Ui, live_server: LiveServer) -> None:
    ui.login(live_server.make_user("scroller"))
    ui.goto("/feed")
    ui.check("feed")
    ui.page.mouse.wheel(0, 1200)
    ui.page.wait_for_function("() => scrollY > 600")
    before = ui.page.evaluate("scrollY")
    seen = ui.page.evaluate(
        "() => [...document.querySelectorAll('.post-card')]"
        ".findIndex(card => card.getBoundingClientRect().top > 80)"
    )
    open_card(ui, seen)
    ui.check("post")
    expect(ui.page.locator(".back-pill")).to_contain_text("Feed")
    ui.page.locator(".back-pill").click()
    ui.page.wait_for_url(re.compile(r"/feed$"))
    ui.page.wait_for_function(f"() => Math.abs(scrollY - {before}) < 4")
    assert_clean(ui)


def test_show_less_folds_the_card_in_place(ui: Ui, live_server: LiveServer) -> None:
    ui.login(live_server.make_user("lesser"))
    ui.goto("/feed")
    # The first card is the follow-through pick, which always stays first, so it has no Show less.
    card = ui.page.locator(".post-card").nth(1)
    category = card.get_attribute("data-category")
    card.locator(".menu-button").click()
    expect(card.locator(".menu-panel")).to_be_visible()
    ui.check("card-menu")
    card.locator("form[action*='/feed/less/'] button").click()
    note = ui.page.locator(".feed-note")
    expect(note).to_be_visible()
    expect(ui.page.locator(f".post-card[data-category='{category}']:visible")).to_have_count(0)
    assert ui.path() == "/feed"  # in place, no reload
    ui.check("show-less")
    note.get_by_role("button", name="Undo").click()
    expect(note).to_have_count(0)
    expect(card).to_be_visible()


def test_the_photo_viewer_closes_with_back(ui: Ui, live_server: LiveServer) -> None:
    ui.login(live_server.make_user("looker"))
    ui.goto("/feed")
    tile = ui.page.locator(".post-card .photo-tile").first
    tile.click()
    viewer = ui.page.locator("dialog.viewer")
    expect(viewer).to_be_visible()
    ui.check("viewer", focus=False)
    ui.page.go_back()
    expect(viewer).to_be_hidden()
    assert ui.path() == "/feed"


@pytest.mark.parametrize("size", ["mobile"])
def test_chip_in_and_chat_are_sheets_over_the_post(ui: Ui, live_server: LiveServer) -> None:
    ui.login(live_server.make_user("stacker"))
    ui.goto("/feed")
    post = open_card(ui, 1)
    ui.page.click(".action-bar .action-primary")
    ui.page.wait_for_url(re.compile(r"/chip-in$"))
    ui.page.evaluate(PULL_DOWN)
    ui.page.wait_for_url(re.compile(re.escape(post) + "$"))  # pulled down to the post, not the feed
    ui.page.click(".action-bar .action-chat")
    ui.page.wait_for_url(re.compile(r"/chat$"))
    ui.page.locator(".sheet-close").click()
    ui.page.wait_for_url(re.compile(re.escape(post) + "$"))
    ui.page.locator(".back-pill").click()
    ui.page.wait_for_url(re.compile(r"/feed$"))  # and the post goes back to the feed


@pytest.mark.parametrize("size", ["mobile"])
def test_the_front_door_holds_still_and_the_feed_scrolls(ui: Ui, live_server: LiveServer) -> None:
    overflow = "() => document.body.scrollHeight - document.body.clientHeight"
    # Still pages fit and are locked: a drag never pans or bounces them, a pinch still zooms.
    locked = "() => ['overflowY', 'touchAction'].map(k => getComputedStyle(document.body)[k])"
    for path in ["/", *(f"/how/{story}/{step}" for story in ("help", "ask") for step in (1, 2, 3))]:
        ui.goto(path)
        assert ui.page.evaluate(overflow) <= 1, path
        assert ui.page.evaluate(locked) == ["hidden", "pinch-zoom"], path
    # The feed scrolls the document itself, so Back can find your place (#322); the bar stays put.
    ui.login(live_server.make_user("still"))
    ui.goto("/feed")
    ui.page.mouse.wheel(0, 1500)
    ui.page.wait_for_function("() => scrollY > 0")
    bar_top = "document.querySelector('.topbar').getBoundingClientRect().top"
    assert ui.page.evaluate(bar_top) == 0
    circles = "document.querySelector('.topbar > nav').getBoundingClientRect().bottom"
    assert ui.page.evaluate(f"Math.abs({circles} - innerHeight) <= 1")


# Counts the pill's slides on each page, and notes what the bar showed right after a tap on it and
# again 800ms later. The notes outlive the page in sessionStorage, so the next page can read them.
RECORD_TAPS = """
window.slides = [];
const animate = Element.prototype.animate;
Element.prototype.animate = function (frames, options) {
  if (options?.pseudoElement === "::before") window.slides.push(this.textContent.trim());
  return animate.call(this, frames, options);
};
document.addEventListener("click", (event) => {
  const link = event.target.closest?.(".topbar > nav a");
  if (!link) return;
  const note = (key) => sessionStorage.setItem(key, JSON.stringify({
    path: window.location.pathname,
    current: document.querySelector('.topbar > nav a[aria-current="page"]')?.textContent.trim(),
    slides: window.slides,
    mark: parseFloat(getComputedStyle(link.querySelector(".icon")).opacity),
    going: document.querySelectorAll(".is-going").length,
  }));
  setTimeout(() => note("tap-at-once"), 0);
  setTimeout(() => note("tap-later"), 800);
});
"""
NOTES = "(key) => JSON.parse(sessionStorage.getItem(key))"


def slow(route: Route) -> None:
    """Hold a page back for over a second, as a slow connection would."""
    time.sleep(1.2)
    # A page given up on for another tap has nothing left to continue.
    with contextlib.suppress(PlaywrightError):
        route.continue_()


def test_a_tapped_section_answers_before_its_page_arrives(
    make_ui: UiFactory, live_server: LiveServer
) -> None:
    # Without the service worker, so the test itself can slow a page down.
    ui = make_ui(service_workers="block")
    page = ui.page
    page.add_init_script(RECORD_TAPS)
    ui.login(live_server.make_user("slider"))
    ui.goto("/feed")
    page.route(re.compile(r"/leaders"), slow)
    page.get_by_role("link", name="Leaders", exact=True).click()
    page.wait_for_url(re.compile(r"/leaders"))
    ui.settle()
    # Still on the feed, Leaders was already the current circle with the pill on its way (#410).
    at_once = page.evaluate(NOTES, "tap-at-once")
    assert at_once["path"].startswith("/feed")
    assert at_once["current"] == "Leaders"
    assert at_once["slides"] == ["Leaders"]
    assert at_once["mark"] == 1
    # The page was slow, so the circle's mark had started to breathe.
    later = page.evaluate(NOTES, "tap-later")
    assert later["path"].startswith("/feed")
    assert later["mark"] < 1
    expect(page.get_by_role("link", name="Leaders", exact=True)).to_have_attribute(
        "aria-current", "page"
    )
    expect(page.locator(".is-going")).to_have_count(0)
    # The slide had finished before this page came, so it doesn't play a second time.
    assert page.evaluate("window.slides") == []
    ui.check("leaders-after-tap")
    assert_clean(ui)


def test_a_second_tap_takes_over_from_the_first(
    make_ui: UiFactory, live_server: LiveServer
) -> None:
    ui = make_ui(service_workers="block")
    page = ui.page
    page.add_init_script(RECORD_TAPS)
    ui.login(live_server.make_user("twice"))
    ui.goto("/feed")
    page.route(re.compile(r"/(discover|leaders)"), slow)
    # Leaders is tapped from inside the page, 300ms after Discover and before Discover arrives.
    page.evaluate(
        """() => document.addEventListener("click", () => setTimeout(() =>
          [...document.querySelectorAll(".nav-main a")]
            .find((a) => a.textContent.trim() === "Leaders").click(),
        300), { once: true })"""
    )
    page.get_by_role("link", name="Discover", exact=True).click(no_wait_after=True)
    page.wait_for_url(re.compile(r"/leaders"))
    ui.settle()
    later = page.evaluate(NOTES, "tap-later")
    assert later["path"].startswith("/feed")
    # Only the circle tapped last is current and waiting.
    assert later["current"] == "Leaders"
    assert later["going"] == 1


def test_a_quick_page_picks_the_slide_up(ui: Ui, live_server: LiveServer) -> None:
    page = ui.page
    page.add_init_script(RECORD_TAPS)
    ui.login(live_server.make_user("quick"))
    ui.goto("/feed")
    page.get_by_role("link", name="Leaders", exact=True).click()
    page.wait_for_url(re.compile(r"/leaders"))
    ui.settle()
    assert page.evaluate(NOTES, "tap-at-once")["current"] == "Leaders"
    expect(page.get_by_role("link", name="Feed", exact=True)).not_to_have_attribute(
        "aria-current", "page"
    )
    expect(page.locator(".is-going")).to_have_count(0)


def test_a_tapped_section_answers_without_motion(
    make_ui: UiFactory, live_server: LiveServer
) -> None:
    ui = make_ui(reduced_motion="reduce", service_workers="block")
    page = ui.page
    page.add_init_script(RECORD_TAPS)
    ui.login(live_server.make_user("calm"))
    ui.goto("/feed")
    page.route(re.compile(r"/discover"), slow)
    page.get_by_role("link", name="Discover", exact=True).click()
    page.wait_for_url(re.compile(r"/discover"))
    ui.settle()
    at_once = page.evaluate(NOTES, "tap-at-once")
    assert at_once["current"] == "Discover"
    # Nothing slides; the slow page still shows, as a mark that dims once and holds.
    assert at_once["slides"] == []
    assert page.evaluate(NOTES, "tap-later")["mark"] == pytest.approx(0.6)
    assert page.evaluate("window.slides") == []


@pytest.mark.parametrize("size", ["mobile"])
def test_log_in_bubble_fills_the_phone(ui: Ui) -> None:
    ui.goto("/login")
    gap = "() => innerHeight - document.querySelector('.join-step').getBoundingClientRect().bottom"
    assert ui.page.evaluate(gap) <= 40  # only the tail and a gutter below the bubble (#237)


@pytest.mark.parametrize("size", ["mobile"])
def test_to_confirm_badge_floats_on_the_bell(ui: Ui) -> None:
    ui.login("dev_tom")  # the seed leaves dev_tom a gift to confirm
    bell = ui.page.locator(".nav-bell")
    expect(bell.locator(".badge")).to_be_visible()
    assert bell.locator(".badge").evaluate("el => getComputedStyle(el).position") == "absolute"


def waiting_gift(live_server: LiveServer) -> str:
    """A new poster with one gift waiting for them to confirm; returns the poster's username."""
    poster, donor = live_server.make_user("bell"), live_server.make_user("giver")
    with live_server.app.app_context():
        owner = db.session.scalars(select(User).where(User.username == poster)).one()
        giver = db.session.scalars(select(User).where(User.username == donor)).one()
        post = Post(
            user=owner, kind=PostKind.NEED, title="Power bill", body="Short.", goal_cents=8_000
        )
        gift = Donation(post=post, donor=giver, amount_cents=1_500, method=PaymentMethod.VENMO)
        db.session.add_all([post, gift])
        db.session.commit()
    return poster


def test_the_bell_opens_activity_and_confirming_clears_it(ui: Ui, live_server: LiveServer) -> None:
    ui.login(waiting_gift(live_server))
    expect(ui.page.locator(".nav-bell .badge")).to_have_text("1")
    ui.page.locator(".nav-bell").click()
    ui.page.wait_for_url(re.compile(r"/activity$"))
    ui.check("activity")
    ui.submit(".gift form[action$='/confirm'] button")
    expect(ui.page.locator(".flash-success")).to_be_visible()
    expect(ui.page.locator(".nav-bell .badge")).to_have_count(0)
    ui.check("activity-confirmed")
    assert_clean(ui)


def test_discover_finds_a_person_then_their_ask(ui: Ui, live_server: LiveServer) -> None:
    ui.login(live_server.make_user("finder"))
    ui.page.locator(".topbar > nav a[href='/discover']").click()
    ui.page.wait_for_url(re.compile(r"/discover$"))
    ui.check("discover")
    ui.page.fill("#q", "maria")
    with ui.page.expect_navigation():
        ui.page.press("#q", "Enter")
    ui.settle()
    ui.page.wait_for_url(re.compile(r"/discover\?q=maria"))
    ui.check("discover-results")
    ui.page.locator(".person-row[href='/u/maria_g']").click()
    ui.page.wait_for_url(re.compile(r"/u/maria_g$"))
    ui.page.locator(".profile-posts .post-title a").first.click()
    ui.page.wait_for_url(re.compile(r"/posts/\d+$"))
    expect(ui.page.locator(".back-pill")).to_contain_text("maria_g")
    ui.page.locator(".back-pill").click()
    ui.page.wait_for_url(re.compile(r"/u/maria_g$"))
    assert_clean(ui)


PULL_DOWN = """() => {
  const at = (y) => [new Touch({identifier: 1, target: document.body, clientX: 200, clientY: y})];
  const fire = (type, y) => document.dispatchEvent(new TouchEvent(type, {
    touches: type === "touchend" ? [] : at(y), changedTouches: at(y), bubbles: true}));
  fire("touchstart", 200);
  fire("touchmove", 300);
  fire("touchmove", 420);
  fire("touchend", 420);
}"""


def test_block_asks_first_then_blocks(ui: Ui, live_server: LiveServer) -> None:
    ui.login(live_server.make_user("blocker"))
    ui.goto("/u/maria_g")
    # Block lives in the profile's "…" menu (#324).
    menu = ui.page.locator(".topbar .menu-button")
    menu.click()
    ui.page.get_by_role("button", name="Block maria_g").click()
    question = ui.page.locator(".topbar .block-confirm")
    expect(question).to_be_visible()  # nothing is blocked until they say so
    ui.check("block-ask")
    ui.page.locator(".topbar .block-cancel").click()
    expect(question).to_be_hidden()
    ui.page.get_by_role("button", name="Block maria_g").click()
    ui.submit(".topbar .block-confirm .btn-danger")
    ui.page.locator(".topbar .menu-button").click()
    expect(ui.page.get_by_role("button", name="Unblock maria_g")).to_be_visible()
    ui.goto("/profile#blocked")
    expect(ui.page.locator("#blocked .settings-item")).to_have_count(1)
    ui.check("blocked-list")
