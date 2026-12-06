"""A signed-in page that Back brings out of the browser's page cache once its login is over (#344).

Browsers in automation keep no page cache, so the tests send the event a restored page gets.
"""

import pytest

from tests.e2e.conftest import LiveServer, Ui

pytestmark = pytest.mark.e2e
RESTORED = "dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))"


def test_a_restored_page_reloads_once_its_login_is_over(ui: Ui, live_server: LiveServer) -> None:
    ui.login(live_server.make_user("leaver"))
    ui.goto("/profile")
    # Log out in a second tab, which leaves this one showing Settings.
    other = ui.page.context.new_page()
    other.goto(live_server.url + "/profile")
    with other.expect_navigation():
        other.click("form[action='/logout'] button")
    with ui.page.expect_navigation():
        ui.page.evaluate(RESTORED)
    ui.settle()
    assert ui.path() == "/login?next=/profile"


def test_a_restored_page_stays_while_still_signed_in(ui: Ui, live_server: LiveServer) -> None:
    ui.login(live_server.make_user("stayer"))
    ui.goto("/profile")
    ui.page.evaluate("window.stillHere = true")
    ui.page.evaluate(RESTORED)
    ui.page.wait_for_timeout(1000)
    assert ui.page.evaluate("window.stillHere === true")
    assert ui.path() == "/profile"
