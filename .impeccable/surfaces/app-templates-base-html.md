---
version: 1
slug: "app-templates-base-html"
primary_target: "app/templates/base.html"
related_targets: ["app/templates/feed/index.html","app/templates/posts/_card.html","app/templates/posts/show.html","app/templates/posts/chip_in.html","app/templates/profile/show.html","app/static/css/app.css"]
---

## Scope

The app shell and every working screen: feed, post, photo viewer, Chip in, Chat, composer, profile, Settings, Leaders, reports, admin, legal, errors and offline. Visitor mode: Operate. Owner, 2026-12-05 (#320): rebuild the experience around Orb Social's product model; this is not a restyle. Discover and Activity have their own briefs, and so do the sign-up screens and the How stories.

## Audience and task

- Donors (the primary user): open the app into a feed, scroll asks as cards, open one, chip in within a few taps, and come back to the same spot.
- Posters: post from "+", confirm gifts from the bell, and report back.
- States:
  - feed: loading more, reached the end, empty, failed to load;
  - post: open, closed, funded, in review or removed; update owed, overdue or posted;
  - a card gift returning (`?paid=1`), Show less with undo, logged out;
  - long titles, names and cities.

## Constraints

- **Owner decisions on #320 (2026-12-05):**
  - a UX rebuild only, with no new tables;
  - simple search in Discover;
  - logged-out visitors land in the feed;
  - the bell opens Activity;
  - the feed filter is the "For you ▾" title menu.
- **Brand:**
  - Yearnly's name, Y icon and League Gothic wordmark; green is the one accent;
  - no Orb logo, dot-matrix type or dotted grid (App Store guideline 4.1);
  - flash messages stay in the page flow, and emoji stay in the fact pills and category choices.
- **Platform:**
  - every feature stays reachable;
  - it works without JavaScript and at 360px without sideways scroll, in Safari and in the iOS app;
  - the iOS app has no edge-swipe Back, so every detail screen has a Back button on screen;
  - the words are "gift" and "chip in", never "donation" or "charity".
- **Delivery:** slices #322, #334, #324, #323, #325, #326. Rollback point: the tag `pre-orb-redesign`.

## Direction contract

THESIS: Yearnly as a social feed. You land on a scrolling column of people's asks, each a white card; you open one into its own page, and Back puts you exactly where you were. It refuses the one-card deck, the dashboard and the crowdfunding grid.
OWN-WORLD: Pure black ground. White cards with 30px corners, 8px from the edges and 6px apart, with no shadows. Floating Nav Gray circles. Yearnly green (#3a7558) only for the one filled action, the current circle, selected states and meters. The platform sans for bold titles and @names, with tiny uppercase bylines. Lucide icons in 44 to 48px circles. League Gothic only in the wordmark.
STORY: The donor scrolls asks, opens one, sees its photos, progress and follow-through, then chips in or comes back. The bell holds whatever needs them.
FIRST VIEWPORT: The phone feed. A large "For you ▾" title at the top left; the bell and your circle at the top right. Then the first card: rounded-square avatar (the reference's), @name with its one-line byline, title, a three-line story, the cover photo with 16px corners, raised of goal with a meter, and a foot row with a green Chip in pill, a chat circle and "…". The top of the next card peeks in below. Floating circles at the bottom left (Feed, Discover, Leaders), "+" at the bottom right. On desktop, the same column is centred and the circles become a dock on the left.
FORM: The Orb system with Yearnly's brand, pinned by the owner (#320). A surface roll was made for the record only (seed:88d2866891b8aa92); the owner's pinned direction overrides it, and nothing is built to its structures. Signature move: the tapped card grows into its post, and Back shrinks it home to the same scroll position.
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
