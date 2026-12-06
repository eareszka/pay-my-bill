import pytest

from app.moderation import (
    is_objectionable,
    objectionable_username,
    review_reason,
    staff_like,
    without_hidden_characters,
)


@pytest.mark.parametrize(
    "text",
    [
        "you f4gg0t",
        "N I G G E R",
        "n\u0456gga",
        "what a r3tard",
        "a retarded idea",
        "free p0rn",
        "pornography",
        "porn0s",
        "dirty spics",
        "dumb wh0re",
        "kill yourself",
        "go kill urself",
        "Sieg Heil",
    ],
)
def test_flags_objectionable_words(text: str) -> None:
    assert is_objectionable(text)


@pytest.mark.parametrize(
    "text",
    [
        # Listed words inside everyday ones.
        "Scunthorpe United",
        "Spicy food and spices for the pantry",
        "Spiced rum for Sean Spicer",
        "Spic and Span for the new place",
        "an auspicious start",
        "she was sniggering",
        "a niggardly sum",
        "fire retardant spray",
        "the engine retarder broke",
        "skill yourself up",
        "this will kill your self-esteem",
        # Names and initials.
        "Pornchai and Pornthip",
        "Kike Hernandez",
        "K. Y. S.",
        "a Kyser capo",
        # Left off the list on purpose (#355).
        "a chink in the armor",
        "my tranny went out",
        "summa cum laude",
        "I'm a rape survivor and need therapy",
    ],
)
def test_leaves_everyday_words_and_names_alone(text: str) -> None:
    assert not is_objectionable(text)


def test_review_reason_names_the_lists() -> None:
    assert review_reason("Rent help", "Behind on rent") is None
    assert review_reason("Seed money", "For my LLC") == "the fundraising word list"
    assert review_reason("Rent", "you wh0re") == "the objectionable word list"
    assert review_reason("Startup", "for a slut") == (
        "the fundraising and objectionable word lists"
    )


@pytest.mark.parametrize("text", ["just kys", "k.y.s", "a kike"])
def test_words_that_are_also_names_only_send_a_post_to_review(text: str) -> None:
    # Also a name or initials, so they never refuse a field (#355).
    assert not is_objectionable(text)
    assert review_reason("Rent", text) == "the objectionable word list"


@pytest.mark.parametrize(
    "name",
    [
        "admin",
        "admin1",
        "1admin",
        "adm1n",
        "admln",
        "adrnin",
        "admins",
        "adminhelp",
        "superadmin",
        "the_admin",
        "ad.min",
        "a.d.m.i.n",
        "support_team",
        "techsupport",
        "5upport",
        "m0d",
        "moderator",
        "moderators",
        "official.tom",
        "staff",
        "help.desk",
        "no_reply",
        "deleted_42",
        "yearnly",
        "yearn1y",
        "yeamly",
        "theyearnlyteam",
        "y.e.a.r.n.l.y",
    ],
)
def test_staff_like_names(name: str) -> None:
    assert staff_like(name)


@pytest.mark.parametrize(
    "name",
    [
        "maria_g",
        "dev_tom",
        "supportive_mom",
        "moderna_fan",
        "modest",
        "staffy_dog",
        "badminton",
        "admiral",
        "admit_one",
        "yearning",
        "early_bird",
        "abuse_survivor",
        "newbie_phone",
    ],
)
def test_ordinary_names_are_not_staff_like(name: str) -> None:
    assert not staff_like(name)


@pytest.mark.parametrize(
    "name", ["ihateniggers", "big_f4ggot", "porno_king", "r3tard", "dildo.master", "f4ggot-lol"]
)
def test_objectionable_usernames_and_handles(name: str) -> None:
    assert objectionable_username(name)


@pytest.mark.parametrize(
    "name",
    [
        "spicy_tacos",
        "spicer",
        "scunthorpe_fan",
        "fire_retardant",
        "kyser",
        "sniggering_sam",
        "pornchai88",
        "bostoncreampie",
        "kike_h",
        "maria_g",
    ],
)
def test_ordinary_usernames_pass_the_word_check(name: str) -> None:
    assert not objectionable_username(name)


def test_hidden_characters_go_and_breaks_become_spaces() -> None:
    assert without_hidden_characters("Sara\u202esota\u200b") == "Sarasota"
    assert without_hidden_characters("New\tYork\u2028") == "New York "
    # Zero-width joiners are part of spelling in some scripts, and accents are letters.
    assert without_hidden_characters("Mi\u200cra") == "Mi\u200cra"
    assert without_hidden_characters("S\u00e3o Paulo") == "S\u00e3o Paulo"
