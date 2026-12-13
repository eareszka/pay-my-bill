---
version: 1
slug: "app-templates-home-html"
primary_target: "app/templates/home.html"
related_targets: ["app/templates/how/story.html","app/routes/main.py","app/static/css/app.css","app/static/js/how.js"]
---

## Scope

The logged-out home page at `/` and the two how-it-works stories at `/how/help` and `/how/ask` (#120), logged out only: logged in, every one of them goes to the feed (owner, 2026-12-12, #403). Visitor mode: Persuade. Logged-in users and old `/?n=` or `/?kind=` links go to the feed at `/feed`. Inherits the app world of the base brief (owner, 2026-12-05, epic #320).

## Audience and job

- New visitors on a phone, arriving from a shared post link or word of mouth, deciding whether this is real and safe.
- Two kinds of visitor (owner, 2026-11-11): people who want to help, and people who need a hand.
- The action: create an account or log in, as two buttons side by side (#403). "Just look around" on the home page opens the feed: anyone can browse, and contributing takes a login. Each story ends on Sign up or the other story. Logged out, these pages show nothing but the way in: no nav and no footer (#196).
- Proof: the real app pieces, each labeled Example. No invented stats, testimonials or counts (PRODUCT.md, Evidence on Hand).

## Constraints

- Owner, 2026-12-05 (#320): Orb's welcome and onboarding structure with Yearnly's brand. No dotted grid, no dot-matrix type, no Orb logo.
- Every step is its own server-rendered URL, so Back, history, links and JavaScript-off all work. Motion is cross-document View Transitions under `prefers-reduced-motion: no-preference`, transform and opacity only.
- The doors keep their real photos, in full color as inset media (only verified, unbanned, never-reported accounts; six or none). The steps show the app's own cards instead of a photo band (2026-12-05).
- "Gift" and "chip in", never "donation", "donor" or "charity". Works at 360px with no sideways scroll, and each page fits one phone screen.

## Direction contract

THESIS: The welcome is a dark stage with one bright choice: which one is you. Two white cards, help or ask, and the way in at the foot, the way a modern app greets you before onboarding. It refuses the long landing page of hero, icon cards and testimonials.
OWN-WORLD: The app's world (black ground, white cards, platform sans, the Yearnly green accent) with the League Gothic "Yearnly" wordmark, white, as the brand voice. Door photos sit inside the cards as inset media with 16px corners. The stories show the real app pieces as white cards labeled Example. No grid, no dot-matrix, no glow, no gradients beyond a photo's fade into its card.
STORY: Helping: pick one person, pay them in your own app (the money never touches Yearnly), they confirm it came through, you get credit and a thank-you. Asking: ask for up to $1,000, people chip in through your app and you confirm, then say how it went. Each ends on Sign up, or the other story.
FIRST VIEWPORT: Home: the wordmark at top center; two white door cards sharing the height, each with its photo mosaic as inset media, a bold sans line ("I want to help", "I need a hand") and a light "See how it works" pill; at the foot a green Sign up pill and a dark Log in pill side by side, then a quiet "Just look around" link. Story step: step bars, the large bold step line, one Example card, Back as a gray circle, "n of N", Next as a green circle, and the other story as a dark pill; Sign up and Log in stay at the foot.
FORM: Orb welcome and onboarding with Yearnly's brand, pinned by the owner in place of a roll (#320, answer 2: "Orb system, Yearnly brand"), so no concept-seed ran. seed: none (unavailable). Signature move kept from #203 and #217: the doors rise and fade in on arrival, and each step cuts in from the side you're heading to.
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
