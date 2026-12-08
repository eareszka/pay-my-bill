# Launch readiness

**As of:** 2026-12-08 · **By:** the release role (security review and release engineering) · **Issues:** #382, updated in #392

The owner's goals: launch yearnly.app, submit the iOS app to the App Store, and publish an Android app on Google Play once the evidence supports it. This page says where each stands, what was checked and how, and what's left. Merging to `main` deploys to Render, so merging is deploying, and the owner merges the release PRs.

The repo is public, so findings that are still open or accepted get only an ID and a status here. The owner has the details in the release plan.

## Where things stand
- **Website:** live with every release fix (#389, deployed 2026-12-08), and nothing P0 is open. The error on the first request after the site idles (W1) is gone. Before announcing the site, the owner's steps 3 to 7 below remain: GitHub settings, email and DNS, hosting, clearing the demo data, and the legal sign-off.
- **iOS:** not ready to submit. It needs:
  - a TestFlight build with the age check, tested on a phone;
  - the legal review, the reviewer account, and the App Store Connect settings (`docs/app-store/README.md`).

  The biggest risk is Guideline 4.2, since the app shows the website. Push notifications (#261) are the fallback.
- **Android:** the shell (#352), the age check (#386), and the signed release bundle (#387) are merged, and their CI checks pass. Still to come: the owner's account checks, the upload key, and a closed test of 14 days with 12 testers (`docs/play-store/README.md`, added by #376).

## How the release PRs landed
All 23 release PRs landed together in **#389**, merged with a merge commit on 2026-12-08 and deployed once. GitHub marked each included PR merged and closed its issue. #389 merged each PR's head in the order below, with the conflicts between them resolved, and CI ran on the whole set.

The order inside #389, and why:
1. **#341** first: it fixes the live error on the first request after the site idles.
2. **Server fixes:** #348, #349, #350, #353, #354, #357, #359, #361, #363, #370.
3. **#365** after those, so its walk of every route covers the routes they add.
4. **#368**. After the merge, give the `production` and `app-store` environments their rules and move the secrets into them (checklist step 3).
5. **#374**, then **#381**, which is stacked on #374.
6. **#375**, then **#379**, which links to #375's section and needs #348's error-report change.
7. **#378** and **#376**.
8. **#352**, the Android shell, then **#386**, the Android age check (it needs ADR 0024 from #381), then **#387**, the signed release bundle.
9. **#383**, this report.

## Findings
Everything marked Live shipped in #389 on 2026-12-08.

| ID | What | Severity | Status | Where |
|---|---|---|---|---|
| W1 | Database connections after the site idles | High | Live; passed its recheck after the deploy | #341 |
| S8 | What error reports and logs may contain | Medium | Live | #348 |
| S13 | Bounds on amount inputs | Medium | Live | #349 |
| S14 | Signed-in pages kept by the browser | Low to medium | Live | #350 |
| S2 | Password-reset email volume | Medium | Live | #353 |
| S3 | Gift-claim volume, capped at 20 a day | Medium | Live | #354 |
| R4 | A filter for objectionable material (Guideline 1.2) and reserved usernames | Release | Live | #357 |
| S15 | Input hardening on feed links, reports, Back, and sign-up email | Low | Live; whether the person who blocked can still report the post is the owner's call (#390) | #363 |
| W2, S6 | Clearing demo data; deleted admins | Medium | Live; clearing the demo data is the owner's | #361 |
| S4 | Photo cache lifetime | Medium | Live; the photo domain's cache rule is the owner's (#289) | #370 |
| S5, S9, S12 | CI secrets, environments, ignore rules | Medium | Live; the environments are the owner's | #368 |
| S1 | A configuration check | Medium | No fix needed: the owner's check on 2026-12-08 showed the site sees each visitor's own address | none |
| S10, S11 | Email settings | Low | The owner's (Brevo and DNS) | none |
| R1 | Repository security settings | Release | The owner's (GitHub settings) | none |
| W5a | Deleting an account without logging in | Medium | Live | #375 |
| W5b | Terms and Privacy match the app | Medium | Live; the legal review is the owner's | #379, #392 |
| R5 | Store privacy answers match what the app collects | Release | Ready; no diagnostics, since error reports are off | #376, #392 |
| R8 | Chat buttons in the apps | Release | Live | #378 |
| R7 | Capacitor's privacy manifest reaches the iOS app | Release | Verified in CI | #374 |
| G1 | Route guards: every route's login, owner, and admin check is tested | Test | Live | #365 |
| R3 | Guideline 4.2 (minimum functionality) | High risk | Accepted; push (#261) is the fallback | none |
| R6 | Guidelines 3.2.1(vii) and 5.1.1(ix) | Risk | Explained in the review notes; an LLC developer account is the fallback | #376 |
| W3 | Photos on the R2 development URL | Medium | #289 (main lane) | none |
| W4 | Hosting plan and backups | Medium | The owner's | none |
| S7, S16 | Accepted risks | Low | Accepted, with reasons in the release plan | none |

**Owner decisions (2026-12-06):** build the Android shell now (#352); submit iOS once these clear, with push as the 4.2 fallback; passive checks of the live site only; the word filter and the gift-claim cap (#357, #354); native age checks in both apps (#381 for iOS, with ADR 0024); payout setup on the web only (#359).

## What was checked, and how
Everything below ran locally (Windows 11, Python 3.12.10, Node 24) or in GitHub Actions, on test data. Nothing targeted production except the passive checks listed.

| Check | Command | Result |
|---|---|---|
| Lint and format | `ruff check .`, `ruff format --check .` | Clean on every release branch |
| Types | `mypy` (strict) | Clean on every release branch |
| Tests | `pytest` (coverage gate 80%) | Each PR shows its own run. For example, #375: 1138 passed at 99.94% coverage, and #379: 1135 passed at 99.94% |
| Browser tests | `pytest -m e2e --no-cov` (phone and desktop) | 48 passed on `main`. A Show less flake is #351 |
| Route guards | `tests/integration/test_route_guards.py` (#365) | Every POST route is sorted into public, own-account, owner-only, or admin, each tested with fixtures |
| Python advisories | `pip-audit` on the environment and on `requirements.lock` | No known vulnerabilities |
| Python static analysis | `bandit -r app -ll` | One medium (a fixed HTTPS address for the email API, not user input) and six low, all reviewed |
| Workflow analysis | `zizmor --offline .github/workflows` | Four medium on `main`, none after #368 (zizmor's default persona) |
| npm advisories | `npm audit` in `mobile/`, dev dependencies included | 0. The Capacitor CLI's `tar` 7 had advisories, never in what ships; an override moves it to 8 (#394) |
| iOS build | `.github/workflows/ios.yml` (#374) | Unsigned Release archive on Xcode 26.6 with the iOS 26.5 SDK. Checks the bundle ID, the debug flag, export compliance, and Capacitor's privacy manifest |
| Android build | `.github/workflows/android.yml` (#352) | Lint, debug APK, unsigned AAB. Target API 36, and no native libraries. #386 adds the age check's unit tests and checks the launcher and that `MainActivity` isn't exported. #387 signs the bundle with a throwaway key |
| Every release PR | GitHub Actions | All green. #389, which combined them, passed `checks`, Android, and iOS before and after its review fixes, and 52 browser tests passed on it locally. After the merge, the full suite is 1335 tests at 99.94% coverage (#392) |

**Live checks of yearnly.app** (GET, HEAD, and DNS only, logged out, 2026-12-06):
- HTTPS with HSTS. The certificate (Google Trust Services) is valid until February 12, 2027.
- `http://` and `www.` redirect to `https://yearnly.app`.
- Cookies are `Secure`, `HttpOnly`, and `SameSite=Lax`. The content security policy allows scripts from the site only.
- SPF, both Brevo DKIM keys, and a DMARC record are published (S11 is about the DMARC policy).
- The first request after the site had idled returned an error, and the next nine didn't (W1, fixed by #341).

**After #389 deployed** (same rules, 2026-12-08):
- Render's deploy of the merge commit succeeded at 05:41 UTC. `/`, `/privacy`, `/support`, and `/health` returned 200, with HSTS, the content security policy, `X-Frame-Options: DENY`, `nosniff`, and `Referrer-Policy: same-origin`.
- W1: after 8 minutes with no requests from us, the first `GET /` returned 200 in 1.2 seconds, and the next in 0.4 seconds. One passing check can't rule out errors for other visitors, and the first error's trace was never read (error reports are off), so its cause is inferred from the timing. Render's logs would show any repeat.

## Not verified yet
| Item | Evidence still needed | Who |
|---|---|---|
| W1's cause | The first error's trace in Render's logs (2026-12-06), if Render still has them. Optional, since the recheck after #341 passed | Owner |
| The iOS age check | TestFlight on a phone, with Apple Accounts the law does and doesn't cover | Owner |
| The Declared Age Range capability | Whether automatic signing adds it; if not, the developer portal | Owner |
| The Android shell on devices | The device list in #352, through Play's internal testing | Owner |
| The Android age check | Play's internal testing with a covered account, and with one it doesn't cover (#386) | Owner |
| Photo caching at the edge | The cache rule on the photo domain (#289) | Owner |
| Backups | One test restore in Neon | Owner |
| Email | The Brevo and DNS changes in the release plan (S10, S11) | Owner |
| The legal text | Sign-off on the Terms and Privacy Policy, and on the age-law reading in ADR 0024 (#381) | Owner |

## Store requirements (official sources, read 2026-12-06)
**Apple**
| Requirement | Where Yearnly is |
|---|---|
| Built with Xcode 26 and the iOS 26 SDK (since April 28, 2026) | Yes: Xcode 26.6, SDK 26.5 (#374). The iOS 27 SDK and Capacitor 9 are needed by spring 2027 |
| 4.2 and 4.2.2: minimum functionality, no web clippings | The main risk. Native Back, offline page, age check; push (#261) is the fallback |
| 2.5.19: no hidden features switched on later | Every later submission lists what the site added since the last one |
| 3.2.1(vii): gifts reach the receiver in full | No card gifts, tip, or payout setup in the app (ADR 0022, #359) |
| 3.1.1: tips to the developer need in-app purchase | The tip is on the website only |
| 1.2: filter, report, block, contact | The word filter (#357), reports, blocking, and the support page |
| 5.1.1(v): delete the account in the app | Settings → Delete account; the web route for people who can't log in (#375) |
| 2.1: a demo account for review | The owner creates it on production |
| Privacy manifest for listed SDKs (Capacitor) | Present in the build (#374) |
| App Privacy: what the site collects counts | The pack's answers (#376) |
| Age rating: the new questions, due January 12, 2027 | Answers in the pack: 18+, no chat (#378), no location sharing |
| Age assurance where state law requires it | The Declared Age Range check (#381, ADR 0024) |

Sources: developer.apple.com/app-store/review/guidelines, /news/upcoming-requirements, /app-store/app-privacy-details, /support/third-party-SDK-requirements, /support/age-assurance, and /documentation/declaredagerange.

**Google Play**
| Requirement | Where Yearnly is |
|---|---|
| Target API 36 for new apps (since August 31, 2026) | Yes (#352) |
| App bundle with Play App Signing | The Android release workflow signs it with the upload key, and Play keeps the app key (#387) |
| 16 KB memory pages (updates from February 1, 2027) | No native libraries, so nothing to align |
| New personal accounts: 12 testers for 14 days before production | The owner's closed test |
| Data safety: what the web view collects counts; service providers are "collected", not "shared" | The pack's answers (#376) |
| A web link to delete an account | https://yearnly.app/support#delete-account (#375) |
| User-generated content: terms, reporting, blocking, moderation | Yes |
| No Play Billing for payments between people; developer tips stay off | The tip and card gifts are on the website only |
| Financial features and Health declarations, required for every app | Answers in the pack |
| Target audience 18 and over; content rating | Answers in the pack |
| Age signals where state law requires them | The Play Age Signals check (#386, ADR 0024) |

Sources: developer.android.com/google/play/requirements/target-sdk and Play Console Help answers 14151465, 13327111, 10144311, 9876937, 9858738, 13849271, 9888379, 14115180, 9867159, and 10787469.

## Owner checklist
1. **Read-only checks:** done on 2026-12-08, except W1's trace. `PLATFORM_FEE_RATE` and `SENTRY_DSN` are both unset, and the S1 check needed no fix. W1's trace is optional now (Not verified yet).
2. **Merge #389:** done on 2026-12-08.
3. **GitHub, now that #368 is live:** give the `production` and `app-store` environments their rules (main only, with `app-store` needing your approval), move the secrets into them, and change the repository security settings listed in the release plan.
4. **Email and DNS:** the Brevo and DNS changes in the release plan.
5. **Hosting:** Render's Starter plan; one Neon test restore; the photo domain and its cache rule (#289).
6. **Data:** now that #361 is live, clear the demo data (Actions → Demo data → clear), and never reseed. Create the reviewer account on production; its password goes only into App Store Connect and Play Console.
7. **Legal:** sign off the Terms and Privacy Policy (PB-39), or decide to launch with the draft line. Sign off ADR 0024's reading (#381) too, including its trade-off: the apps open when the store can't say whether the law applies.
8. **Apple:** run iOS TestFlight and test the age check on a phone. In App Store Connect, set App Privacy, the age rating, US-only availability, and non-trader DSA status, add the review notes, then submit.
9. **Google:** check the account type; make and back up the upload key and add it to the `app-store` secrets (`mobile/README.md`, #387); create the app; run **Android release** and upload its bundle; save the upload certificate's SHA-256 as the `app-store` variable `ANDROID_UPLOAD_CERT_SHA256`, so later runs refuse any other key; run the closed test; fill in every declaration; then apply for production.

## Follow-ups (not blocking launch)
- Capacitor 9 and Xcode 27 before Apple's April 2027 SDK requirement.
- Google's April 2027 sign-in restore rule.
- Scaling work on the busiest pages as traffic grows (in the release plan).
- Push notifications (#261).
- Card gifts in the Android app would need their own ADR.
