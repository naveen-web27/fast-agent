# RightOffers Android app

A native Android WebView app that opens `https://rightoffers.in` and keeps the website's UI. The website stays the
source of truth: deploying the site updates the app; a new Play release is only needed for changes in this folder.

- Package name: `in.rightoffers.app` (permanent once uploaded to Play), min Android 7.0 (API 24), target API 36.
- Code: [MainActivity.kt](app/src/main/java/com/rightoffers/app/MainActivity.kt) (WebView shell),
  [WebPolicy.kt](app/src/main/java/com/rightoffers/app/WebPolicy.kt) (URL rules, unit-tested),
  [Downloads.kt](app/src/main/java/com/rightoffers/app/Downloads.kt), [bridge.js](app/src/main/assets/bridge.js).

## What the app does differently from a plain WebView

| Area | Behaviour |
| --- | --- |
| UI | Same page, viewport and pinch-zoom rules as Chrome; content sits between the status and navigation bars (never under them) and moves above the keyboard. Bar colours follow the page's `theme-color` and background, including the night theme. Pages are never auto-darkened. |
| Google sign-in | Google blocks sign-in inside WebViews. Supabase's authorize URL opens in a Chrome Custom Tab with `redirect_to` changed to `in.rightoffers.app://auth-callback`; the app then loads the original page with the returned code/tokens so supabase-js completes sign-in. The callback is accepted only within 15 minutes of a sign-in started in the app. |
| Uploads | `<input type="file">` opens the system picker with the page's `accept` types and multi-select. |
| Downloads | Posters, QR PNG/PDF and customer CSV (made in the page as `blob:` links) are saved to `Downloads/RightOffers`. Normal https downloads use Android's download manager. |
| Sharing | `navigator.share` (text/links) opens the Android share sheet; WhatsApp share links open WhatsApp. |
| Payments | Razorpay checkout runs in the app. With `webview_intent: true` (sent by the site only inside this app) UPI buttons open GPay/PhonePe/Paytm; bank pages open in an in-app window with a Close bar. |
| Links | rightoffers.in and Razorpay stay in the app. Other sites, `wa.me`, `tel:`, `mailto:`, Maps, `upi:` and `intent:` links open the matching app. `javascript:`, `file:` and `content:` navigations are blocked. |
| Back | Closes the payment window or full-screen video, then goes back in page history, then leaves the app. |
| Reliability | Offline screen with **Try again** (also retries automatically when the network returns); a crashed page renderer is replaced instead of crashing the app. Cookies are flushed on pause; app data is excluded from cloud backup and device transfer. |
| Security | HTTPS only (no mixed content, no cleartext). The page bridge is injected only into `https://rightoffers.in` and `https://www.rightoffers.in`. No file access from pages. WebView debugging only in debug builds. |
| Notifications | Daily "🔥 N new offers near you today" at 9:00 AM India time for the visitor's area, plus admin announcements. The app joins Firebase topics `everyone` and `area-<first 3 PIN digits>` (from the area picked on the site); tapping opens the offers page. Android 13+ asks once for permission after the first page loads. |

## Notifications setup (one time, about 15 minutes)

How it works: the server sends one message per postal district (PIN codes 636xxx → topic `area-636`) to Firebase
Cloud Messaging, which delivers it to every app in that area. RightOffers stores no device tokens or locations; only
the date each daily summary was sent (`push_digest_runs`, migration 046).

1. **Firebase project**: open [console.firebase.google.com](https://console.firebase.google.com) with your personal
   Google account → **Create a project** → name it `RightOffers` (Google Analytics not needed).
2. **Android app config**: in the project, **Add app → Android**, package name `in.rightoffers.app` → **Register app**
   → **Download google-services.json**. Skip the remaining SDK steps (already done in this project).
3. **Give it to the GitHub build**: GitHub repo → **Settings → Secrets and variables → Actions → New repository
   secret**, name `GOOGLE_SERVICES_JSON`, value: the whole content of `google-services.json`. (It is not a password,
   but keeping it out of the public repo is tidier.) For Android Studio builds, put the file at
   `android/app/google-services.json` instead; it is git-ignored.
4. **Server key** (secret, never commit or share): Firebase → **Project settings → Service accounts → Generate new
   private key**. In Render (production service) → **Environment**, add `FIREBASE_SERVICE_ACCOUNT` with the whole
   content of that JSON file, then save. Optional: `PUSH_DIGEST_HOUR_IST` (default `9`).
5. **Database**: run [`db/migrations/046_push_digest_runs.sql`](../db/migrations/046_push_digest_runs.sql) in the
   Supabase SQL Editor (dev first, then production), then deploy the backend.
6. **App**: push, wait for the **Android test APK** run, uninstall the old app, install the new one (version 1.1.0),
   tap **Allow** when it asks about notifications, and pick your location on the site (📍 chip).
7. **Test**: open the admin offers console (`ADMIN_PATH/offers`) → **📣 App notifications** → send a test with your
   PIN code. It should arrive within a minute; tapping it opens RightOffers.

The daily summary is sent once per day between 9:00 and 12:00 India time (only to areas with offers that started in
the last 24 hours); the console shows the last runs. If the console says notifications are off, step 4 is missing or
the key was pasted incompletely.

## One-time setup (required before testing sign-in)

In Supabase → Authentication → URL Configuration → Redirect URLs, add `in.rightoffers.app://**` and save. Do this in
the **production** project (the one rightoffers.in uses), and in dev if you test against dev. The `**` also covers the
form with a trailing `/`.

Symptom when it is missing: after choosing the Google account, the sign-in tab lands on rightconnect.app (Supabase's
Site URL), which then opens the RightConnect marketplace instead of returning to the app.

If sign-in still fails, the app shows why: "Google sign-in failed: …" (Supabase/Google error text), "did not return
your account" (no session in the callback) or "could not keep you signed in" (the page did not save the session).
Google's own "Verify it's you" step can appear in the sign-in tab; that comes from Google, not the app.

## Test on your phone (no Java or Android SDK on any computer)

[.github/workflows/android-apk.yml](../.github/workflows/android-apk.yml) builds a test APK on GitHub's servers whenever
`android/` changes are pushed, or on demand.

1. Push the code to GitHub. To build on demand: GitHub → **Actions** → **Android test APK** → **Run workflow**.
2. When the run shows a green tick (about 5 minutes), open it on your phone's browser (signed in to GitHub) and tap
   **rightoffers-test-apk** under **Artifacts** to download it.
3. Open the downloaded zip in **Files**, extract it, and tap `app-debug.apk`. Allow **Install unknown apps** for Files
   when Android asks, then tap **Install**. If Play Protect warns about an unknown app, choose **Install anyway**.
4. Each build is signed with a new temporary test key, so uninstall the previous test app before installing a newer
   one. The Play Store version will be signed with your own upload key instead.

## Build

Use Android Studio (open this `android/` folder), or the command line with JDK 17 and the Android SDK (platform 36):

```bash
cd android
./gradlew :app:testDebugUnitTest      # URL / sign-in / file-name rules
./gradlew :app:assembleDebug          # app/build/outputs/apk/debug/app-debug.apk, install with: adb install -r <apk>
./gradlew :app:bundleRelease          # app/build/outputs/bundle/release/app-release.aab (upload this to Play)
```

Set `sdk.dir` in `android/local.properties` (not committed) if `ANDROID_HOME` is not set.

## Release signing

The Play bundle is built by GitHub (no Android tools needed): Actions → **Android Play release** → **Run workflow**,
then download **rightoffers-play-bundle** (`app-release.aab`) and upload it in Play Console. It needs an **upload key**
once:

1. Create the key on a personal computer that has Java (Android Studio includes it; on a Mac its `keytool` is at
   `/Applications/Android Studio.app/Contents/jbr/Contents/Home/bin/keytool`):

   ```bash
   keytool -genkeypair -v -keystore ~/rightoffers-upload.jks -alias upload -keyalg RSA -keysize 4096 -validity 10000
   ```

   Keep the `.jks` file and both passwords in a password manager plus a backup. Never commit them or share them in chat.
2. Turn the file into text: `base64 -i ~/rightoffers-upload.jks | pbcopy` (Mac) or
   `[Convert]::ToBase64String([IO.File]::ReadAllBytes("$HOME\rightoffers-upload.jks")) | Set-Clipboard` (Windows).
3. GitHub repo → Settings → Secrets and variables → Actions → add `ANDROID_UPLOAD_KEYSTORE_BASE64` (paste),
   `ANDROID_UPLOAD_KEYSTORE_PASSWORD`, `ANDROID_UPLOAD_KEY_ALIAS` (`upload`), `ANDROID_UPLOAD_KEY_PASSWORD`, and
   `GOOGLE_SERVICES_JSON` (from the notifications setup).
4. In Play Console accept **Play App Signing** on the first upload, so Google holds the app signing key and a lost
   upload key can be reset.
5. Raise `versionCode` (and `versionName`) in [app/build.gradle.kts](app/build.gradle.kts) before every upload; Play
   rejects a bundle whose `versionCode` was already used.

The release build embeds native debug symbols from dependencies (`ndk.debugSymbolLevel = "SYMBOL_TABLE"`), so Play
does not warn about missing symbol files. Extracting them needs the Android NDK, which GitHub's runner already has;
local builds need it installed through Android Studio → SDK Manager → NDK.

Local alternative (Android Studio or JDK + SDK): create git-ignored `android/keystore.properties` with `storeFile`,
`storePassword`, `keyAlias` and `keyPassword`, then run `./gradlew :app:bundleRelease`.

## Test on a real phone before each release

Use a normal mobile/home network (some office networks block rightoffers.in). Check on one recent and one older phone:

1. Home, offer viewer, shop pages and the bottom bar look like Chrome; nothing hides under the status/navigation bar;
   switch light/night theme and check the bar colours follow.
2. Sign in with Google → returns signed in to the same page; close the app and reopen → still signed in; sign out.
3. Owner: add a poster with several images, add a menu PDF; download a poster, the QR PNG and PDF, and the customer
   CSV; open them from Files → Downloads → RightOffers.
4. Share an offer (WhatsApp opens), tap Call, WhatsApp, Maps and an online-order link.
5. Razorpay test payment: UPI app (pay and come back), UPI ID, card; cancel once and pay again. Confirm the offer/plan
   activates.
6. Back button through pages, sheets and the payment window; airplane mode → offline screen → reconnect.
7. Large font size and display size in Android settings; rotate the phone; type in a form with the keyboard open.

## Google Play notes

- Payments: the app keeps Razorpay checkout (owner's decision, December 2026). Google's
  [Payments policy](https://support.google.com/googleplay/android-developer/answer/9858738) expects in-app digital
  features (offer packs, boosts, table QR plan) to use Google Play Billing or its alternative billing program, so review
  may reject the app or an update. If that happens, the quickest fix is hiding purchase buttons inside the app (the
  site can detect it with `RightOffersAndroid/` in the user agent) while the website keeps Razorpay.
- Store listing text, Data safety, content rating and every other Play Console answer:
  [play-store/PLAY-CONSOLE.md](play-store/PLAY-CONSOLE.md).
- Data safety form: the site collects Google account email/name, phone numbers (owners, lucky draw), photos and PDFs
  uploaded by owners, and uses analytics (Google Tag Manager); payments go through Razorpay. Notifications use
  Firebase Cloud Messaging, which handles a device ID (Firebase installation ID) for "App functionality".
- New personal developer accounts must run a closed test with at least 12 testers for 14 days before production.

## Icons and store graphics

[design/icon.svg](design/icon.svg) is the master (108dp adaptive grid). The vector launcher icon lives in
`app/src/main/res/drawable/ic_launcher_*.xml`; after changing the SVG, update those and run
`sh android/design/render-icons.sh` (needs `rsvg-convert`) to re-render the Android 7 PNG fallbacks and
`play-store/icon-512.png` (512×512, 32-bit PNG). The Play feature graphic (1024×500, 24-bit PNG) is
[design/feature-graphic.svg](design/feature-graphic.svg):
`rsvg-convert -w 1024 -h 500 android/design/feature-graphic.svg -o android/play-store/feature-graphic.png`.
