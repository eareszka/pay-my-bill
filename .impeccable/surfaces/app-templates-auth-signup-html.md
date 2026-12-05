---
version: 1
slug: "app-templates-auth-signup-html"
primary_target: "app/templates/auth/signup.html"
related_targets: ["app/templates/auth/login.html","app/routes/auth.py","app/static/css/app.css"]
---

## Scope

The sign-up page at `/signup` and the log-in page at `/login`; the reset and verify pages share the treatment. Visitor mode: Operate inside the front door. Inherits the home brief and the base brief's world (owner, 2026-12-05, #320).

## Constraints

- The forms, validation, CSRF, the sign-up rate limit, the 18+ attestation and the Terms and Privacy links are unchanged (`app/routes/auth.py`).
- Arrivals from a story (`?from=help|ask`) get a strip sticky at the foot linking back to that story's last step. Any other `from` is ignored.
- No nav and no footer while logged out (#208, #211).

## Direction contract

THESIS: Signing up is the last step of the welcome: the same dark stage, and the form as one white card.
OWN-WORLD: Black ground; "Join in" and "Log in" as large bold sans titles in white; the form in a white card with 30px corners; inputs on a light-gray fill with 14px corners; the green Sign up or Log in pill; legal links in the card; from a story, a dark pill strip "Back to how helping works" or "Back to how asking works" at the foot.
STORY: The visitor who chose a story finishes it by joining: name, email, password, the 18+ promise, and they're in; a returning visitor logs in and lands on the feed.
FIRST VIEWPORT: The title at the top, one sentence, the form card with its green pill, "Already have an account?" with Log in, and from a story the dark back strip sticky at the foot. On a phone the card sits low, in thumb reach.
FORM: Orb onboarding with Yearnly's brand, pinned by the owner in place of a roll (#320, answer 2: "Orb system, Yearnly brand"), so no concept-seed ran. seed: none (unavailable). The card rises 24px and fades in when it arrives from a story.
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
