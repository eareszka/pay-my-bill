# Yearnly app shells

Capacitor wrappers that open https://yearnly.app full-screen as native iOS (#193) and Android (#347) apps (ADR 0023). The site is the app; this folder only holds the shells.

- **Config:** `capacitor.config.json` points `server.url` at the live site. `www/index.html` is the page shown when the site can't be reached (`server.errorPath`). Its Try again, and coming back online, replace it in the history, so Back from the site never returns to it. `cap sync` copies it into both apps.
- **Links** to other sites (Cash App, Venmo, PayPal, Stripe) open outside the app, in the browser or the pay app.
- **Inside the apps the site hides** card gifts, the tip, and the chat preview, and it keeps people logged in for 90 days (ADR 0022). It knows the apps by `YearnlyApp` in the user agent.
- **Age check first (ADR 0024):** where a law makes the store share a person's age range, each app opens the site only for a shared range of 18 or over. Under 18 can't open it, and not sharing, or an error, shows Try again. Elsewhere, or when the store can't say, the site opens at once and the sign-up attestation applies. The range never leaves the phone. iOS: `AgeCheckViewController` in `SceneDelegate.swift` (#380). Android: `AgeCheckActivity` (#384).

## iOS
- **App ID:** `app.yearnly.ios` (permanent). **Name:** Yearnly.
- **Back:** a swipe from the left edge goes back a page (`MainViewController` in `SceneDelegate.swift`).
- **Offline page:** only when a load fails. Capacitor iOS doesn't look at status codes, so a 5xx page from the host shows as sent, unlike on Android.
- **Photos:** `Info.plist` holds the camera and photo library reasons. Without them iOS closes the app when someone takes a photo.
- **Push notifications (ADR 0025, #261):** `@capacitor/push-notifications`, iOS only. `capacitor.config.json` keeps it out of Android with `android.includePlugins: []`. `AppDelegate.swift` hands the device token to the plugin, and `App.entitlements` has `aps-environment` (the App Store export makes it `production`; both iOS workflows check it). The site's `app/static/js/push.js` does the rest through the Capacitor bridge: it offers push once, right after a gift or a post, posts the token to `/push/devices`, and opens a tapped notification's page. The server sends nothing until the `APNS_*` secrets are set:
  1. developer.apple.com → Certificates, IDs & Profiles → Keys → **+**. Name it, tick **Apple Push Notifications service (APNs)**, choose Sandbox & Production, and download the `.p8` (only once). Note its Key ID.
  2. Render → Environment: `APNS_KEY_ID`, `APNS_TEAM_ID` (the same as `APPLE_TEAM_ID`), and `APNS_KEY_P8` (the whole file). Add the same three to GitHub's `production` environment, so the daily reminders push too.
  3. Builds you run from Xcode get sandbox tokens. Test those against a local server with `APNS_SANDBOX=1`.
- **Icon:** `ios/App/App/Assets.xcassets/AppIcon.appiconset` holds the 1024 deck icon (DESIGN.md → App Icon). The launch screen is plain void.

### Ship a TestFlight build
GitHub → Actions → **iOS TestFlight** → Run workflow. It runs on a macOS runner, signs automatically with the App Store Connect API key, and uploads. The build number is the workflow's run number.

Secrets it needs, in the `app-store` environment (Settings → Environments): `ASC_KEY_ID`, `ASC_ISSUER_ID`, `ASC_KEY_P8` (the whole `.p8` file's text), and `APPLE_TEAM_ID`. With a required reviewer set there, each run waits for the owner's approval (#366). The build uses the runner's newest stable Xcode 26.

## Android
- **Package:** `app.yearnly.android` (permanent). **Name:** Yearnly. Capacitor 8 has one `appId` (the iOS one), so the package was set by hand in `android/app/build.gradle`, `MainActivity`'s package, and `res/values/strings.xml`. `cap sync` leaves them alone.
- **`AgeCheckActivity`** is the launcher. With Play Age Signals 0.0.6 (`AgeCheck.java`), it asks `getApplicableAgeFeatures` whether mandatory sharing applies. Only if it does, it calls `requestAgeSignalsAccess`, then `checkAgeSignals` after `SHARED`. `VERIFICATION_REQUIRED` asks the person to finish in the Play Store. It then opens `MainActivity`, which isn't exported, so no other app can skip the check. `app/src/test` covers each branch with Google's `FakeAgeSignalsManager`.
- **`MainActivity`:** the system Back button goes back a page, and leaves the app from the first page and from the offline page. Status bar icons are light on black, and the app draws edge to edge. Capacitor's SystemBars plugin hands the page the safe-area insets the site already uses (on older WebViews it pads for the bars instead) and makes room for the keyboard. The site's own error pages (form errors, 404s, rate limits, a failed photo upload) show as sent. A failed connection, or a 5xx page from the host or Cloudflare, shows the offline page. The shell tells those from the site's own pages by the site's Content-Security-Policy header, which `app/security.py` sets on every response, error pages included.
- **Locked down:** the only permission is INTERNET. The Age Signals library adds none, and Google says it collects no data. `allowBackup="false"` and `res/xml/data_extraction_rules.xml` keep app data, including the login cookie, out of cloud backups and device transfers. WebView debugging is on in debug builds only (Capacitor's default). Photos come through the system picker, so the app asks for no camera or media permission.
- **No FileProvider:** the site's photo inputs have no `capture`, so the system picker needs none. Adding `capture` later needs a provider again, scoped to the folder Capacitor saves camera photos in (`external-files-path`, `Pictures/`), and the camera permission if the manifest declares it.
- **Icon:** legacy PNGs made from `docs/brand/yearnly-icon-1024.png`, and an adaptive icon: the same full-bleed icon on its own green, #39775A (`res/values/ic_launcher_background.xml`), shrunk so the cards stay inside the mask (#399). The launch screen is plain black.
- **CI:** `.github/workflows/android.yml` runs on every pull request that touches `mobile/`, or by hand. It runs `npm ci`, `npm audit --omit=dev`, and `cap sync android` (the committed project must match a fresh sync), then Gradle lint, the unit tests, a debug APK, and an unsigned release APK and AAB on JDK 21. It checks the package name, target SDK 36 or higher, the permissions, no debuggable flag, backup off, no native `.so` files, that the age check is the launcher, and that `MainActivity` isn't exported, then keeps the APK, AAB, and lint report for 7 days. It also signs the AAB with a throwaway key through `sign-bundle.sh`, the release workflow's signing script. It uses no secrets.
- **A signed bundle for Play** (#385): GitHub → Actions → **Android release** → Run workflow, from `main`. Started from another branch, the run fails without building. Runs go one at a time.
  - The build job is the Android check itself (`android.yml`), called with no secrets.
  - Its unsigned AAB goes to a signing job in the `app-store` environment, which can ask you to approve each run. That job runs `sign-bundle.sh`: `jarsigner` with the upload key. npm and Gradle never see the key.
  - It checks the signature and shows the upload certificate's SHA-256 in the run summary. Your first upload registers that certificate with Play. After that it must match Play Console → Test and release → App integrity → Upload key certificate, so save it as the `app-store` variable `ANDROID_UPLOAD_CERT_SHA256`. Later runs then stop before signing with any other key.
  - It keeps `yearnly-release-aab-signed` for 7 days, and you upload it in Play Console. Nothing goes to Play from CI.
  - The version code is the run number, so each new run's upload is higher than the last. A re-run keeps its number, so if that run's bundle already went to Play, start a new run instead.
- **The upload key** (once): run `keytool -genkeypair -v -keystore yearnly-upload.jks -alias upload -keyalg RSA -keysize 4096 -validity 10000`, and keep the file and its passwords in your password manager.
  - Then add these secrets to the `app-store` environment: `ANDROID_UPLOAD_KEYSTORE` (the file in base64; in Git Bash, `base64 -w 0 yearnly-upload.jks`), `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS` (`upload`), and `ANDROID_KEY_PASSWORD`.
  - Play App Signing keeps the app signing key. If the upload key is lost, Google can reset it.
- **Signing on your own machine:** `android/app/build.gradle` signs release builds only when `ANDROID_KEYSTORE_PATH`, `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS`, and `ANDROID_KEY_PASSWORD` are all set. If only some are, the build stops and names the missing ones (never the values). `YEARNLY_VERSION_CODE` sets the version code (CI uses the run number). Keystores are gitignored; never commit one. To run `sign-bundle.sh` yourself, build without those variables: it refuses a bundle that's already signed.
- **Build it yourself** with JDK 21 and the Android SDK: `npx cap sync android`, then `./gradlew assembleDebug` in `android/`, or open `android/` in Android Studio.

## Change the shells
```
cd mobile
npm ci
npm run sync
```
`npm run sync` runs `cap sync` for both platforms. Commit what changes under `ios/` and `android/`. For a new public version, bump `MARKETING_VERSION` in the Xcode project and `versionName` in `android/app/build.gradle`.

`package.json` overrides `tar` to 8 (`^8.1.5`, locked at 8.1.5), so `npm update tar` picks up its fixes (#394). The Capacitor CLI still asks for `tar` 7, whose security fixes are only in 8, and uses it only to unpack its own templates, which come out byte for byte the same. Drop the override once `@capacitor/cli` asks for `tar` 8 or later.
