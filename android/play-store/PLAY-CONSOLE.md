# RightOffers — Google Play Console submission guide

Everything to type into [Play Console](https://play.google.com/console) for the RightOffers app
(`in.rightoffers.app`). Answers reflect the app as built in [android/](../README.md); update them if features change.

## 0. Before you start

- [ ] Website deployed with the account-deletion page (`https://rightoffers.in/pages/delete-account.html`) and the
      updated privacy policy (`https://rightoffers.in/pages/privacy.html#rightoffers`).
- [ ] Supabase Redirect URLs include `in.rightoffers.app://**` (production).
- [ ] Notifications set up (Firebase, `FIREBASE_SERVICE_ACCOUNT` on Render, migration 046) — see
      [android/README.md](../README.md#notifications-setup-one-time-about-15-minutes).
- [ ] Upload key created and the 5 GitHub secrets added — see [Release signing](../README.md#release-signing).
- [ ] Signed bundle built: GitHub → Actions → **Android Play release** → **Run workflow** → download
      **rightoffers-play-bundle** → unzip → `app-release.aab`.
- [ ] 4–8 phone screenshots taken in the app (see §2).

## 1. Developer account and app

1. Create a developer account at [play.google.com/console/signup](https://play.google.com/console/signup)
   (one-time US$25, identity verification takes a few days).
   - **Personal** account: before going public you must run a closed test with **at least 12 testers opted in for 14
     days in a row** (see §5).
   - **Organization** account: needs a D-U-N-S number for the business, but skips the 12-tester rule.
2. **Create app**: App name `RightOffers: Local Offers` · Default language **English (India) – en-IN** · **App** ·
   **Free** · tick the declarations.

## 2. Store listing (Grow users → Store presence → Main store listing)

**App name** (max 30): `RightOffers: Local Offers`

**Short description** (max 80):

```
Today's offers, menu cards and lucky draws from shops in your town.
```

**Full description** (max 4000):

```
RightOffers shows you today's offers from the shops around you – restaurants, bakeries, textiles, mobile shops, salons, supermarkets and more – in one simple feed. Pick your area once and the nearest offers come first.

FOR SHOPPERS
• Today's offers near you: discounts, combo deals and festival offers from local shops, sorted by distance.
• Trending, New and Ending soon: see what people like and what ends today before it is gone.
• Menu cards and shop pages: call, WhatsApp, open Google Maps or order online in one tap.
• Offer videos from local shops.
• Share any offer on WhatsApp with your family and friends.
• Daily "new offers near you" notification for your area – turn it off any time.
• No sign-in needed to browse. Sign in with Google only to like or report offers.

FOR SHOP OWNERS
• Add your shop free and publish your first offers free – no app design skills needed.
• Free poster maker: turn a photo into an eye-catching offer poster.
• See how many people viewed your offer and called you.
• Table QR for your shop: customers scan to see your menu and send you private feedback; happy customers are pointed to your Google review link.
• Run a lucky draw from the same QR and build a list of customers who agreed to get your offers.
• Optional paid packs, boosts and the table QR plan for more reach.

Made in Tamil Nadu for "Namma Ooru" shops. RightOffers is a RightConnect service.

Support: WhatsApp +91 63825 95243 · rightconnect.co@gmail.com · https://rightoffers.in
```

**Graphics**

| Asset | File / requirement |
| --- | --- |
| App icon | [icon-512.png](icon-512.png) (512×512, 32-bit PNG) |
| Feature graphic | [feature-graphic.png](feature-graphic.png) (1024×500) |
| Phone screenshots | 4–8 portrait screenshots from the app on your phone (Power + Volume-down). Suggested: today's offers feed with your area · an offer opened · a shop page with menu · the free poster maker · shop owner dashboard · table QR / review page. Do not show other people's phone numbers. |

**Categorization and contact** (Store settings): Category **Shopping** · Tags: Shopping, Local, Deals ·
Email `rightconnect.co@gmail.com` · Phone `+91 63825 95243` · Website `https://rightoffers.in`.

## 3. App content (Policy → App content)

| Item | Answer |
| --- | --- |
| Privacy policy | `https://rightoffers.in/pages/privacy.html#rightoffers` |
| Ads | **No, my app does not contain ads** (the app only shows RightOffers pages; RightConnect pages with AdSense open in the browser). |
| App access ("Sign in details") | **Yes, some parts are restricted** → **Add details**. Google reviewers do not use their own accounts, so create a separate Gmail for review (e.g. `rightoffers.review@gmail.com`, strong password, **no 2-step verification**), sign in with it once, add a demo shop with one offer (optionally grant it a pack from the admin console). Fill: Name `Google sign-in (shop owner)` · the Gmail and password · Other information: "Browsing offers, shops, menus and videos needs no sign-in. To test sign-in: tap Sign in, choose Use another account and sign in with the Google account above; sign-in opens in a Chrome tab and returns to the app. Shop owner features: open the Shop owners tab; the account has a demo shop with an offer, so publishing, poster maker, table QR and lucky draw can be tested without payment. Account deletion: footer > Delete my account." |
| Content rating | Start questionnaire → category **All other app types** → see §3a. |
| Target audience | **18 and over** only. The app is not designed for children. |
| News app | No |
| COVID-19 app | No |
| Data safety | See §3b |
| Government app | No |
| Financial features | **My app doesn't provide any financial features** |
| Health | No health features |
| Account deletion | App lets users create an account: **Yes** (Google sign-in). Deletion URL: `https://rightoffers.in/pages/delete-account.html`. In-app path: footer → **Delete my account**. |

### 3a. Content rating answers (IARC)

- Violence, fear, sexuality, language, controlled substances, gambling: **No** to all. (Lucky draws are free shop
  giveaways with no payment to enter; answer **No** to gambling/simulated gambling.)
- Does the app allow users to interact or exchange content? **Yes** — shop owners publish offers and images that
  everyone sees; diners send private reviews to a shop. Moderation: users can report offers; reported offers are
  hidden and reviewed by an admin.
- Shares the user's current physical location with other users? **No**.
- Allows purchase of digital goods? **Yes** (shop owners' offer packs, boosts, table QR plan).
- Expected result: rated for everyone / 3+ with "Users Interact" and "In-App Purchases" notes.

### 3b. Data safety answers

General: Collects or shares required user data types? **Yes** · All data encrypted in transit? **Yes** · Users can
request deletion? **Yes** (URL above).

| Data type | Collected | Shared* | Optional? | Purposes |
| --- | --- | --- | --- | --- |
| Personal info → Name | Yes | No | Optional (only when signing in) | App functionality, Account management |
| Personal info → Email address | Yes | No | Optional | App functionality, Account management |
| Personal info → User IDs | Yes (sign-in account ID) | No | Optional | App functionality, Account management |
| Personal info → Phone number | Yes (shop phone, optional mobile, lucky-draw mobile) | No | Optional | App functionality |
| Personal info → Address | Yes (shop address of owners) | No | Optional | App functionality |
| Location → Approximate location | Yes (the area/PIN code the user picks; no GPS) | No | Optional | App functionality |
| Financial info → Purchase history | Yes (owner payments) | No | Optional | App functionality, Account management |
| Photos and videos → Photos | Yes (posters, menu photos uploaded by owners) | No | Optional | App functionality |
| Files and docs | Yes (menu PDFs) | No | Optional | App functionality |
| App activity → App interactions | Yes (views, likes, calls on offers) | No | Required | App functionality, Analytics |
| App activity → In-app search history | Yes (offer search text; processed ephemerally, not stored) | No | Optional | App functionality |
| App activity → Other user-generated content | Yes (offer text, table QR reviews) | No | Optional | App functionality |
| Device or other IDs | Yes (Firebase app-instance ID for notifications) | No | Required | App functionality |

\* Data sent to service providers (Supabase, Render, Google Firebase, Razorpay) and data a user chooses to send to a
shop (lucky draw, review) is not "sharing" under Google's definitions. Card/UPI details are entered in Razorpay's
checkout and are not collected by RightOffers. Analytics: the site loads Google Tag Manager; if you add Google
Analytics tags, keep "App interactions → Analytics" ticked.

## 4. Payments (owner's decision)

The app keeps Razorpay checkout for offer packs, boosts and the table QR plan. Google's Payments policy expects
in-app digital features to use Google Play Billing (or its alternative billing program), so the review may reject the
app or a later update with a "Payments policy" message. If that happens: hide purchase buttons inside the app (the
site can detect `RightOffersAndroid/` in the user agent), keep Razorpay on the website, bump `versionCode`, upload
again and reply to the rejection. Do not mention outside payment links in the store listing.

## 5. Testing and release

1. **Internal testing** (Test and release → Testing → Internal testing): Create release → upload `app-release.aab` →
   accept **Play App Signing** → release name `1.1.0` → notes below → add your own Gmail as a tester → open the
   opt-in link on your phone and install from Play. Check sign-in, notifications and a payment.
2. **Closed testing** (personal accounts): create a closed track with the same bundle, add **12 or more** testers
   (a Google Group or an email list of friends, family and shop owners), share the opt-in link, and keep them opted in
   for **14 days in a row**. Ask them to open the app a few times and send feedback.
3. **Production**: Dashboard → **Apply for production** (personal accounts, after the 14 days) → answer the questions
   about your test → create the production release → choose countries (**India**) → **Send for review**. Reviews
   usually take a few days.

Release notes (en-IN):

```
First release of RightOffers: today's offers, menu cards and lucky draws from shops near you, daily "new offers near you" notifications, and free tools for shop owners.
```

For every later update: raise `versionCode`/`versionName` in `android/app/build.gradle.kts`, push, run **Android
Play release**, upload the new `.aab` to the same track.
