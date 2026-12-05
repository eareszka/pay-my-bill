---
version: 1
slug: "app-templates-base-html"
primary_target: "app/templates/base.html"
related_targets: ["app/templates/index.html","app/templates/posts/show.html","app/templates/posts/chip_in.html","app/templates/profile/show.html","app/templates/leaders/index.html","app/static/css/app.css"]
---

## Scope

The app shell and every working screen: feed, post sheet, Chip in, chat, posting, profile, settings, gifts answer, leaders, reports, admin, legal, errors and offline. Visitor mode: Operate. Replaces the Tip Jar world (owner, 2026-12-05, epic #320). The logged-out home and the how-it-works stories have their own Persuade brief.

## Audience and task

- Donors (primary user): on a phone, see one person's ask at a time, swipe on or back, push a kind later, open the post, and chip in within a few taps.
- Posters: ask plainly, confirm gifts, and report back to earn the top of the stack.
- States: an ask or none, open, closed, funded, update owed or overdue, gift waiting, confirmed, not received or expired, mid-drag in each direction, show-less undo, form errors, empty lists, long titles, names and cities.

## Constraints

- Owner, 2026-12-05 (#320): rebuild in Orb Social's design language (Mobbin reference) with Yearnly's brand. Keep the Yearnly name, the Y icon and the League Gothic wordmark; Yearnly green is the one accent; no Orb logo, dot-matrix type or dotted grid (App Store guideline 4.1). Reference screens seen: splash, welcome, For You feed, post detail, composer, profile setup. Everything else is extrapolated and disclosed.
- Every feature and workflow stays: the one-ticket deck (ADR 0013) with the owner's gestures (left next, right back, down show less, up opens the post) and a labeled button for each; works without JavaScript and at 360px without sideways scroll; "gift" and "chip in", never "donation" or "charity".
- Shipped in phases #321 to #326, each merged after CI and the owner's phone check. Rollback point: tag `pre-orb-redesign`.

## Direction contract

THESIS: One person's ask at a time, as a clean white card on a black stage, the way a modern social app shows a post, but sideways, with a way back, and one tap from a real gift. It refuses the old pastel fields, speech-bubble tails and condensed poster type, and the crowdfunding card grid.
OWN-WORLD: Pure black ground. Content in white cards: 30px corners, 8px from the screen edges, 6px apart, no shadows or borders. Dark-gray fills (#1c1c1e) for secondary pills, tags and circles on black; light-gray fills inside cards; black text on cards, white on the ground. Platform sans: large bold titles, semibold names with a small uppercase byline. Yearnly green (#3a7558) is the only accent: the primary pill, the current nav circle, selected states, the meter fill, one byline segment. Lucide line icons in round 44 to 48px buttons. Red only for errors and destructive acts. League Gothic only in the wordmark.
STORY: The donor sees one person's ask as a card (who, where, what, the photo, how far along), flicks on or back, pushes a kind later, or opens the post; the post is a stack of cards that ends in Chat and Chip in.
FIRST VIEWPORT: Phone feed: a black status band with the avatar circle at top right; All, Needs and Wants as dark segmented pills at the top; the ask card fills the stage with the monogram, @name, byline, headline, a three-line story and the cover photo inset with 16px corners taking the rest, then its action row (amount and meter; Back, Less and Next light circles, the count, See more). Under the card the nav floats on black: Feed and Leaders (and Admin) as 48px gray circles at bottom left with the current one green, and "+" for Post at bottom right. Desktop: a black top bar with the wordmark and labeled items; the card and the Chip in panel side by side as two white cards, with Back and Next circles in the gutters.
FORM: Orb system with Yearnly's brand. The owner pinned it in place of a roll (#320, answer 2: "Orb system, Yearnly brand"), so no concept-seed ran. seed: none (unavailable). Signature move: the green circle slides from the section you left to the one you open, and in the feed the next card is already waiting under the one you drag.
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
