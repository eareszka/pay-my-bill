# ADR 0023: Native app shells for iOS and Android

**Status:** Proposed (the owner accepts) · **Date:** 2026-12-06 · **Supersedes in part:** ADR 0001 ("defer native apps", for how Yearnly is distributed) · **Builds on:** ADR 0022

## Context
ADR 0001 chose a web PWA and deferred native apps. Since then an iOS shell has shipped to TestFlight (#193), and on 2026-12-06 the owner decided to build an Android shell for Google Play too (#347). Most people look for apps in the stores, and only a store app gets native Back, push (#261), and the coming age check.

Both shells load the live site through Capacitor's `server.url`. Capacitor's own docs say of that setting: "This is intended for use with live-reload servers. **This is not intended for use in production.**"

## Decision
- **Yearnly ships native shells on iOS and Android, both around the live site.** The web app is still the product (ADR 0003). Every screen and rule lives in the Flask app, and a deploy reaches the web and both apps at once, without a store review.
- **The shells stay thin.** `mobile/` is one Capacitor 8.6.2 project with `ios/` (`app.yearnly.ios`, #193) and `android/` (`app.yearnly.android`, #347). Both IDs are permanent. Capacitor 8 has one `appId`, so `capacitor.config.json` keeps the iOS one, and the Android project was renamed by hand once. `cap sync` never renames it back.
- **`server.url` is accepted in production, despite Capacitor's caveat:**
   - The live site is the product, so a bundled copy would only drift from it, and every fix would wait on two store reviews.
   - Navigation stays on https://yearnly.app over HTTPS (cleartext is off), and other sites (Cash App, Venmo, PayPal, Stripe) open in their app or the browser.
   - What a bundled app gets for free, the shells add natively: an offline page (`errorPath`) when the site can't be reached, Back, light status bar icons, and later push and the age check. On Android, the site's own error pages (form errors, 404s, rate limits, a failed photo upload) show as sent, and only a failed connection or a 5xx page from the host or Cloudflare shows the offline page. Out of the box, Capacitor swaps every 4xx and 5xx page for it. The shell knows the site's pages by the Content-Security-Policy header the site sends on every response, so error responses must keep it. Capacitor iOS shows the offline page only when a load fails, so there a host's 5xx page shows as sent.
   - The site knows the shells by `YearnlyApp` in the user agent. Inside them it hides card gifts, the tip, and the chat preview, and it keeps people logged in for 90 days (ADR 0022).
- **Android specifics:** only the INTERNET permission, no FileProvider, no cloud backup or device transfer of app data (so the login cookie stays on the phone), no WebView debugging in release builds, and target API 36, as Play requires. A CI job builds and checks the shell on every pull request that touches `mobile/`. Signing, the Play upload, and the age check are separate stories.

## Consequences
- **App Store Guideline 4.2 (Minimum Functionality) is the main risk.** Apple wants apps to be more than "a repackaged website". The answer is native behavior (Back, the offline page, push, the age check) on a site built to work like an app. A rejection would call for more native features, not a different architecture. Google Play's webview rules are aimed at apps that wrap sites they don't own, and Yearnly owns its site, but Play's minimum-functionality rule still applies.
- There are two more release paths (TestFlight and Play) besides Render, each with its own review and signing keys.
- A site outage takes the apps down too, with the offline page and its Try again.
- A deploy can change an app that a store already reviewed. Store-facing rules (ADR 0022) live in the site and are tested there.
- The PWA from ADR 0001 stays: the web is still installable, and the shells don't change it.
