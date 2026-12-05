from datetime import UTC, datetime, timedelta

import pytest

from app.feed import Cursor
from app.models import PostCategory
from app.timefmt import format_ago

NOW = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


def test_a_cursor_survives_a_round_trip() -> None:
    cursor = Cursor(PostCategory.BILLS, datetime(2026, 11, 30, 8, 15, 42, 123456, tzinfo=UTC), 77)
    assert cursor.dump().startswith("bills-")
    assert Cursor.parse(cursor.dump()) == cursor


@pytest.mark.parametrize(
    "raw",
    [None, "", "x", "1-2", "rent-2-3-4", "loans-5-6", "rent-5-0", "rent-x-1", "rent-9" * 3 + "-1"],
)
def test_a_malformed_cursor_reads_as_none(raw: str | None) -> None:
    assert Cursor.parse(raw) is None


@pytest.mark.parametrize(
    ("ago", "said"),
    [
        (timedelta(seconds=20), "now"),
        (timedelta(minutes=5), "5m"),
        (timedelta(hours=3, minutes=59), "3h"),
        (timedelta(days=2), "2d"),
        (timedelta(days=9), "Nov 26"),
        (timedelta(days=400), "Oct 31, 2025"),
    ],
)
def test_time_ago_reads_like_a_feed(ago: timedelta, said: str) -> None:
    assert format_ago(NOW - ago, now=NOW) == said


def test_time_ago_takes_the_naive_times_sqlite_returns() -> None:
    assert format_ago((NOW - timedelta(hours=2)).replace(tzinfo=None), now=NOW) == "2h"
