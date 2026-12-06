import re
import unicodedata

# Business, startup, and investment fundraising is banned (PRD, T3). A match on a post
# only sends it to the review queue, so the list can lean toward false positives.
FUNDRAISING_KEYWORDS = (
    "invest",
    "startup",
    "start-up",
    "business",
    "equity",
    "seed",
    "llc",
    "inventory",
    "pre-order",
    "preorder",
    "launch",
    "crowdfund",
    "shares",
    "roi",
    "venture",
    "franchise",
    "stock",
    "crypto",
)
# Added after the security audit (#158). Posts only: a results update is refused, not
# reviewed, so everyday words like "shop" would leave a poster stuck rewording a thank-you.
POST_ONLY_KEYWORDS = (
    "company",
    "companies",
    "funding",
    "capital",
    "profit",
    "profitable",
    "return on",
    "angel",
    "shop",
)
# Phrases that need more than a word list: "my brand" but not "my brand new".
POST_ONLY_PHRASES = (r"my brand(?![ -]new)",)
# Slurs and sexual words, the filter App Store guideline 1.2 asks for (#355, owner's
# decision). A post that uses one waits for review, and a results update, bio, city, payer
# name, payment handle, or new username that uses one is refused, so only words with no
# everyday sense are here. Left out on purpose: words with an innocent meaning ("a chink
# in the armor", "tranny" for a transmission, "cum laude"), reclaimed words, and words
# people need to tell what happened to them, like "rape". Reports and admin removal cover
# the rest.
OBJECTIONABLE_WORDS = (
    "beaner",
    "blowjob",
    "bukkake",
    "creampie",
    "cunt",
    "dildo",
    "faggot",
    "gangbang",
    "gook",
    "handjob",
    "jizz",
    "raghead",
    "slut",
    "towelhead",
    "wetback",
    "whore",
)
OBJECTIONABLE_PHRASES = (
    r"nigg(?:er|a|ah|uh|az)",
    # Not Thai names such as Pornchai and Pornthip.
    r"porn(?:o|ography|ographic|star|hub)?",
    # Only as they are: with the usual endings these would catch "spices", "Spicer", and
    # "retarder" (a truck brake).
    r"spics?(?![a-z0-9])",
    r"retard(?:s|ed)?(?![a-z0-9])",
    # Not "kill your self-doubt".
    r"kill (?:yo)?ur ?sel(?:f|ves)(?!-)",
    r"sieg heil",
    r"heil hitler",
)
# Also a name (Kike, for Enrique) or initials (K. Y. S.), so these only send a post to
# review and never refuse a field.
OBJECTIONABLE_POST_ONLY = (r"kike", r"kys(?![a-z0-9])")
# Usernames and handles run words together ("ihate…"), so these, which don't turn up
# inside everyday words or names, count anywhere in one.
_IN_USERNAMES = (
    "blowjob",
    "bukkake",
    "dildo",
    "faggot",
    "heilhitler",
    "killyourself",
    "nigga",
    "nigger",
    "raghead",
    "siegheil",
    "towelhead",
    "wetback",
    "whore",
)
# Everyday words with one of those inside, taken out first.
_EVERYDAY_IN_NAMES = re.compile(r"snigger|niggard")
# Everyday phrases that contain a listed word, taken out before matching.
_EVERYDAY = re.compile(
    r"(?<![a-z0-9])(?:los angeles|capital one|stock(?:s|ed|ing)? up|non-?profits?"
    r"|spick? (?:and|&|n) span)(?![a-z0-9])"
)

# Inflections ("invested", "startups", "businesses", "launching") still match. Hyphens
# count as word breaks, so "small-business" and "seed-funding" match too.
_SUFFIXES = r"(?:s|es|ed|d|ing|ment|ments|or|ors|er|ers)?"


def _pattern(words: tuple[str, ...], phrases: tuple[str, ...] = ()) -> re.Pattern[str]:
    alternatives = [*(re.escape(w) for w in words), *phrases]
    return re.compile(
        r"(?<![a-z0-9])(?:" + "|".join(alternatives) + r")" + _SUFFIXES + r"(?![a-z0-9])"
    )


_POST_PATTERN = _pattern(FUNDRAISING_KEYWORDS + POST_ONLY_KEYWORDS, POST_ONLY_PHRASES)
_UPDATE_PATTERN = _pattern(FUNDRAISING_KEYWORDS)
_OBJECTIONABLE_PATTERN = _pattern(OBJECTIONABLE_WORDS, OBJECTIONABLE_PHRASES)
_OBJECTIONABLE_POST_PATTERN = _pattern(
    OBJECTIONABLE_WORDS, OBJECTIONABLE_PHRASES + OBJECTIONABLE_POST_ONLY
)

# Disguises seen in the audit: hidden characters, look-alike letters from other
# alphabets, digits and symbols for letters, and letters spaced out one at a time (#158).
_LOOKALIKES = str.maketrans(
    "\u0430\u0435\u043e\u0440\u0441\u0443\u0445\u0456\u0458\u0455\u0501\u04cf\u043a\u043c\u0442\u043d\u0432\u03bf\u03b1\u03b5\u03b9\u03ba\u03bd\u03c1\u03c4\u03c5",
    "aeopcyxijsdlkmthboaeiknptu",
)
_DOTLESS_I = str.maketrans({0x131: "i"})
_LEET = str.maketrans("013457@$", "oieastas")
# Starts only where a token starts, so a long run with no letter is scanned once,
# not once from every position (#158).
_WORD = re.compile(r"(?<![a-z0-9@$])[0-9@$]*[a-z][a-z0-9@$]*")
_GAP = "[ .,:;+~'_*" + chr(0xB7) + "|/-]+"
_SPACED = re.compile(r"(?<![a-z0-9])[a-z0-9@$!](?:" + _GAP + r"[a-z0-9@$!](?![a-z0-9])){2,}")
# "bus!ness", "bu5!ness": an i stand-in only with a letter or digit on both sides.
_I_INSIDE = re.compile(r"(?<=[a-z0-9@$])[!|](?=[a-z0-9@$])")
# Blank characters that aren't format characters: the combining grapheme joiner,
# Hangul fillers, and the braille blank.
_BLANKS = frozenset(map(chr, (0x34F, 0x115F, 0x1160, 0x3164, 0xFFA0, 0x2800)))


def _visible(c: str) -> bool:
    # Format characters (zero-width spaces, joiners, soft hyphens) and blanks render as
    # nothing, so they can hide inside a word.
    return unicodedata.category(c) != "Cf" and c not in _BLANKS


def normalize(text: str) -> str:
    """Fold a post's text so disguised words read as the plain words."""
    text = "".join(c for c in unicodedata.normalize("NFKC", text) if _visible(c))
    # Drop every mark (accents, variation selectors) before reading look-alikes, so an
    # accented look-alike folds too.
    marks = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in marks if not unicodedata.category(c).startswith("M"))
    text = text.lower().translate(_LOOKALIKES).translate(_DOTLESS_I)
    # One letter per line or tab is spacing too.
    text = re.sub(r"\s+", " ", text)
    # Join letters spaced out one at a time ("b.u.s.i.n.e.s.s"), then read digits and
    # symbols inside words as letters ("bus1ness"). Plain numbers like $500 stay as they are.
    text = _SPACED.sub(lambda m: re.sub(_GAP, "", m.group(0)), text)
    text = _I_INSIDE.sub("i", text)
    text = _WORD.sub(lambda m: m.group(0).translate(_LEET), text)
    return _EVERYDAY.sub(" ", text)


def flagged_keywords(*texts: str, pattern: re.Pattern[str] = _POST_PATTERN) -> list[str]:
    found = (m.group(0) for text in texts for m in pattern.finditer(normalize(text)))
    return sorted(set(found))


def is_flagged(*texts: str) -> bool:
    return bool(flagged_keywords(*texts))


def update_flagged_keywords(text: str) -> list[str]:
    """The narrower check for results updates, which are refused rather than reviewed."""
    return flagged_keywords(text, pattern=_UPDATE_PATTERN)


def is_objectionable(*texts: str) -> bool:
    """Whether any of the texts uses a slur or sexual word, disguised or not (#355)."""
    return bool(flagged_keywords(*texts, pattern=_OBJECTIONABLE_PATTERN))


def review_reason(*texts: str) -> str | None:
    """The word lists a post matched, for the admins' review email; None if neither."""
    lists = [
        name
        for name, matched in (
            ("fundraising", is_flagged(*texts)),
            ("objectionable", bool(flagged_keywords(*texts, pattern=_OBJECTIONABLE_POST_PATTERN))),
        )
        if matched
    ]
    if not lists:
        return None
    return f"the {' and '.join(lists)} word list{'s' if len(lists) > 1 else ''}"


def objectionable_username(username: str) -> bool:
    """For usernames and payment handles, which run words together, so the longer words
    count anywhere in one (#355)."""
    joined = re.sub(r"[._-]", "", normalize(username))
    inside = _EVERYDAY_IN_NAMES.sub("", joined)
    return is_objectionable(username) or any(word in inside for word in _IN_USERNAMES)


# Names that read as Yearnly's own staff, refused for new accounts (#355). Deleted accounts
# are renamed "deleted-<id>", so "deleted" is here too.
STAFF_NAMES = (
    "admin",
    "administrator",
    "deleted",
    "helpdesk",
    "mod",
    "moderator",
    "noreply",
    "official",
    "postmaster",
    "staff",
    "support",
    "sysadmin",
    "webmaster",
    "yearnly",
)
# Look-alikes read the same on both sides: digits as letters, "i" and "l" as one, "rn" as
# "m" ("yeamly"), and "vv" as "w".
_NAME_FOLD = str.maketrans("0134578i", "oleastbl")
_DIGITS = "0123456789"


def _fold_name(text: str) -> str:
    return text.translate(_NAME_FOLD).replace("rn", "m").replace("vv", "w")


_STAFF_FOLDED = frozenset(map(_fold_name, STAFF_NAMES))
_BRAND = _fold_name("yearnly")
# Run into other letters, these still read as staff ("admins", "techsupport"). Not every
# staff word: "mod", "support", and "official" start everyday words too.
_STAFF_STARTS = tuple(map(_fold_name, ("admin", "moderator")))
_STAFF_ENDS = tuple(map(_fold_name, ("admin", "moderator", "support")))


def staff_like(username: str) -> bool:
    """Whether a username reads as Yearnly staff: a staff word as the whole name or as a
    part between dots and underscores (digits at its ends dropped or read as letters), a
    name that starts or ends with one of the plainest, or "yearnly" anywhere."""
    joined = username.replace(".", "").replace("_", "")
    parts = [*re.split(r"[._]+", username), joined]
    folded = {_fold_name(text) for part in parts for text in (part, part.strip(_DIGITS))}
    whole = _fold_name(joined.strip(_DIGITS))
    return (
        bool(folded & _STAFF_FOLDED)
        or _BRAND in whole
        or whole.startswith(_STAFF_STARTS)
        or whole.endswith(_STAFF_ENDS)
    )


# Zero-width joiners are part of spelling in some scripts. The other format characters,
# such as text-direction overrides and zero-width spaces, only disguise or reorder text.
_JOINERS = frozenset(map(chr, (0x200C, 0x200D)))
_LINE_BREAKS = frozenset(map(chr, (0x2028, 0x2029)))


def without_hidden_characters(text: str) -> str:
    """For one-line labels other people read, like a city or a payer name (#355): control
    characters and line breaks become spaces, and format characters other than the
    zero-width joiners are dropped."""
    kept = []
    for c in text:
        category = unicodedata.category(c)
        if category == "Cc" or c in _LINE_BREAKS:
            kept.append(" ")
        elif category != "Cf" or c in _JOINERS:
            kept.append(c)
    return "".join(kept)
