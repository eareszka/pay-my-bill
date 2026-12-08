# Google Play listing and review pack

Everything to enter in Play Console for Yearnly's first Android release, mirroring `docs/app-store/README.md`. The app is `app.yearnly.android`, a Capacitor shell around https://yearnly.app (ADR 0023). The package name is permanent once uploaded. Google's rules were read on 2026-12-06; the sources are at the end.

## Before publishing
1. **Merge the Android shell (#347).** It builds a debug APK and an unsigned AAB in CI. A signed release job follows in its own story.
2. **Check the developer account.** A personal account created after November 13, 2023 needs a closed test with at least 12 testers, opted in for 14 days in a row, before it can apply for production. Google also verifies identity and a device.
3. **Create the upload key**, back it up in two places, and put it in the `app-store` environment's secrets. Use Play App Signing, the default for new apps, so Google holds the app signing key and a lost upload key can be reset.
4. **The same release PRs as the App Store pack:**
   - the word filter (#355)
   - payout setup on the web only (#358)
   - the gift-claim cap (#346)
   - the Terms and Privacy fixes (#371)
   - deletion without logging in (#369), whose page is the deletion link below
   - no chat anywhere in the app (#377)
5. **Clear the demo data** once #360 is deployed, and create the reviewer account (App access, below).
6. **The two read-only checks in Render:** `PLATFORM_FEE_RATE` is unset or 0, and whether `SENTRY_DSN` is set, which changes the Data safety answers. Done on 2026-12-08: neither is set, so there's no fee, and the crash and diagnostics row stays out (#392).
7. **Test on phones** through internal testing first. The Android PR (#352) lists what only a device can show: back, offline, the keyboard, the photo picker, external links, staying logged in, and the icons.

## Store listing
| Field | Value |
|---|---|
| App name (30) | Yearnly |
| Short description (80) | Chip in on everyday asks from your own Cash App, Venmo, or PayPal. |
| Category | Lifestyle |
| Contact email | support@yearnly.app |
| Website | https://yearnly.app |
| Privacy policy | https://yearnly.app/privacy |

**Full description (4000):** the App Store description in `docs/app-store/README.md`, pasted as is.

**Graphics:**
- **App icon:** 512 × 512 PNG, scaled from `docs/brand/yearnly-icon-1024.png`. Play rounds the corners itself.
- **Feature graphic:** 1024 × 500. This is new artwork, so it goes to ui (Impeccable).
- **Phone screenshots:** 2 to 8 portrait images, 9:16, each side 320 to 3,840 px. Capture them from the internal test, or add an Android size to the e2e screenshot generator later.

## Data safety
The app shows yearnly.app, so the site's data counts. Google counts "user data collected from a webview which has been opened from your app, if your app is in control of the code/behavior". Its service providers count as collected, not shared: Render, Neon, Cloudflare, Brevo, Stripe, and GitHub (the Privacy Policy names them all). Sentry would join them only with `SENTRY_DSN` set. Nothing is shared with anyone else, and nothing is processed only ephemerally.

| Data type | Required or optional | Purposes | What it is |
|---|---|---|---|
| Personal info: Email address | Required | App functionality, Account management, Developer communications | Sign-up, verification, gift, and reminder emails |
| Personal info: Name | Optional | App functionality | The "Name on your app" when recording a gift. Only the recipient sees it |
| Personal info: User IDs | Required | App functionality, Account management | Username and account ID |
| Location: Approximate location | Optional | App functionality | The typed city and state. Google's definition includes "the city a user is in" |
| Financial info: User payment info | Optional | App functionality | Cash App, Venmo, and PayPal handles |
| Financial info: Purchase history | Optional | App functionality | Gift records: amount, payment app, and status |
| Photos and videos: Photos | Optional | App functionality | Post and results-update photos |
| App activity: Other user-generated content | Optional | App functionality | Posts, results updates, the bio, and reports |
| App activity: App interactions | Optional | App functionality, Personalization | Reactions, and the categories moved later with Show less |
| Device or other IDs | Required | Fraud prevention, security, and compliance | The IP address of each login, sign-up, and reset attempt, kept 7 days. Google lists "monitoring failed login attempts" under this purpose |
| App info and performance: Crash logs, Diagnostics | Required | Analytics | Only if `SENTRY_DSN` is set. Error reports, with the account, cookies, and request contents removed |

**Where the App Store pack differs:** it declares the same data, but the two stores sort it differently.
- **Gift records:** Google's Purchase history covers "purchases or transactions a user has made". Apple's covers only purchases, so there they go under Other Financial Info.
- **Error reports:** Google lists "diagnose and fix bugs or crashes" under Analytics. Apple lists "minimize app crashes" under App Functionality.

**Security practices:**
- **Data is encrypted in transit:** yes. The site is HTTPS only, with HSTS, and the shell allows no cleartext.
- **Users can request that data be deleted:** yes, in Settings or at the link below.

**Deletion link:** https://yearnly.app/support#delete-account (#369). It names Yearnly, gives the steps in the app, and offers an email route for someone who can't log in. It also lists what's deleted and kept, and links the Privacy Policy, which says how long each kind of data is kept.

## App content
- **Privacy policy:** https://yearnly.app/privacy.
- **Ads:** none. The app doesn't use the advertising ID; its only permission is `INTERNET`.
- **App access:** most features need an account. Give the reviewer account in Play Console, never in this repo. It needs a verified email, payment handles, an open post, and one gift waiting to be confirmed.
- **Content rating (IARC):**
  - Category: social or user-generated content.
  - Users can interact and share content, with moderation.
  - No location sharing: the city is typed in, never read from the device.
  - No digital purchases, gambling, violence, sexual content, or drugs.
- **Target audience:** 18 and over only, and not designed to appeal to children. Sign-up requires confirming the user is 18 or older (T13). The native age check (decision 5) adds to this once it lands.
- **User-generated content:**
  - Google expects the terms to be accepted before posting, in-app reporting and blocking, and active moderation. Yearnly has all of these.
  - Sign-up needs the Terms, and a first post needs the Community Rules.
  - Every post and profile has Report, users can block from a profile or post, and an admin queue reviews reports and held posts.
- **Financial features:** Yearnly doesn't hold, move, or lend money. Its pay buttons open Cash App, Venmo, or PayPal, and card gifts exist only on the website. Choose the form's "no financial features" answer, unless its current list has a closer match. If Google asks, paste that explanation.
- **Health, news, and government:** none.
- **Payments policy:** gifts between people go through outside payment apps, and nothing is sold in the app, so Play's billing system doesn't apply. The tip to support Yearnly exists only on the website.

## Testing and release
1. **Internal testing:** up to 100 testers, available within minutes. Run the device checks from #352 here first.
2. **Closed testing:** at least 12 testers opted in for 14 days in a row (step 2 above). They need to stay opted in the whole time, so recruit a few extra. Use the pre-launch report, which runs the app on Google's test devices, to look for crashes and accessibility issues.
3. **Apply for production** from the dashboard. Google asks about the closed test and how the app changed after it.
4. **Release** the signed AAB from the signing job. `versionCode` comes from the workflow's run number, so each upload is higher than the last.

## Sources (read 2026-12-06)
- Data safety: https://support.google.com/googleplay/android-developer/answer/10787469
- Account deletion: https://support.google.com/googleplay/android-developer/answer/13327111
- Testing for new personal accounts: https://support.google.com/googleplay/android-developer/answer/14151465
- Target API level: https://developer.android.com/google/play/requirements/target-sdk
