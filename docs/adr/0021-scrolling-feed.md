# ADR 0021: The feed is a scrolling list of posts

**Status:** Accepted · **Date:** 2026-12-05 · **Amends:** ADR 0013, ADR 0018 · **Builds on:** ADR 0003

## Context
The owner rebuilt Yearnly's experience around Orb Social's product model (epic #320, decisions of 2026-12-05). In that model you land on a feed, scroll through posts as cards, open one into its own page, and come back to the same spot. ADR 0013 described the feed as "one large ticket at a time", with Back and Next moving through a stack addressed by position (`?n=`). Those positions repeat or skip posts when the stack changes underneath you (PB-24, #87).

## Decision
- **The feed is a scrolling list of post cards.** Each card opens its post on its own page, with a Back control that returns to the same card at the same scroll position.
- **ADR 0013's order stands.** The earned top spot is the first card of the list, worked out from current data when the feed's first page loads. Everything after it is newest first.
- **ADR 0018 stands, in list form.** Show less moves a category later in the viewer's feed. It never hides a post, and it never moves the first card.
- **Pages are cut by a cursor, not by a position.** A page ends at a cursor made of the post's show-less flag, `created_at` and id, and the next page starts after it. A post added while someone scrolls can't make another post repeat or vanish. The top card's id travels with each later page, so the top spot is worked out once per visit and isn't recomputed for every page.
- **The site is still server-rendered (ADR 0003).**
  - Later pages are HTML fragments that the same templates render, fetched from the same origin and added under the list.
  - Without JavaScript, a "More posts" link loads the next page as an ordinary page.
  - As pages load, the address becomes `/feed?through=<cursor>`, so a reload or a Back that skips the back/forward cache renders the same cards again.
  - Moving between pages uses cross-document view transitions where the browser has them, and plain page loads where it doesn't.

## Consequences
- Old `?n=` links still open the feed, but at the top.
- A shared feed address shows that sharer's cards in that sharer's order. The same was already true of `?n=` (ADR 0018).
- Posts deep in the feed are reachable by scrolling, though few people will scroll that far. Rotating older posts forward (PB-25, #88) is still a separate decision.
- The first page still loads every open post to rank the top spot (ADR 0013). Later pages don't.
