"""App Store screenshots (#260): the real app on seed data at Apple's two required iPhone sizes.

Run with `pytest -m appstore --no-cov`. It writes PNGs to docs/app-store/screenshots/.
"""

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page

from app.seed import SEED_PASSWORD
from tests.e2e.conftest import LiveServer

OUT = Path(__file__).resolve().parents[2] / "docs" / "app-store" / "screenshots"
# Points at @3x: 402x874 is 1206x2622 (6.3", the size App Store Connect requires),
# 430x932 is 1290x2796 (6.7"/6.9"), and 414x896 is 1242x2688 (6.5").
SIZES = {"6.3in": (402, 874), "6.7in": (430, 932), "6.5in": (414, 896)}
DONOR = "dev_tom"  # a seed account with gifts, a level, and a gift to confirm
# The iOS shell appends YearnlyApp to its user agent (mobile/capacitor.config.json), and the
# server hides web-only features for it, so the screenshots show what the app shows (#396).
APP_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Mobile/15E148 YearnlyApp"
)


def settle(page: Page) -> None:
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(1500)


@pytest.mark.appstore
@pytest.mark.parametrize("size", list(SIZES))
def test_app_store_screenshots(browser: Browser, live_server: LiveServer, size: str) -> None:
    width, height = SIZES[size]
    context = browser.new_context(
        viewport={"width": width, "height": height},
        device_scale_factor=3,
        is_mobile=True,
        has_touch=True,
        user_agent=APP_UA,
    )
    page = context.new_page()
    out = OUT / size
    out.mkdir(parents=True, exist_ok=True)

    def shot(name: str, path: str) -> None:
        page.goto(live_server.url + path)
        settle(page)
        page.screenshot(path=out / f"{name}.png")

    shot("1-front-door", "/")
    shot("2-how-it-works", "/how/help/1")
    page.goto(live_server.url + "/login")
    page.fill("#identifier", DONOR)
    page.fill("#password", SEED_PASSWORD)
    page.locator("form:has(#identifier) button[type=submit]").click()
    settle(page)
    shot("3-feed", "/feed")
    page.locator(".post-card .post-title a").nth(1).click()
    settle(page)
    page.screenshot(path=out / "4-post.png")
    # Chip in is the action bar's one filled pill, a sheet over the post (#322).
    page.locator(".action-bar .action-primary").click()
    settle(page)
    page.screenshot(path=out / "5-chip-in.png")
    shot("6-you", f"/u/{DONOR}?tab=chipped")
    shot("7-leaders", "/leaders")
    context.close()
