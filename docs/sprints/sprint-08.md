# Sprint 8: Share and photos

**Dates:** 2026-11-19 → 2026-11-25 · **Goal:** people can share an ask, a results update can show a photo, and photos load from our own domain ([backlog](../backlog/product-backlog.md))

## Committed
| Story | Issue | Lane | Points | Status |
|---|---|---|---|---|
| PB-48 Photos on our own domain | #289 | main + owner | 1 | Steps in README; waiting on the owner |
| PB-44 Share an ask | #288 | main → ui | 2 | Removed for now by the owner (#298) |
| PB-20 Photo on a results update | #69 | main → ui | 2 | Done (#293) |
| PB-52 Push notifications in the iOS app (from Sprint 7) | #261 | release | 8 | In review; the owner adds the APNs key after merge |
| Bubble tails flicker (from Sprint 6) | #225 | ui | — | Waiting on the owner's phone recheck |
| Post sheet: full-screen photo, emoji pills, round Chip in (owner's ask) | #295 | ui | — | Done (#296) |
| Log in title flickers, space above it | #297 | ui | — | Done (#300) |
| Chip in and Chat as a sheet over the post (owner's ask) | #302 | ui | — | In review |
| Impeccable audit fixes (owner's ask) | #304–#310 | ui | — | Done |
| Log in gap, story nav, test photos (owner's ask) | #312 | ui | — | In review |
| Post photo strip and press feedback (owner's ask) | #314 | ui | — | Done (#315) |
| Reseed live test posts from Actions (owner's ask) | #316 | ui | — | Done (#317) |
| Post photos back down the page (owner's ask) | #318 | ui | — | Done (#319) |
| Redesign in Orb's design language (owner's ask, epic; rebuild per #320, 2026-12-05) | #320 | main + ui | — | Rebuild in progress |
| Redesign 1: foundation and shell | #321 | ui | — | Done (#333) |
| Rebuild 1: shell, feed, post, viewer, Chip in, Chat | #322 | main + ui | — | Done (#335), merged at the owner's ask before the phone check |
| Rebuild 2: Activity (bell) and Discover with search | #334 | main + ui | — | Merged at the owner's ask; code review, design review, and phone check owed |
| Rebuild 3: profile, Settings, Leaders, reports, block, gift answer | #324 | main + ui | — | Built on `feat/324-profile-settings`; PR, review and phone check owed |
| Rebuild 4: composer, edit, results update | #323 | main + ui | — | To do |
| Rebuild 5: logged-out feed, sign up, log in, stories | #325 | main + ui | — | To do |
| Rebuild 6: admin, legal, errors, offline, finish review | #326 | ui | — | To do |
| Smoother navigation, Instagram-style (owner's ask, epic) | #409 | main + ui | — | In progress |
| Nav 1: sections answer at once | #410 | ui | — | In review |
| Nav 2: detail screens push and pop, clean swipe back | #411 | ui | — | To do |
| Nav 3: pull to refresh | #412 | ui | — | To do |
| Nav 4: reactions in place | #413 | main + ui | — | To do |

**Total:** 5 points, plus 8 carried (Sprint 7: 21 of 16).

## Needs the owner
- **#289:** connect the photo domain in Cloudflare (main writes the steps).
- **#261:** the push key from the Apple Developer account. **#225:** recheck on the phone.
- **Next sprint's picks:** PB-13 hosting, PB-39 lawyer, #34, #36, #98, #124–#127, #146.

## Daily log
- 2026-11-19: Owner picked PB-44, PB-20, and PB-48. Opened #288 and #289, carried #261 and #225. Blocked: none.
- 2026-11-19 (main): #289: Cloudflare steps for photos.yearnly.app in the README; no code change (CSP follows R2_PUBLIC_URL). Next: #288 Share. Blocked: owner does the steps.
- 2026-11-19 (main): #288: Share on the rail and post page (share sheet, else copy link; bare post URL). Next: ui, then #69. Blocked: none.
- 2026-11-19 (ui): #288 look on #292: Share is the last rail glyph (Back gutter on desktop) and a pill left of × on the post; falls back to copying in the iOS shell. Blocked: none.
- 2026-11-19 (main): #69: optional photo on a results update (same checks as post photos, never a receipt). Next: ui; #261 waits on the APNs key. Blocked: none.
- 2026-11-19 (ui): #69 look on #293: update photo is one box from the new-post grid; a posted one fills the panel width (no sideways scroll). Blocked: none.
- 2026-11-19: #69 merged (#293). 4 of 5 points done; #289 waits on the owner's Cloudflare steps, #261 on the APNs key, #225 on the recheck. Blocked: owner.
- 2026-11-19: #295: post sheet photo fills the first screen, facts and poster stats are emoji pills, Chip in is a round gift button that stays put. Blocked: none.
- 2026-11-19: #295 owner follow-up: Chip in is its own page; a chat disc beside it opens a labeled mock chat. Both discs stay put. Blocked: none.
- 2026-11-20 (main): #298: reverted #292, so Share is gone from the rail and post page (owner: not for now). Next: merge #296/#297. Blocked: none.
- 2026-11-20 (ui): #297: League Gothic loads with font-display block (no fallback flash); on a phone Log in's title holds the bubble top (owner's pick). Blocked: none.
- 2026-11-20: #296, #299, and #300 merged. All owner fixes are in; left: #289 Cloudflare steps, #261 APNs key, #225 recheck. Blocked: owner.
- 2026-11-20 (ui): #302: Chip in and Chat slide up over the post; pull down or × goes back to the post. Next: owner's phone check. Blocked: none.
- 2026-11-21 (ui): #304–#310: audit fixes in one PR (contrast, edge stroke, disc band, panel fade, taps, status bar, cleanup). Detector 0 anti-patterns. Blocked: owner checks the iPhone status bar.
- 2026-11-22 (ui): #312: Log in form under its title, story Back/Next bottom right, up to 5 CC0 photos per test post. Next: owner reseeds demo on Render. Blocked: none.
- 2026-12-05 (ui): #314: post photos in one swipeable strip (dots, arrows, ← →), press feedback, reduced motion. Show less kept (ADR 0018). Next: owner's phone check. Blocked: none.
- 2026-12-05 (ui): #316: Demo data workflow reseeds live test posts with photos (no Render shell). Repo secrets added; Daily jobs had been skipping without them. Blocked: none.
- 2026-12-05 (ui): #318: owner wants the Bumble-style photos back; strip removed, cover on top, photos 2–5 down the page. Press feedback stays. Blocked: none.
- 2026-12-05 (ui): #321: redesign phase 1 (tokens, system font, black shell with circle nav, theme colors). e2e 0 findings. Next: #322 feed and post sheet. Blocked: owner phone check, TestFlight run.
- 2026-12-05: Owner rejected phase 1 as a reskin; rebuild decided on #320 (feed-first, bell, Discover search). #322: scrolling feed, post page, viewer, ADR 0021. Next: #334. Blocked: none.
- 2026-12-05 (later): #334: Activity under a bell (to confirm, updates owed, gift news, your gifts) and Discover with search; gifts leave the profile. #322: Show less gets a 204 from the server, not a redirect (e2e request check). The owner asked to merge slices 1 and 2 to carry on from another device; the handoff is on #320. Next: #334's code review, design review, and phone check, then #324. Blocked: none.
- 2026-12-05 (evening): #324: Orb profile, Settings as grouped rows, Leaders with segmented controls and a pinned rank, Report and gift answer as detail screens. Next: PR, review. Blocked: none.
- 2026-12-06 (release): #340: DB pool checks connections (pre-ping, recycle) so the first request after Neon idles doesn't 500. Next: error-report trimming. Blocked: none.
- 2026-12-06 (release): #342: error reports drop frame variables and breadcrumbs; link tokens cut from log lines too. Next: amount input limits. Blocked: none.
- 2026-12-06 (release): #343: amount inputs capped at 9 digits before parsing; odd tip choices get the tip message, not a 500. Next: signed-in page caching. Blocked: none.
- 2026-12-06 (release): #344: signed-in responses send Cache-Control: no-store unless they set their own. Next: reset email cap. Blocked: none.
- 2026-12-06 (release): #345: reset emails capped at 3 per account an hour from any network; same reply past the cap. Next: gift-claim cap. Blocked: none.
- 2026-12-06 (release): #346: 20 app-gift claims per giver per 24 hours (owner's pick); card gifts exempt. Next: word filter + reserved names. Blocked: none.
- 2026-12-06 (release): #355: objectionable-word filter (posts held; updates, bios, names refused), staff-like usernames refused. List awaits owner review. Next: payouts off in apps.
- 2026-12-06 (release): #358: Stripe payout setup hidden in the apps (owner's pick), ADR 0022 amended. Next: demo-clear and deletion fixes.
- 2026-12-06 (release): #360: demo clear removes blocks on demo accounts; deletion drops the admin flag. Next: hardening batch (S15). Blocked: none.
- 2026-12-06 (release): #362: input hardening (feed id bounds, report page follows blocks, Back stays on site, signup email cap 240, ASCII digits). Next: route guard tests. Blocked: none.
- 2026-12-06 (release): #367: photos cached a day at most, so removed ones stop showing; cache-rule step added to #289. Next: legal copy, store packs. Blocked: none.
- 2026-12-06 (release): #364: route guard tests from the URL map (logged out, non-admin, not the poster); six guard mutations all caught. Next: workflow hygiene. Blocked: none.
- 2026-12-06 (release): #366: CI hygiene (environments, key scope, persist-credentials, Xcode 26.6 pin, .gitignore); zizmor clean. Next: launch-readiness report. Blocked: owner environment setup.
- 2026-12-06 (release): #373: iOS build check on mobile PRs (unsigned archive; SDK, debug flag, privacy manifest). Next: age check. Blocked: none.
- 2026-12-06 (release): #380: iOS age check before the site loads (Declared Age Range, gate at 18), ADR 0024. Next: launch-readiness report. Blocked: device test (owner).
- 2026-12-06 (release): #369: /support explains deleting an account, with an email route; admin delete-account command. Next: Terms and Privacy copy. Blocked: none.
- 2026-12-06 (release): #371: Terms drop the card-gift fee line; Privacy names processors, cookies, retention, deletion. Next: store packs. Blocked: legal sign-off (PB-39).
- 2026-12-06 (release): #377: no Chat button on feed cards or profiles in the apps; the chat route 404s there. Next: #375 review fixes. Blocked: none.
- 2026-12-06 (release): #372: App Store pack updated (privacy, age rating, review notes); new Google Play pack. Next: iOS age check. Blocked: owner console steps.
- 2026-12-06 (release): #347: Android shell (app.yearnly.android), ADR 0023, CI build check on mobile/ PRs; draft PR open. Next: owner review, device test, signing story. Blocked: none.
- 2026-12-06 (release): #384: Android age check (Play Age Signals) before the site loads, unit-tested on Google's fake; stacked on #352, after #381. Next: review, #385. Blocked: none.
- 2026-12-06 (release): #385: Android release workflow (build via android.yml, sign-bundle.sh in app-store, artifact only), stacked on #386. Next: review. Blocked: owner's upload key.
- 2026-12-06 (release): #382: launch-readiness report (merge order, findings, checks, store rules, owner list); release role in AGENTS.md. Next: Android age check. Blocked: none.
- 2026-12-06 (release): #388: one PR (#389) merges all 23 release PRs in order, conflicts resolved, full suite green. Next: CI, then the owner merges with a merge commit. Blocked: none.
- 2026-12-08 (release): #392: #389 merged and deployed; Privacy Policy drops Sentry (no DSN set); owner checks recorded (no fee; S1 needs no fix). Next: owner GitHub and email steps. Blocked: none.
- 2026-12-08 (release): #394: tar 8 override in mobile/ clears 18 Dependabot alerts (dev-only CLI); templates unpack byte for byte the same. Next: Daily jobs check at 15:00 UTC. Blocked: none.
- 2026-12-09 (release): #396: App Store screenshots taken with the app user agent (no Chat button), regenerated in the Orb look. Next: App Store Connect setup. Blocked: none.
- 2026-12-10 (release): #261: iOS push straight to APNs (gift, waiting gifts, update due), asked after a gift or post, off switch in Settings. Next: owner APNs key + secrets. Blocked: none.
- 2026-12-10 (release): #399: owner's new logo on iOS, Android, web icons, and store art. Next: ships in 1.0.1 with push. Blocked: none.
- 2026-12-11 (release): #401: iOS MARKETING_VERSION 1.0.1; the 1.0 train closed after approval and failed the TestFlight upload. Next: rerun TestFlight, submit 1.0.1. Blocked: none.
- 2026-12-12 (release): #403: story only logged out; Log in button; Chip in and handles need a login, browsing stays open. Next: 1.0.1 store draft. Blocked: owner's TestFlight approval.
- 2026-12-12 (release): #405: Log out in the app now deletes the 90-day login cookie (owner's TestFlight find). Next: owner rechecks; 1.0.1 is in review. Blocked: none.
- 2027-01-01 (ui): #410: tapped section turns current at once, pill slides before the page comes, slow pages show on the circle. Next: #411 push and pop. Blocked: none.
