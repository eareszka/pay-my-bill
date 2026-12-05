---
version: 1
slug: "app-templates-posts-new-html"
primary_target: "app/templates/posts/new.html"
related_targets: ["app/templates/posts/edit.html","app/static/js/steps.js","app/static/css/app.css"]
---

## Scope

The new-post page at `/posts/new` (#275), asked one question per screen; `edit.html` shares its fields. Visitor mode: Operate. Inherits the base brief's world (owner, 2026-12-05, #320).

## Constraints

- Steps: need or want, category, title, story, goal, photos (1 required, up to 5; #279), rules (first post only). The last step's → is the Post button.
- `steps.js` shows one `[data-step]` at a time, sets `form[data-steps=on]`, moves the progress bar, and auto-advances after a single-choice pick (250 ms). A server error opens on the first step with an `.error`. Without JavaScript the page is one long form. Keep all of that.
- The form, validation, CSRF, moderation and the open-post limit are unchanged.
- Owner (#275): onboarding pacing like Hinge or Bumble, with the → in thumb reach at the bottom right and ← and Skip at the bottom left.

## Direction contract

THESIS: Asking feels like composing a post: one question at a time on a black screen, and the answer goes into a white card.
OWN-WORLD: The app's world. The question as a large bold sans title in white with a muted one-line hint; Need and Want as white rows with a round check on the right that fills green; categories as dark pills that turn green when picked; text answers in a white card; photo boxes as dark 4:5 tiles with a "+" circle and a Cover tag; a thin green progress bar.
STORY: The poster answers one plain question at a time (need or want, what it's for, a title, the story, the goal, the photos) and posts, knowing exactly how far along they are.
FIRST VIEWPORT: The progress bar at the top, the question and hint, the answer area, and the foot: a gray ← circle and Skip at the left, a green → circle at the right, and on the last step a green Post pill in its place. On a phone the steps fill the screen between the bars and nothing scrolls.
FORM: Orb composer with Yearnly's brand, pinned by the owner in place of a roll (#320, answer 2: "Orb system, Yearnly brand"), so no concept-seed ran. seed: none (unavailable). Each step slides 32px in from the side you're heading to; reduced motion cuts.
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
