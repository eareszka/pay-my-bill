# ADR 0024: A native age check in the apps

**Status:** Proposed (the owner decided on 2026-12-06; the legal reading is the owner's to confirm) · **Date:** 2026-12-06 · **Builds on:** ADR 0023 · **Issue:** #380

## Context
Yearnly is for adults 18 and over. Sign-up asks people to confirm it, and reported minors are removed (T13). Some US states now make app stores check a user's age and share an age range with apps. Texas's law applies now, and California's (AB 1043) starts January 1, 2027. On 2026-12-06 the owner decided to build a native age check into both apps (decision 5 of the release plan).

Apple's Declared Age Range framework gives an app two things:
- `isEligibleForAgeFeatures` (iOS 26.2 or later) is true "when your app needs to support Age Assurance for the current user".
- `requestAgeRange` asks the person to share an age range from their Apple Account, cut at the ages the app names.

Apple's age-assurance Q&A says an app rated 18+ still needs the check where the law requires it. Google Play's Age Signals API does the same job on Android. Sources: https://developer.apple.com/documentation/declaredagerange, https://developer.apple.com/support/age-assurance/, and https://developer.android.com/google/play/age-signals/overview, read 2026-12-06.

## Decision
- **The check runs in the app, before the site loads.** The site can't ask the store, and a native screen means a minor never sees a page.
- **Only where it applies.** On iOS 26.2 or later, the app asks only when `isEligibleForAgeFeatures` is true, with one gate at 18. Elsewhere nothing changes: the sign-up attestation applies. That includes iOS 26.1 and earlier, where Apple can't say whether the law applies, and an eligibility check that fails, so an error never locks out someone the law doesn't cover.
- **The rule:**
  - a shared range that starts at 18 or over opens the site;
  - under 18 shows "Yearnly is for adults 18 and over", and the site never loads;
  - declining, or an error once Apple says the law applies, shows "We couldn't confirm your age" with Try again. Where the law applies, the app doesn't open on a guess.
- **Nothing leaves the phone.** The range decides one launch and is dropped. It's never stored, sent, or logged, so it isn't collected data for App Privacy or Data safety.
- **No parental-consent flow.** Apple's PermissionKit and significant-change consent, and Google's equivalents, are for apps that let minors in with a parent's approval. Yearnly turns minors away, so it needs neither.
- **Android** follows the same rule with Play Age Signals 0.0.6, in its own story once the shell (#347) is merged:
  - `getApplicableAgeFeatures` says whether mandatory sharing applies. An empty set, or an error, means the attestation applies.
  - Where it applies, the app calls `requestAgeSignalsAccess`, then `checkAgeSignals` only after `SHARED`, and applies the rule above to `ageLower` and `ageUpper`.
  - `VERIFICATION_REQUIRED` asks the person to confirm their age in the Play Store. Google says the library collects no data, and the app doesn't store `installId`, which is only for parental approvals a minor would need.

## Consequences
- Where an age law applies, someone under 18 can't use the apps. The website still relies on the attestation, since browsers have no age signal.
- Someone there who won't share an age range can use the website but not the apps.
- `app.yearnly.ios` needs the Declared Age Range capability (`App.entitlements`). Automatic signing may add it. If a TestFlight export fails on it, the owner turns it on in the developer portal.
- The framework exists only on iOS 26 and later, so the app links it weakly and still opens on iOS 15 to 25. The iOS check in CI proves the weak link and that the code compiles.
- How the check behaves is visible only on a phone, in TestFlight, with an Apple Account the law covers. Until then it's unverified.
- New state laws need no app change: eligibility comes from Apple and Google.
- **A trade-off for the owner:** when the store can't say whether the law applies, the app opens and the attestation applies, as it did before the check. Closing instead would turn everyone away whenever the store's service fails, including the many people no law covers. Once a store says the law applies, errors already keep the app closed. The owner may also choose to close when the store can't answer at all, at that cost.
- The App Store export re-signs the app with the entitlements signed into the archive, and an unsigned archive has none (shown in CI on 2026-12-06). So both iOS workflows sign the archive ad hoc, and TestFlight checks the exported app before it uploads.
- Apple doesn't document whether Try again shows the prompt again after a decline, or where Settings keeps the choice. The owner's device test checks both.
- No link can arrive while the check shows: the app has no URL schemes or associated domains. Push (#261) or universal links must hold theirs until the site has loaded.
