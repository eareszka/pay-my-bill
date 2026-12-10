# App Store listing and review pack (PB-19, #260)

Everything to paste into App Store Connect for Yearnly's first iOS submission, plus what the reviewer needs. Regenerate the screenshots with `pytest -m appstore --no-cov` after any visible change. The Google Play pack is in `docs/play-store/README.md`.

## Before submitting
**Done:**
1. **Card gifts and Guideline 3.2.1(vii).** Yearnly takes no fee on any gift (ADR 0019). The app has no card gifts, tips, or payout setup: the server leaves them out for the `YearnlyApp` user agent (ADR 0022, #265, #358). So every gift in the app goes whole from the giver's own payment app to the receiver. Stripe's card fee only applies on the website.
2. **A support URL.** https://yearnly.app/support (#264). It includes deleting an account without logging in (#369).
3. **Blocking.** Users can block anyone from a profile or post, and unblock in Settings (PB-12, #257).

**Still to do:**
4. **Merge and deploy the release PRs:** the word filter (#355), payout setup on the web only (#358), the gift-claim cap (#346), the Terms and Privacy fixes (#371), and no chat anywhere in the app (#377). The review notes below describe the first four. The age rating's chat answer needs #377.
5. **The Terms' and Privacy Policy's "Draft, pending legal review" line.** Reviewers read the policy, so finish the legal review (PB-39), or decide to submit with the draft line. This is on the owner's list.
6. **Clear the demo data** once #360 is deployed (Actions → Demo data → clear), so reviewers see only real posts and the demo account's.
7. **The demo account.** The owner creates it on production (see Review notes). The credentials go only into App Store Connect, never into this repo.
8. **A TestFlight build** from Actions → iOS TestFlight after #366, with the age check (decision 5) once it lands. Test it on a phone first (`mobile/README.md`).
9. **Two read-only checks in Render.** `PLATFORM_FEE_RATE` must be unset or 0, or the Terms are wrong. Whether `SENTRY_DSN` is set changes the App Privacy answers below. Done on 2026-12-08: neither is set, so there's no fee, and Diagnostics stays out of the answers (#392).
10. **App Store Connect settings:**
    - App Privacy, below;
    - the age rating, below, including Apple's updated questions (due January 12, 2027);
    - availability: the United States only;
    - EU Digital Services Act: not a trader, which only matters for EU distribution.
11. **Guideline 2.5.19:** the app shows the live site, so nothing new may switch on for app users without a review. Before each later submission, list what the site added since the last one in the review notes.

## Listing
| Field | Value |
|---|---|
| Name (30) | Yearnly |
| Subtitle (30) | Chip in on everyday asks |
| Primary category | Lifestyle |
| Secondary category | Social Networking |
| Privacy policy URL | https://yearnly.app/privacy |
| Support URL | https://yearnly.app/support |
| Marketing URL | https://yearnly.app |
| Copyright | 2026 Yearnly |
| Age rating | 18+ (users must confirm they're 18 or older at sign-up) |

**Promotional text (170):**

Help someone with rent, a bill, or something fun, straight from your own Cash App, Venmo, or PayPal. Only gifts the person confirms count toward your rewards.

**Description:**

Yearnly is a place for small, everyday asks: rent that's coming up short, a utility bill, groceries, or just a game someone's been wanting. Anyone 18 or older can post a want or a need of up to $1,000, and anyone can chip in.

Giving happens in your own payment app. Pick a person, open their Cash App, Venmo, or PayPal from their post, and send what you like. Yearnly never holds your money.

Once the person confirms your gift arrived, it counts. You earn XP and levels, keep a weekly streak, collect badges, and climb leaderboards ranked by how many different people you've helped, never by how much you spent.

When a post closes, the person who got help says how it went, so you see what your gift did.

Posts are for personal wants and needs only. Business, startup, product, and investment fundraising isn't allowed, and posts that look like it are held for review. You can report any post or person.

Gifts are voluntary and aren't charitable donations or tax-deductible.

**Keywords (100):** `chip in,gift,help,rent,bills,mutual aid,cash app,venmo,paypal,community,wishlist,kindness,giving`

Check this before pasting: the copy never says "charitable donation" (except "aren't charitable donations") and makes no claims about users, totals, or results (PRODUCT.md, "Evidence on Hand").

## Screenshots
The screenshots are in `screenshots/`, generated from the real app on seed data by `tests/e2e/test_app_store.py`. The rebuild regenerates them (#326).

| Folder | Size | Device class |
|---|---|---|
| `6.3in/` | 1206 × 2622 | 6.1" and 6.3", the one size App Store Connect's Media Manager listed as required on 2026-12-09. It scales these to every other iPhone. Uploaded 2026-12-09 |
| `6.7in/` | 1290 × 2796 | 6.7" and 6.9", optional |
| `6.5in/` | 1242 × 2688 | 6.5", optional |

The test browses with the apps' `YearnlyApp` user agent, so the shots show what the app shows (#396). The app is iPhone only, so there are no iPad screenshots.

Order: 1 front door, 2 how it works, 3 the feed, 4 a post, 5 Chip in, 6 your gifts and level, 7 leaders. The names on them (maria_g, priya_k, dev_tom, …) are seed accounts, not real people.

## Product page art
`product-page/` holds the two images for App Store Connect's Header and Search Results tab, both uploaded 2026-12-09:
- `header-3840x1646.png`, the header
- `search-1920x1280.png`, the search results asset

Each is the app icon, the wordmark, and the tagline on brand green, next to the 6.3" screenshots. Rebuild them after the screenshots change. The app icon comes from the build (`mobile/ios/App/App/Assets.xcassets`).

## App Privacy (nutrition label)
The app shows yearnly.app, so everything the site collects counts. Apple: "Data collected via web traffic must be declared, unless you are enabling the user to navigate the open web" (https://developer.apple.com/app-store/app-privacy-details/, read 2026-12-06).

**Tracking:** none. There are no ads, no third-party analytics, and no tracking cookies.

| Data type | Linked to the user | Purpose | What it is |
|---|---|---|---|
| Contact Info: Email Address | Yes | App Functionality | Sign-up, verification, gift, and reminder emails |
| Contact Info: Name | Yes | App Functionality | The optional "Name on your app" when recording a gift (#81). Only the recipient sees it |
| Location: Coarse Location | Yes | App Functionality | The optional city and state, typed in, never read from the device. Shown on posts and used for regional leaderboards |
| User Content: Photos or Videos | Yes | App Functionality | Post photos (the first is required to post, ADR 0020) and results-update photos |
| User Content: Other User Content | Yes | App Functionality | Posts, results updates, reports, and the bio |
| Identifiers: User ID | Yes | App Functionality | Username and account ID |
| Usage Data: Product Interaction | Yes | App Functionality, Product Personalization | Reactions, and the categories moved later with Show less, which reorder the feed |
| Identifiers: Device ID | Yes | App Functionality | The IP address of each login, sign-up, and reset attempt, kept 7 days to stop password guessing (see below), and the app's push token if notifications are allowed (#261) |
| Financial Info: Other Financial Info | Yes | App Functionality | Cash App, Venmo, and PayPal handles, and gift records (amount, payment app, status) |
| Diagnostics: Crash Data and Other Diagnostic Data | No | App Functionality | Only if `SENTRY_DSN` is set in Render. Error reports, with the account, cookies, and request contents removed (#342) |

**Not collected:** Payment Info (the app has no card payments, so it never reaches Stripe Checkout), precise location, contacts, browsing history, search history, health, purchase history (gifts aren't purchases; see below), and anything for ads.

**IP addresses:** Apple has no IP address type. Its page says to "declare the relevant data types based on how you use IP address, such as precise location, coarse location, device ID, or diagnostics." Yearnly uses them only to count failed attempts from one client, so Device ID fits best. Location is declared anyway, for the city. The legal review can choose differently. Apple's App Functionality purpose covers "prevent fraud, implement security measures."

**Gift records:** Apple's Purchase History is "an account's or individual's purchases or purchase tendencies". A gift to another person isn't a purchase, so gift records go under Other Financial Info, which covers "any other financial information". Google's Purchase history also covers "transactions a user has made", so the Play pack files them there.

**Reactions and Show less:** Product Interaction covers "other information about how the user interacts with the app". Show less is also Product Personalization: "customizing what the user sees, such as a list of recommended products, posts, or suggestions". The Play pack declares the same data as App interactions.

**Error reports:** Apple lists "minimize app crashes" under App Functionality, so that's the purpose here. Google lists "diagnose and fix bugs or crashes" under Analytics, so the Play pack says Analytics. The use is the same; the stores file it differently.

## Age rating answers
- User-generated content: yes, moderated. There are reports, an admin queue, the fundraising and objectionable-word holds, and blocking.
- Messaging or chat between users: none in the app. The site's chat preview is a mock. The app shows no Chat button and can't open the preview (#377).
- Unrestricted web access: no. Pay-app links leave the app for Cash App, Venmo, or PayPal.
- Advertising, gambling, mature themes, violence: none.
- Sharing a user's location: no. Users may type a city and state, which shows on their posts; nothing reads the device's location.
- Dating: no.
- Age checks: sign-up requires confirming the user is 18 or older (T13). The native age check (decision 5) adds to this once it lands.
- Social media: yes, a feed that spreads posts. Disabled for users under 13: yes, since everyone must be 18 or older. Apple then requires Age Assurance: yes. Today that's the sign-up attestation. The native age check (ADR 0024, Proposed) adds to it once it lands.
- Contests: frequent. Apple counts competing "for rankings", and the leaderboards do that.
- Rating: **18+**, because the Terms and the sign-up attestation require adults. The questionnaire alone gives 13+, so it's overridden to 18+.
- Content rights (App Information): yes, the app shows third-party content (users' posts and photos) and has the rights, because the Terms let Yearnly show what users post.

## Review notes (paste into App Review Information)
Demo account: username `<from App Store Connect>`, password `<from App Store Connect>`. It has a verified email, payment handles, an open post, and one gift waiting to be confirmed.

What the app is: people post small personal wants and needs, up to $1,000, and other adults chip in from their own Cash App, Venmo, or PayPal.

Payments (3.2.1(vii) and 3.1.1): gifts go from one person to another in the giver's own payment app. Tapping a pay button on a post opens that app, and Yearnly never receives or holds the money. Yearnly takes no fee on any gift, so the whole gift goes to the receiver. The app has no card payments, tips, or payout setup. Nothing is unlocked by paying. XP, levels, and badges count people helped, not dollars, and are earned only when the receiver confirms a gift.

User-generated content (1.2): every post has "Report this post", and every profile has "Report <name>". Reports go to an admin queue. Users can block anyone from their profile or post. New posts with slurs or business-fundraising language are held until an admin approves them. Usernames, bios, cities, and results updates with slurs are refused. One account can record at most 20 gifts a day. The Community Rules are linked from every page. Contact: support@yearnly.app.

Notifications (4.2 and 4.5.4): the app is more than the website. After you record a gift or publish a post, it offers push notifications: a gift sent to you, gifts waiting for you to confirm, and a results update that's due. Tapping one opens that page. Settings has an off switch, and logging out stops them on that phone. They're never ads or marketing.

Account deletion (5.1.1(v)): tap your username in the bottom bar, then the Settings gear, then Delete account. It removes the profile, handles, and photos, and scrubs posts.

Try it:
1. Log in, then scroll the feed.
2. Tap a post to open it.
3. Open a pay app from Chip in, or tap "I sent it" to record a gift.
4. Open Activity (the bell) and confirm the waiting gift.

## Copy audit (2026-11-18)
User-facing templates, emails, and JS say "gift" and "chip in" throughout. The only "charitable donation" is the Terms saying a gift *isn't* one. `donation` appears only in code (model and variable names), never in copy.
