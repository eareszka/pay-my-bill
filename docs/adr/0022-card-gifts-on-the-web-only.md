# ADR 0022: Card gifts on the web only, and the app stays logged in

**Status:** Proposed (the owner approved the plan; the issue number is still to come) · **Date:** 2026-11-27 · **Amends:** ADR 0014 and ADR 0019

## Context
App Store Guideline 3.2.1(vii) lets people give each other money outside in-app purchase only when all of it reaches the receiver. Stripe's card fee comes out of a card gift (ADR 0016), so the receiver gets less than the giver paid. `docs/app-store/README.md` lists this as an open blocker. Link-out gifts (ADR 0002) carry no fee.

The shell's web view also drops session cookies when the app is closed, so people had to log in on every launch.

## Decision
- **No card gifts inside the app.** When the user agent carries `YearnlyApp`, the Chip in page offers only Cash App, Venmo, and PayPal, and `POST /posts/<id>/card` answers 404 (`stripe_pay.card_gifts_on`). Card gifts are unchanged on the web.
- **Payout setup is web-only too** (amended 2026-12-06, #358, owner's decision). In the app, Settings has no card-gifts section, the Stripe Connect routes answer 404 (`stripe_pay.card_gifts_on`), and Settings doesn't ask Stripe about a pending account. Onboarding left the app for the browser and came back there, and it only served card gifts, which the app doesn't offer. Keeping it out leaves link-out gifts as the app's only money feature (guidelines 3.2.1(vii) and 5.1.1(ix)).
- **The app remembers a login for 90 days.** Sign-up and Log in pass `remember=True` to Flask-Login only inside the shell. The cookie is `Secure`, `HttpOnly`, and `SameSite=Lax`. The web keeps its browser-session login.
- **The chat preview is hidden in the app** until real chat ships (#124 to #127). Stores reject unfinished features.

## Consequences
- A post whose only way to get paid is card payouts can't be chipped in to from the app.
- Someone using only the app sets up payouts on the web. In the app, posting with no way to be paid asks for a Cash App, Venmo, or PayPal handle.
- The user agent only decides what to offer. Someone who fakes it gets fewer options, not more.
- A lost phone stays logged in for up to 90 days. Logging out, or deleting the account, clears the cookie on that device.
- Card gifts can return to the app later if the giver covers the fee, so the receiver gets the full gift. That needs its own ADR.
