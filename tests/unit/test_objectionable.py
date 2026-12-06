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
        "nіgga",
        "what a r3tard",
        "a retarded idea",
        "free p0rn",
        "pornography",
        "dirty spics",
        "dumb wh0re",
        "just kys",
        "k.y.s",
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
        "a Kyser capo",
        # Left off the list on purpose (#355).
        "a chink in the armor",
        "my tranny went out",
        "summa cum laude",
        "I'm a rape survivor and need therapy",
    ],
)
def test_leaves_everyday_words_alone(text: str) -> None:
    assert not is_objectionable(text)


def test_review_reason_names_the_lists() -> None:
    assert review_reason("Rent help", "Behind on rent") is None
    assert review_reason("Seed money", "For my LLC") == "the fundraising word list"
    assert review_reason("Rent", "kys") == "the objectionable word list"
    assert review_reason("Startup", "kys") == "the fundraising and objectionable word lists"


@pytest.mark.parametrize(
    "name",
    [
        "admin",
        "admin1",
        "1admin",
        "adm1n",
        "admln",
        "adrnin",
        "the_admin",
        "ad.min",
        "a.d.m.i.n",
        "support_team",
        "5upport",
        "m0d",
        "moderator",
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
        "yearning",
        "early_bird",
        "abuse_survivor",
        "newbie_phone",
    ],
)
def test_ordinary_names_are_not_staff_like(name: str) -> None:
    assert not staff_like(name)


@pytest.mark.parametrize(
    "name", ["ihateniggers", "big_f4ggot", "pornking", "r3tard", "dildo.master", "k.y.s"]
)
def test_objectionable_usernames(name: str) -> None:
    assert objectionable_username(name)


@pytest.mark.parametrize(
    "name", ["spicy_tacos", "spicer", "scunthorpe_fan", "fire_retardant", "kyser", "maria_g"]
)
def test_ordinary_usernames_pass_the_word_check(name: str) -> None:
    assert not objectionable_username(name)


def test_hidden_characters_are_dropped() -> None:
    # A text-direction override, a zero-width space, a tab, and a line separator.
    assert without_hidden_characters("New‮ York​\t ") == "New York"
    assert without_hidden_characters("São Paulo") == "São Paulo"
