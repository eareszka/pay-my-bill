# Yearnly iOS shell

A Capacitor wrapper that opens https://yearnly.app full-screen as a native iOS app (#193). The site is the app; this folder only holds the shell.

- **App ID:** `app.yearnly.ios` (permanent). **Name:** Yearnly.
- **Config:** `capacitor.config.json` points `server.url` at the live site. `www/index.html` is the page shown when the site can't be reached (`server.errorPath`).
- **Links** to other sites (Cash App, Venmo, PayPal, Stripe) open outside the app, in Safari or the pay app.
- **Back:** a swipe from the left edge goes back a page (`MainViewController` in `SceneDelegate.swift`).
- **Photos:** `Info.plist` holds the camera and photo library reasons. Without them iOS closes the app when someone takes a photo.
- **Inside the app the site hides** card gifts, the tip, and the chat preview, and it keeps people logged in for 90 days (ADR 0022). It knows the app by `YearnlyApp` in the user agent.
- **Icon:** `ios/App/App/Assets.xcassets/AppIcon.appiconset` holds the 1024 deck icon (DESIGN.md → App Icon). The launch screen is plain void.

## Ship a TestFlight build
GitHub → Actions → **iOS TestFlight** → Run workflow. It runs on a macOS runner, signs automatically with the App Store Connect API key, and uploads. The build number is the workflow's run number.

Secrets it needs, in the `app-store` environment (Settings → Environments): `ASC_KEY_ID`, `ASC_ISSUER_ID`, `ASC_KEY_P8` (the whole `.p8` file's text), and `APPLE_TEAM_ID`. With a required reviewer set there, each run waits for the owner's approval (#366). The build uses the runner's newest stable Xcode 26.

## Change the shell
```
cd mobile
npm ci
npx cap sync ios
```
Commit what changes under `ios/`. Bump `MARKETING_VERSION` in the Xcode project for a new public version.
