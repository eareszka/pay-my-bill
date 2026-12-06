import pytest

from app.urls import without_tokens


@pytest.mark.parametrize(
    ("text", "cut"),
    [
        ("/reset/eyJ1Ijo1fQ.aBc-12_x.Zz9", "/reset/[token]"),
        ("/gifts/answer/eyJkIjo3fQ.x.y/confirm", "/gifts/answer/[token]/confirm"),
        ("https://yearnly.app/verify/eyJ1Ijo1fQ.a.b?x=1", "https://yearnly.app/verify/[token]?x=1"),
        ("Exception on /reset/tok [POST]", "Exception on /reset/[token] [POST]"),
        # A login link carries the token percent-encoded in ?next= (#342).
        ("/login?next=%2Fverify%2FeyJ1Ijo1fQ.a.b", "/login?next=%2Fverify%2F[token]"),
        ("/login?next=%2fverify%2feyJ1Ijo1fQ", "/login?next=%2fverify%2f[token]"),
        ("next=%2Fgifts%2Fanswer%2Ftok%2Fconfirm", "next=%2Fgifts%2Fanswer%2F[token]%2Fconfirm"),
        # Quotes, brackets, and commas around a path stay put.
        ("bad link '/reset/tok4'", "bad link '/reset/[token]'"),
        ('("/verify/abc"), next', '("/verify/[token]"), next'),
    ],
)
def test_without_tokens_cuts_link_tokens(text: str, cut: str) -> None:
    assert without_tokens(text) == cut


@pytest.mark.parametrize(
    "text",
    [
        # Pages under the same paths that hold no token keep their names (#342).
        "Exception on /verify/pending [GET]",
        "Exception on /verify/resend [POST]",
        "/reset",
        "/password-reset/abc",
        "/verify/",
    ],
)
def test_without_tokens_leaves_other_paths(text: str) -> None:
    assert without_tokens(text) == text


def test_a_token_that_starts_like_a_page_name_is_still_cut() -> None:
    assert without_tokens("/verify/pendingX.y") == "/verify/[token]"
