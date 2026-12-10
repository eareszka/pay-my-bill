# ADR 0025: Push notifications in the iOS app, sent straight to Apple

**Status:** Proposed (the owner decided on 2026-12-10) · **Date:** 2026-12-10 · **Builds on:** ADR 0023 · **Issue:** #261

## Context
The iOS app is a native shell around the live site (ADR 0023). App Review can reject an app that only shows a website (Guideline 4.2). Push notifications are native value, and the release plan names them as the fallback. Three events already send email: a gift was pledged to you, gifts are waiting for you to confirm, and a results update is due.

A server sends iOS pushes through Apple's push service (APNs), either directly or through a relay such as Firebase Cloud Messaging. Apple's token-based auth uses one `.p8` key for every app on the team, signs a short JWT with ES256, and needs HTTP/2.

## Decision
- **Directly to APNs, iOS only.** `app/push.py` signs the provider token with PyJWT and posts over HTTP/2 with httpx. There's no Firebase project, no Google SDK in the app, and no third party in between. Android push is a later story. The plugin is left out of the Android shell (`android.includePlugins: []`), so the Android app gains no Firebase code or permissions.
- **Off until configured.** Without `APNS_KEY_ID`, `APNS_TEAM_ID`, and `APNS_KEY_P8`, nothing is sent and email works as before.
- **Same events as the emails.**
  - A pledged gift pushes from the request, in a background thread like `send_later`, unless the two people are blocked (#257).
  - Waiting gifts and results updates push from the daily jobs, right after each email.
- **Who gets one:** never a banned or deleted account, and never someone who turned push off in Settings (`User.push_on`). Push is best effort: a failure is logged, never raised.
- **Devices:**
  - The app posts its token to `/push/devices` once notifications are allowed, and again on every launch.
  - A token belongs to whoever is logged in, so a shared phone follows the account.
  - Logging out removes that phone's token, and deleting an account removes all of them.
  - A token Apple calls dead (410, `BadDeviceToken`, `Unregistered`) is deleted.
  - A password reset, which ends every login, removes all of them. A phone that hasn't opened the app within the 90-day login gets none.
  - Accepted risk: a token isn't proof of owning the phone, so someone who learned another person's token could move it to their own account. Tokens are long, random, and never shown to other users, and the worst case is missed pushes, not leaked data.
- **Asking:** never on first launch. The app offers it right after you record a gift or publish a post, once, and iOS's own prompt follows only if you tap Turn on.

## Consequences
- The owner creates an APNs key (developer.apple.com → Keys) and sets the three secrets in Render and in GitHub's `production` environment.
- The app needs the Push Notifications capability: `aps-environment` in `App.entitlements`. Both iOS workflows check for it.
- The privacy policy names push tokens and Apple as the processor. App Privacy's Device ID entry covers the token; its purpose is still App Functionality.
- Android users get email only until an Android story adds FCM.
