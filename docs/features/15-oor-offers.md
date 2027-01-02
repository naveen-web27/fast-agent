# 15. Namma Ooru Offers: local shop offers by PIN code

Plain-language overview of all RightOffers features: [RIGHTOFFERS_FEATURES.md](../RIGHTOFFERS_FEATURES.md).

Status: ✅ Built (December 2026). Needs migration 038 and live Razorpay keys before release.

**Name:** brand **RightOffers** (top bar, footer, browser title, WhatsApp previews, payment screen, policies, QR card, admin). The big front-page title is **"Namma Oorula Offers"** and changes to the visitor's town once they set a location (e.g. "Namma Idappadi-la Offers"; the district is used when the area name is long). The URLs did not change (`/pages/offers.html`, `/o/`, `/s/`, `/m/`), so existing shop links and printed QR codes keep working. Domains: `rightoffers.in` opens this page at `/` when listed in `OFFERS_DOMAINS` (see DEPLOYMENT.md); rightconnect.app keeps working.

Shops in a town or panchayat post offer posters. Anyone can browse them by PIN code without logging in. People who sign in with Google can like, dislike and report posters. A shop's first 3 offers are free (one at a time, up to 15 days each), so owners see real views and calls before paying. After that, shops pay ₹99 for one offer card (up to 3 swipe images) plus 3 offer videos for 30 days. The menu card is free after the first payment. A ₹49 boost puts one offer at the top of its area.

## Workflow

```mermaid
flowchart LR
  V[Visitor, no login] --> F[Feed: Trending / New / Ending soon / Most liked / Festival]
  F -->|tap poster| O[Offer viewer: coupon, order online, video, share, like]
  O -->|shop name| S[Shop page: call, WhatsApp, directions, menu card, videos]
  O -->|like / dislike / report| L{Signed in?}
  L -->|no| G[Google sign-in]
  B[Shop owner] --> G2[Google sign-in] --> D[Dashboard: add shop]
  D -->|first 3 offers free| P
  D -->|₹99 Razorpay| P[1 offer · 3 images · 3 videos · 30 days]
  P --> U[Upload poster: compressed in the browser, abuse-word filter, optional auto image check]
  U --> F
  D -->|₹49| X[Boost: top of the area for 3 days]
  R[3 reports] -->|auto-hide| A[Admin console: restore or keep hidden]
```

## Pages

| Page | Who | What |
|---|---|---|
| `/pages/offers.html` | Everyone | **Offers**: spotlight carousel, scrolling ticker, tabs (Trending, New, Ending soon, Most liked, Festival), category chips with a second row of product-type chips (e.g. Biryani, Grill) once a category is picked, and search. Nearest PIN code first using the shared location chip. Big banner: paid PIN-code banners (Sponsored) then a fair daily rotation. An offer-video strip appears after every 8 posters. **Offer videos**: shop owners' videos, nearest first. English only. White with midnight navy and gold highlights by default; the 🌙 button switches to a dark gold/pink Night theme (remembered per device). Phones get a bottom tab bar; offers ending within 24 hours show an "Ends today" badge and a live countdown; swipe between offers in the viewer. |
| `/pages/offers.html?o=<code>` / `/o/<code>` | Everyone | Offer viewer. `/o/<code>` is the share link: it carries WhatsApp/Facebook preview tags (poster thumbnail) and forwards to the page. |
| `/pages/offers.html?view=shops` | Everyone | **Shops & menus** directory. Shops with a running plan come first, then nearest. Shops whose plan has expired stay listed (menu still visible) but move to the end. |
| `/pages/offers.html?shop=<code>` / `/s/<code>` | Everyone | Shop page: Call, WhatsApp (pre-filled message), Google Maps, Order online, Share. Tabs: Offers, Menu card, Videos (from a linked RightConnect profile). |
| `/pages/offers.html?view=business` | Shop owners (Google sign-in) | Add/edit shops (max 5 per account), buy packs, publish/edit/delete/run-again posters, boost, menu card upload, stats (views, likes, calls, WhatsApp, directions, shares, clicks). |
| `ADMIN_PATH/offers` | Platform admins | Needs-review list (hidden, reported, disliked, auto-check errors), dislikes and reports (never shown publicly), hide/restore offers and shops, 30-day revenue. Linked from the admin console header (**Namma Ooru Offers ↗**). |

## Rules

- **Pack:** `RAZORPAY_OFFER_PACK_AMOUNT_PAISE` (₹99) gives `OFFER_PACK_POSTERS` (1) live offer card for `OFFER_PACK_DAYS` (30). When the offer ends or is deleted, its slot can be reused until the pack ends. Buying again adds another pack (another offer or a later end date). Packs bought before this change keep their slot count.
- **🎨 Create poster tab (`/pages/offers.html?view=poster`, for marketing):**
  - A free poster maker for anyone, with shop name, type, phone and area plus the offer text, using the same styles and ChatGPT/Gemini prompt as the owner tool. Signed-in owners get their shop details filled in.
  - **Download** needs Google sign-in. The design (text, style, icon and a scaled copy of the product photo) is kept in session storage across the sign-in redirect.
  - **📣 Publish this offer** (sign-in needed) carries the poster and text into the shop owner's New offer form. With one shop it opens directly; otherwise the next **+ New offer poster** uses it. If there is no shop yet, it opens right after the shop is added.
  - Linked from the home page as "Free poster maker".
- **Pay at publish:** owners can always tap **+ New offer poster** and fill everything (images, title, discount, coupon, dates, hours) before paying.
  - With a free paid slot, **Publish** puts the offer live straight away.
  - Otherwise a **Check your offer** step shows the exact card visitors will see (swipeable) and a summary, then **💳 Pay ₹99 & publish**. Razorpay opens; after the payment is verified the offer and its extra images are created automatically.
  - Platform admins see **🎁 Give pack & publish** (amount collected offline) instead.
  - The draft (images included) is kept in the browser's session storage while paying. If the page reloads (for example after switching to a UPI app) or the payment is confirmed late by the webhook, the shop shows "Your offer is saved" with **Continue**, which publishes once paid or asks for payment again.
  - There is no separate "buy pack" button any more.
- **First offers free (migration 042):** when a shop has no free paid slot, publishing creates a free pack instead of asking for payment, as long as:
  - fewer than `OFFER_FREE_PUBLISHES` (3) free packs were used by the same shop phone number **or** the same owner account (so a new Gmail or a new shop with the same number does not reset it), and
  - no earlier free offer is still running (one free offer at a time).
  - A free pack is 1 offer, `OFFER_FREE_VIDEOS` (1) video and `OFFER_FREE_DAYS` (15) days, stored as `offer_packs.source = 'free'`, amount 0, with `free_phone`. It unlocks the menu card and the shops list like a paid pack.
  - The **Check your offer** step shows **🎁 Publish free (offer n of 3)** instead of Pay. If the server says no free offer is left (402), the same screen switches to **💳 Pay ₹99 & publish**.
  - The shop shows "Your first 3 offers are free — n left" or "Your free offer is running…".
- **Big menu files:** menu photos of any size are shrunk in the browser (up to 1600 px wide, under 300 KB each, smaller widths tried if needed so text stays readable). A PDF up to 2 MB is stored as is (the API's normal 1 MB body cap is raised only for `POST /owner/shops/{id}/menu/pdf`). A bigger PDF (for example a 17 MB print file) is opened in the browser with Mozilla PDF.js (`pdfjs-dist@4.10.38` from jsdelivr, loaded only then) and each page is compressed into a menu photo. Nothing is uploaded yet: a **Choose the menu pages to add** preview shows every page (first 30) with its compressed size, the total before → after (e.g. 2.2 MB → 811 KB), and tick boxes limited to the free menu-photo slots (6 in total). **Save** uploads only the ticked pages. The owner chooses **🖼️ Save as photos** (default, best for phones) or **📄 Save as one small PDF** (up to 12 ticked pages; each page is re-drawn as a JPEG sized to its share of the 2 MB limit and joined into one PDF with `pdf-lib@1.17.1` from jsdelivr, loaded only then; it replaces the shop's current PDF menu, and menu text becomes a picture). If the shop already has 6 menu photos, only the PDF choice is offered. A PDF menu is shown as a designed navy-and-gold **Menu card** cover (shop category icon, shop name, "Tap to open menu"), not a page preview. **+ Menu image** also accepts a PDF. Server limits: 300 KB per menu photo, 2 MB per PDF.
- **Results card (owners only):** after a free offer, the shop shows **📊 Your results so far** — views, calls + WhatsApp, likes and shares — with **💳 Continue for ₹99** (always goes to payment) and **🎁 Post your next free offer** when one is available. It hides once the shop has a paid plan. Visitors still see only likes; views, shares and calls are shown only to the owner.
- **Contact us:** 63825 95243 (call and WhatsApp) in the page footer, a floating WhatsApp button, a **🙋 Need help?** panel on the shop owners tab, and the payment step.
- **Swipe images (migration 041):** each offer card holds up to 3 images. Visitors swipe them on the card (dots on top) and in the viewer. The first image is the poster.
  - Owners and admins can add an image (＋) or delete any one image. Deleting the first moves the next one up; the last image can't be deleted (delete the offer instead).
  - New offers can be created with up to 3 images at once; they are uploaded one by one, since each image is up to 450 KB.
- **Turn off / Turn on (migration 041):** an owner or admin can turn a running offer off. It disappears from the feed, banner, shop page and share links but keeps its slot. Its end date keeps running.
- **Poster helper (no backend):** for owners without a poster, in the New offer form and as **🎨 Poster maker** on each shop.
  - **Make a poster here:** a 1080×1350 poster drawn in the browser from the offer title, discount, details, coupon and end date plus the shop name, phone and area. Six colour themes, an icon or the owner's product photo. **Use this poster** adds it as the offer's first image; **Download** saves a PNG to print or post.
  - **Make with ChatGPT / Gemini:** builds an image prompt from the same details (style: photo, illustration or minimal; text in English, Tamil or both). **Copy prompt**, **Open ChatGPT** (chatgpt.com) and **Open Gemini** (gemini.google.com) also copy the prompt. Five illustrated steps: copy → open → paste and send → download → come back and choose the poster.
- **Discount sticker:** the discount label is a glossy red-to-gold sale sticker with a light sweep, the same in both themes. The spotlight has animated stage-light beams.
- **Offer length:** default `OFFER_DEFAULT_DAYS` (15). The owner can pick an end date up to `OFFER_MAX_DAYS` (30) after the start, never past the pack's end. It ends at 23:59 India time on that date.
- **Ended posters** disappear from the public feed at once. They stay on the owner's dashboard for 7 days (stats and **Run again**) and are then deleted by an hourly cleanup. Hidden posters are kept for 30 days for admin review.
- **Menu card:** free after the shop's first paid pack. Up to 6 images (compressed in the browser to ≤300 KB each) or one PDF (≤2 MB; a new PDF replaces the old one). Stays visible after the plan expires.
- **Daily hours and today's status (migration 039):**
  - Each offer is **live all day** by default. Owners can set daily hours in India time (for example 12 PM–10 PM, one tap). Cards then show "Starts 12:00 PM" before opening, "Live now" during, and "Closed · back tomorrow 12:00 PM" after.
  - From the dashboard an owner can set today's status: 🟢 Live, ❌ Out of stock, 👥 Crowded, ⏳ Ending soon, or ⏰ Starts at a time / in 1–3 hours (`PUT /owner/offers/{id}/today`).
  - The status is stored with today's India date and is ignored on any other date, so it resets by itself the next day (no scheduled job).
  - Cards and the viewer show the state. Out-of-stock and closed posters are greyed out. Within each area, open-now offers sort first. The **🟢 Live now** tab shows only offers open right now.
- **Admin-managed shops (migration 040):** platform admins use the same **Shop owners** tab. They see every shop (search by name, owner email, phone, PIN code or shop code) and can edit shops, posters, videos and menus for any shop.
  - **+ Add shop for an owner** takes the owner's Google (Gmail) email. The shop waits ("⏳ Waiting for owner to sign in") until someone signs in with that verified email, then moves to their account automatically.
  - Changing the email hands the shop to the new address.
  - **🎁 Give pack** records a pack the owner paid for offline (cash/UPI). The amount can be ₹0, and slots/days can be custom.
- **Big banner (spotlight):** paid banners come first for the visitor's PIN code and are marked **Sponsored**. Admins add them per offer with **📣 Big banner** (PIN code, days ≤ 90, amount collected, order). A banner ends with the offer at the latest.
  - The rest is a fair daily rotation: the 15 best open offers near the visitor (boosted, trending, most liked) are shuffled with a seed of today's date + PIN. Everyone in an area sees the same banner today and a different mix tomorrow (`GET /offers/spotlight`).
- **Offer videos:** owners add YouTube Shorts / Instagram Reels links (cover image needed for Instagram).
  - Each poster pack includes `OFFER_PACK_VIDEOS` (3) live videos. Videos expire like posters: 15 days by default, up to 30, never past the pack.
  - The **Offer videos** tab, the video strip in the feed and the shop page show only these owner videos, nearest first. RightConnect marketplace showcases no longer appear on this page.
- **Boost:** `RAZORPAY_OFFER_BOOST_AMOUNT_PAISE` (₹49) for `OFFER_BOOST_DAYS` (3) on one running offer. A boosted offer sorts first among offers equally near the viewer. Boosts stack.
- **Likes:** one vote per Google account per offer: like (1), dislike (-1) or clear. Only the like count is public. **Trending** sums likes from the last 72 hours, each weighted `1 / (1 + age_in_days)`. **Most liked** uses the total.
- **Optional mobile number:** after sign-in, visitors see a skippable banner to add a mobile number (`offer_members`).
- **Moderation:**
  - Text (shop name, address, offer title, details, discount, coupon) is checked against a built-in English, Tamil and Tanglish abuse/adult word list, plus `OFFER_BLOCKED_WORDS`.
  - Posters are checked with the OpenAI moderation API (`omni-moderation-latest`, free) when `OFFER_MODERATION_API_KEY` is set. Flagged posters are rejected. If the API is down, the poster is published with `auto_check='error'` for admin review.
  - `OFFER_REPORT_HIDE_THRESHOLD` (3) distinct reports hide an offer until an admin restores it. Restoring clears its reports.
- **Images:** posters are fitted (not cropped) to 1080×1350 WebP (≤450 KB) over a blurred copy of themselves, with a 540×675 JPEG thumbnail (≤90 KB) for cards and WhatsApp previews. The server checks the real file type from its signature.

## Table QR: menu, private reviews, lucky draw & customer list (migrations 043–045)

- **One QR per shop** opens `/m/<shop code>` → `/pages/offers.html?qr=<code>`. It always shows the latest menu, so a printed QR never needs reprinting. The diner page hides the site menu, sign-in and the RightConnect contact button.
- **Customer page (no login):** shop name and area, then two big buttons: **📖 See menu** (photos full width, PDF as the designed Menu card cover) and **⭐ Rate & review**. While a draw runs, a **🎁 Lucky draw — win {prize}** banner above them also opens Rate & review (there is no separate draw form). Reviews and draws are open while the QR plan runs **or while the 30-day trial is still unused** — the first review, draw entry or the owner's first draw starts the trial by itself, so a new shop never has to find a button first. Also call, WhatsApp, directions, order online and "🔥 N offers running today".
- **Review form:** 1–5 stars, quick tags (Tasty food, Quick service, Clean place, Good price, Friendly staff), comment ≤400 letters, optional name. Reviews are **private** — only the owner sees them. One review per device per shop per 20 hours (random browser id, else IP, stored as a hash), 20 per hour per IP, abuse-word filter. After 4–5 stars, the shop's **Google review link** (optional, in Edit shop details) is offered.
- **Owner (Shop owners tab → 📱 Table QR):** scan count, average rating, **⭐ Reviews** (summary bars, newest first, NEW badge since last visit, delete), **⬇️ Download table QR**, **👁 Open QR page**.
- **Printable card (made in the browser, `qrcode-generator@1.4.4`, MIT, from jsdelivr):** Midnight gold / Festive red / Clean white; A6 table card or square sticker; editable headline; optional phone. Level-H QR with rounded eyes, a category badge in the middle and a 3-square white margin. Download PNG or a print-size PDF (A6 105×148 mm or 100 mm square, via pdf-lib).
- **QR plan:** `kind = 'qr'` in `offer_packs`. ₹99 (`RAZORPAY_OFFER_QR_AMOUNT_PAISE`) for 90 days (`OFFER_QR_DAYS`); a **30-day free trial** (`OFFER_QR_TRIAL_DAYS`, `source = 'free'`) once per shop phone, owner account or shop. Renewing early adds the days after the current end. Admins can **🎁 Give QR plan**. The menu QR works without a plan; only reviews pause. A QR plan also unlocks the menu card.
- Reviews older than 365 days are deleted by the hourly cleanup.
- **Lucky draw (migration 044):**
  - Owner (📱 Table QR → 🎁 Lucky draw): **Start a lucky draw** with a prize, optional rules and the last day (up to 60 days; entries close at midnight India time). One open draw per shop.
  - Customer: entries come **only from Rate & review**. Below the review, the box asks for **Bill number + Mobile** and a consent tick ("{shop} may contact me on this number about offers and the lucky draw"). All four of **rating, review (≥10 letters), bill number and mobile** are needed to enter; leaving bill and mobile empty still sends a normal review.
  - Rules: **one entry per mobile per draw** and each bill number once per draw (spaces and case ignored), Indian mobile only, reviews 20/hour per IP and one per device per day.
  - **Entries** list shows bill, masked mobile (98•••••210), name and time. **🏆 Pick winner** closes the draw and picks one entry with cryptographic randomness on the server; the owner then sees the winner's full mobile with **Call winner**. **🔁 Pick another** marks the current winner not valid (e.g. the bill did not match) and picks again. **Cancel draw** stops an open draw.
  - The QR page shows "🏆 {prize} — won by {first name} (bill ••042)" for 7 days after the pick.
  - Draws and their entries (mobiles included) are deleted 90 days after they end.
- **Customer list (migration 045):** with no draw running, the same box says **"Get offers from {shop} (optional)"** with only the mobile. Any mobile left with consent (with or without a draw) is saved once per shop in `offer_shop_contacts` (name, visits, first/last visit). Owner: **📲 Customers (n)** in the Table QR section lists them with 📞 call, 💬 WhatsApp and remove, plus **⬇️ Download CSV** (up to 5,000) for WhatsApp broadcasts. Contacts are deleted 2 years after the last visit. Owners must not spam; the consent only covers this shop's offers and draws.
  - Keep entry free of any extra charge and write simple rules in the draw; some states regulate prize schemes.

## Help pages, footer and policies

- **Footer** (every offers view): brand and contact (call, WhatsApp, email), then **For customers**, **For shop owners**, **Help** and **Policies** columns.
- **Header** (desktop): About · Pricing · Contact links. These are hidden on phones and on the table-QR page; the footer has them.
- **About** (`?view=about`, anchors `#customers`, `#owners`, `#how`, `#pricing`, `#faq`): what the service does for customers and owners, how the table QR works, pricing cards built from `/offers/config` (free start, offer pack, table QR plan, boost) and 9 FAQs.
- **Contact** (`?view=contact`): call, WhatsApp, email, business line and quick WhatsApp messages by topic (add my shop, poster, payment/refund, table QR, report, banner).
- **Policies:** [`pages/terms.html`](../../frontend/pages/terms.html) (owner rules, plans, lucky draws, reviews, liability) and [`pages/refunds.html`](../../frontend/pages/refunds.html) (one-time plans, no auto-renewal; full refund when not activated, charged twice or removed by mistake; ask within 7 days; refund in 5–7 working days via Razorpay). The payment step links both. **Review the wording before relying on it.**
- **Account deletion:** [`pages/delete-account.html`](../../frontend/pages/delete-account.html) (footer → Delete my account; also the Google Play deletion URL). Requests come by email/WhatsApp from the Google account and are handled by an admin within 30 days: remove the member row, votes/reports, and owned shops with their offers, videos, menu, reviews, draws and contacts; payment records are kept for tax law. The privacy policy has a RightOffers section (`privacy.html#rightoffers`).

## Video cards, likes and shares (migration 047)

- A shop that posted a video but no poster shows its video as a feed card (cover + ▶, title, shop) on the Trending, New
  and Live tabs (without a category or search), after the shop's posters. Videos have **❤ like** (signed in;
  `offer_video_likes`, `offer_videos.like_count`) and **↗ share** (`/v/<video id>` WhatsApp preview → opens the offers
  page and plays it; `share_count`). The video player, the feed card and the owner's video row all have both; the owner
  row shows plays · likes · shares. Endpoints: `GET /offers/videos/{id}`, `PUT /offers/videos/{id}/like`,
  `GET /offers/video-likes?ids=`, `POST /offers/videos/{id}/share`.
- **End dates and new packs:** an offer or video can run until its pack ends (max 30 days from its start). The date
  picker now allows a later date when a newer pack has a free slot; saving it moves the item to that pack
  (`OwnerOffer.max_end_date`, `OwnerVideo.max_end_date`, `OwnerShop.video_last_end_date`). When the plan is what stops
  the date, the form says so ("Buy a new pack to extend it").
- **⏩ Extend (₹99):** running or turned-off offers ending within 10 days show **Extend 30 days · ₹99**. It buys a normal
  poster pack linked to the offer (`offer_packs.offer_id` on a `posters` pack); once paid, the same offer moves onto the
  new pack and starts a new run from today (up to 30 days, never past the pack). Likes, views and the share link stay;
  the old pack's poster slot becomes free. If the offer ended meanwhile, the pack stays a normal pack. No migration.

## WhatsApp orders and loyalty card (migration 047)

- **Order on WhatsApp (0% commission):** the shop page shows **🛍️ Order on WhatsApp** when the shop takes orders (on by
  default) and has a mobile WhatsApp/phone number. The sheet offers **Pick up**, **Home delivery** (if the owner turned it
  on, with the address) and **Book a table** (if turned on: date, time, people), a free-text order box, optional time and
  name, and the owner's note (e.g. delivery area, minimum order). Sending opens WhatsApp with a ready message to the shop;
  **nothing is stored** — only `offer_shops.order_count` goes up (shown to the owner as "WhatsApp orders"). Name and
  address are remembered in the customer's browser only. Owner settings: Edit shop → *Orders on WhatsApp*.
- **Loyalty cards (part of the table QR plan, like reviews and lucky draws):**
  - *Owner setup* (QR panel → 🎟️ Loyalty card): **per visit** (+1 each visit) or **per spend** (+bill rupees), with 1–3
    rewards, e.g. ₹1,000 → dessert, ₹2,000 → gift, ₹3,000 → big gift (`offer_shops.loyalty_mode`, `loyalty_tiers`).
  - *Customer*: signs in with Google and taps **🎟️ Get loyalty card** on the shop page or the table QR, entering mobile +
    name (one card per account and one per mobile at a shop). **My loyalty cards** (`?view=cards`, top bar / footer) shows
    every card: what counts now, rewards ready, how much more for the next reward, a 6-month chart and recent entries.
  - *At the counter*: the owner opens **Customer cards**, searches the mobile (or last 4 digits) and taps **+1 visit** or
    types the bill amount (+ optional bill number). When a reward shows 🎉, **Give** takes that amount off the card;
    "Last reward given" (red if today) stops a second claim. **↩ Undo** fixes mistakes for 24 hours; **Remove card**
    frees a mobile used by the wrong person.
  - *Rules*: each visit/bill counts for 6 months; a reward uses the oldest first (`rules.loyalty_balance`). Adding visits
    or bills needs the QR plan or its unused trial (which starts by itself); giving rewards always works. Entries and idle
    cards are deleted after 2 years (`offer_loyalty_cards`, `offer_loyalty_entries`).
  - Endpoints: customer `GET|POST /offers/loyalty/cards`, `DELETE /offers/loyalty/cards/{id}`; owner
    `PUT|GET /offers/owner/shops/{id}/loyalty?q=`, `POST /offers/owner/loyalty/cards/{id}/earn|claim`,
    `DELETE /offers/owner/loyalty/entries/{id}`, `DELETE /offers/owner/loyalty/cards/{id}`.

## Product types (migration 048)

Tester feedback asked for filtering finer than the 16 shop categories, so offers now have product types.

- **Owner tags:** the offer form shows **Product types (optional)**: chips suggested for the shop's category
  (e.g. Restaurant → Biryani, Chicken, Grill, Shawarma…) plus a box for the owner's own words, comma separated
  (`mutton biryani, kothu parotta`). Up to 8 per offer, stored lowercase in `offers.tags`; letters in any script,
  digits, spaces, `&`, `'` and `-`, 2–24 characters each; the abuse-word filter checks them. Editing from an older
  app that does not send `tags` keeps the current tags.
- **Feed filter:** picking a category shows a second chip row with its product types (`GET /offers?product=biryani`).
  It matches offers tagged with that type **and** offers whose title, details, discount or tags mention one of the
  type's words (e.g. biryani/briyani/biriyani; words of 3 letters or fewer must match whole, so `ac` does not match
  "accessories"). So older untagged offers still show, but tagged ones are listed first (after nearest PIN code).
  Filtering runs in the database, so every page loaded while scrolling is filtered and the total is correct.
- **Tags in the viewer:** an offer's tags show as `#Biryani` chips; tapping one filters the feed by it (and that
  shop's category), including the owner's own tags that are not in the suggested list.
- The free-text search also matches tags. The list lives in `rules.PRODUCT_TYPES` (type → its words) and the same keys in
  `PRODUCT_TYPES` in `frontend/assets/offers.js`; `test_offers.py` fails if they differ.

## Deal types and discount filter (migration 053)

- **Deal types:** 🎁 Buy 1 Get 1 · 🛍️ Buy 2 Get 1 · 🛒 Buy more, get free (e.g. buy 3 get 2) · 🏷️ % off · 💸 Flat ₹ off ·
  🍱 Combo · 🎀 Free gift · 💰 Special price (`rules.DEAL_TYPES`; the same keys in `DEAL_TYPES` in `offers.js`, checked by
  `test_offers.py`).
- **Owner first:** the offer form has **Deal type** ("✨ Detect automatically" by default) and an optional **Discount %**.
  A picked type is stored as `offers.deal_source = 'owner'` and shown as is. Left on automatic, the type and % are
  detected from the title, discount label and details (`rules.detect_deal`: English and common Tamil phrases such as
  "1 வாங்கினால் 1 இலவசம்"; "free delivery" is not a free gift) and stored as `'auto'`. Editing the text re-detects;
  an older app that does not send `deal_type` keeps the owner's choice. Offers from before 053 are classified by the
  hourly cleanup (500 per run).
- **Shown on the page:** cards and the viewer show a deal badge (e.g. "🏷️ 25% off", "🎁 Buy 1 Get 1"). Detected ones have
  a dashed badge marked **AUTO**, and the viewer adds "Detected automatically from the offer text — may not be exact.
  Please check with the shop." The owner's offer row says "Deal: … (detected automatically — edit to change)".
- **Filter:** a chip row under the categories: All deals, each deal type, and **10%+ / 25%+ / 50%+ off**
  (`GET /offers?deal=bogo&min_discount=25`). Buy 1 Get 1 counts as 50% and Buy 2 Get 1 as 33%, so they also appear
  under discount filters. With a filter, owner-confirmed deals come before detected ones, bigger discounts first.
  Deal taps are counted for the admin analytics ("🏷️ Deal types tapped").

## Public star ratings (migration 053, owner opt-in)

- Table-QR reviews stay private. An owner can tick **⭐ Show my star rating to customers** in Edit shop
  (`offer_shops.show_rating`). With 3 or more reviews (`rules.RATING_MIN_REVIEWS`), the shop card, shop page, offer
  cards and viewer show "★ 4.6 (12)". Review text and names are never shown. The terms page says so.
- The average and count are kept on the shop (`rating_avg`, `rating_count`), updated when a review is added or deleted
  and by the hourly cleanup when old reviews expire, so the feed does not recount reviews.
- Shops directory: **⭐ 4+ rated** chip (`GET /offers/shops?min_rating=4`), best rated first.

## Chatbot: WhatsApp and the website assistant (migration 054)

Meta setup, testing and troubleshooting: [WHATSAPP_SETUP.md](../WHATSAPP_SETUP.md).

One rule-based engine (`bot.py`: reading messages and writing replies; `bot_service.py`: database) answers on two
channels. English only for now; an AI layer can be added later for free-text questions.

- **WhatsApp** (+91 63747 09647): Meta sends each customer message to `POST /api/v1/whatsapp/webhook` (Callback URL,
  signed with the app secret in `X-Hub-Signature-256`; `GET` answers Meta's verify check). The API answers 200 at
  once and replies in the background with text or up to 3 reply buttons. Replies to customer messages are free within
  24 hours and need neither templates nor business verification. A message Meta sends twice is answered once
  (`whatsapp_inbound`, kept 7 days).
- **Website/app:** the floating **💬 Ask us** button opens the **Offers assistant** (`POST /api/v1/offers/bot`, 30 per
  minute per IP) with the visitor's chosen PIN code. Offers show as cards that open the offer viewer. The panel keeps
  **Talk to our team on WhatsApp · 63825 95243** for a person.
- **What it understands:** a PIN code or area name (remembered per WhatsApp number in `whatsapp_contacts`) → top 5 live
  offers nearest first; product words ("biryani", "saree"); deal words ("buy 1 get 1", "50% off", "combo", using
  `rules.detect_deal`); **menu <shop>** → shop page link; **stats** (WhatsApp only, from the shop's own phone/WhatsApp
  number) → today's views, opens, calls, WhatsApp and directions; **send me offers** / **STOP** (WhatsApp only) →
  offer-message consent; anything else → help with buttons and the support number.
- **Marketing groundwork:** consent is stored (`opted_in_at` / `opted_out_at`, with the area). Weekly offer messages
  to opted-in numbers need approved Marketing templates, which need Meta business verification first. Numbers
  without consent are deleted after 180 days idle.

## Weekly offer messages (admin 📣 Marketing, migration 055)

- **Who:** only numbers that sent "send me offers" to the WhatsApp bot and not STOP (or Meta's "Stop promotions"
  button) since, with a known area. At most one message every 6 days per number (`whatsapp_contacts.last_marketing_at`),
  and only when their postal district has offers that started in the last 7 days.
- **What:** the approved Marketing template with three values per district: area name, number of new offers and the top
  offer ("🔥 18 new offers near Salem this week! Top pick: 25% OFF · Plum cake at Anbu Bakery…"), plus a See offers
  button and Meta's opt-out button.
- **Admin screen** (`ADMIN_PATH/offers?tab=marketing`): opted-in / stopped / no-area counts, who is due per district
  with its new offers and top offer, a WhatsApp-style preview, **Send to N people** (all areas or one), and past sends
  (sent / skipped / failed). Sending runs in the background (~20 a second); one send at a time. A number Meta reports as
  having stopped marketing (error 131050) is marked stopped.
- **Off until** Meta business verification and an approved template: set `WHATSAPP_MARKETING_TEMPLATE`. Until then the
  screen shows the audience and preview with Send greyed out.
- Endpoints (platform admins): `GET /api/v1/admin/offers/marketing?area=636`, `POST /api/v1/admin/offers/marketing/send`
  `{area}`. Code: `marketing.py` (rules, standard library), `marketing_service.py`, `marketing_router.py`.

## First N customers (migration 049)

Owners can limit an offer to its first N customers (e.g. "first 100 get biryani at ₹99"), next to loyalty cards and lucky
draws. It is free and needs no QR plan.

- **Turn on:** in New/Edit offer → **🎯 First customers offer** → tick "Only for the first [100] customers" (1–10,000) and
  choose how customers get it: **🏪 First to come to the shop** or **📲 Booked on WhatsApp**. Untick to turn it off
  (recorded customers are kept). The limit cannot go below the customers already recorded.
- **Record customers:** the owner's offer card shows "🎯 37 of 100 claimed · 63 left" and a **🎯 Customers** button.
  The sheet adds a customer by mobile (email optional), one entry per mobile per offer; a duplicate shows the date it
  was given. Search by the last 4+ digits; ✕ removes a mistaken entry (−1). Saving locks the offer row, so two staff
  saving at once cannot pass the limit.
- **What visitors see:** a "🎯 63 left" badge on the card; in the viewer a progress bar, "37 of 100 claimed · 63 left"
  and how to get it. In WhatsApp mode a **📲 Book my spot on WhatsApp** button opens the shop's WhatsApp number (else
  its phone) with the offer named. When every spot is taken the offer shows "🎯 All 100 claimed" (state `sold_out`),
  is dimmed, sorts after open offers and leaves the **Live now** tab.
- **Data:** `offers.redeem_limit|redeem_mode|redeem_count` and `offer_redemptions` (mobile, optional email, who added
  it). Entries are deleted with the offer (ended offers after 7 days) and cleared when an ended offer is posted again
  with **Run again**, which starts a new round.
- Endpoints: `GET|POST /offers/owner/offers/{id}/redemptions` (`{mobile, email}` or `{code}`; `?q=` last digits), `DELETE /offers/owner/redemptions/{id}`, customer `POST /offers/{id}/redeem-code` (see WhatsApp-verified mobiles below).
  `POST` is limited to 300 per hour per owner (`offer-redeem`).

## WhatsApp-verified mobiles (migration 050)

Many people cannot use Gmail, and typed mobiles let people cheat (someone else's number on a loyalty card, many draw
entries, fake free-offer shops). With **Continue with WhatsApp** ([sign-in](01-auth-onboarding.md)) every account can
have a WhatsApp-verified mobile; Google users verify theirs once with **Verify your WhatsApp number**. All of this is
on only while WhatsApp sign-in is set up (`Settings.whatsapp_signin`); before that the old typed-mobile behaviour stays.

- **One rule, one status:** endpoints that need a verified number answer **428** ("Verify your WhatsApp number…").
  `api()` in offers.js then opens the WhatsApp dialog (sign-in when signed out, number check for Google users) and
  retries the request once.
- **Loyalty card:** the card uses the account's verified number; the form no longer asks for a mobile.
- **Lucky draw:** an entry (rating + review + bill number on the table QR) uses the signed-in customer's verified
  number. Reviews without a draw entry still need no login.
- **First N customers – claim codes:** the customer taps **🎯 Get my code** (`POST /offers/{id}/redeem-code`) and gets a
  6-digit code tied to their verified number (the same code every time; one per account and per number per offer).
  In WhatsApp mode **📲 Book my spot** sends the code to the shop. The owner types the code in **🎯 Customers** to
  confirm it (+1); rows confirmed by code show "✅ code". Unused codes do not count. Owners can still add a customer
  by mobile for people without a phone.
- **✅ Verified shop:** `offer_shops.phone_verified_at` is set while the shop's phone or WhatsApp is its owner's
  verified number (checked when the owner saves the shop or opens the Owners tab), and cleared when those numbers
  change. The badge shows on shop cards, the shop page and the offer viewer. Owners see "✅ Verify my WhatsApp" until
  then. **Free offers need a verified shop** (they are counted by shop phone); paid offers do not. Admins acting for
  an owner are not checked. Admin (document) verification is in the [backlog](10-backlog.md).

## Analytics (migration 051)

- **How counts are collected:** the page reports cards seen (once per browser session), offers opened, shares, shop visits, calls, WhatsApp, directions, orders and QR scans, plus the visitor's PIN code if they chose one. The API adds them up in memory (`analytics.py`, bounded to 50,000 keys) and writes them every 20 s as a few batched statements (`analytics_service.flush`), and once more on shutdown. A counter request never touches the database, so a busy offer cannot queue on its own row. A crash loses at most ~20 s of counts. The running totals on offers and shops still go up as before.
- **Privacy:** no visitor ids, IPs or devices are stored — only the postal district (first 3 PIN digits) and the India hour. Search-box entries with 4 or more digits in a row (phone numbers, PIN codes) are not stored.
- **Shop owner — 📊 Analytics** (in the sticky shop bar, for each shop; admins can open it for any shop):
  - Last 7 / 30 / 90 days: card views, offers opened, shop page visits, and calls + WhatsApp + directions, each with ▲/▼ against the previous period.
  - **Day by day** chart (views, opens, contacts line), **From a glance to a customer** funnel (seen → opened → visited shop → contacted, with step percentages), **When people look** (India hours, busiest 2 hours highlighted) and **Where your viewers are** (postal districts named from the India Post directory).
  - **Every offer's results:** running, turned off, ended and **deleted** offers with views, opens, open rate, likes, shares and first-N claims, plus views/opens in the chosen period; the best offer of the period is marked. When an offer is deleted (by the owner or the 7-day cleanup) its totals are copied to `offer_results` first.
- **Admin — `ADMIN_PATH/offers` → 📊 Analytics** (`?tab=analytics`): feed visits, card views, opens, shop visits, contacts, shares, open rate, shops with visitors, new shops and offers (vs the previous period); traffic chart; visits by India hour; categories; the 15 most opened and most viewed offers; top shops (contacts weigh most); what people search, product types, category chips and tabs; where visitors are (chosen area) and where offer viewers are.
- **Kept for** 400 days (daily rows) and 2 years (offer results), removed by the hourly cleanup.
- Endpoints: `GET /offers/owner/shops/{id}/analytics?days=7|30|90`, `GET /admin/offers/analytics?days=7|30|90`. `POST /offers/events` and `/offers/shops/{code}/events` accept an optional `near` PIN code.

## Shop owner bar and poster shortcut

- The section tabs (Offers · Shops & menus · Offer videos | **For shops**: Shop owners · Create poster) stay under the
  header while scrolling on desktop (phones keep the bottom tab bar); the owner tabs are a separate gold group so
  shoppers and shop owners each find their part. Owners who already have a shop see it first; the pitch and pricing
  fold into "How RightOffers works & pricing".
- Each shop on the **Shop owners** tab starts with a bar (shop name, **+ New offer poster**, **📊 Analytics**, **🎨 Poster maker**) that stays under the top bar while scrolling through that shop; on phones the buttons scroll sideways.
- **🎨 Poster maker** on a shop now has **📣 Use for new offer**: the poster becomes the first image of a New offer form with the title, discount, details, coupon and end date filled in — no download and upload again. **Download** still works for printing or WhatsApp status.

## API (`/api/v1/offers`)

| Method & path | Auth | Purpose |
|---|---|---|
| `GET /config` | – | Prices, limits, categories, festivals, product types per category |
| `GET ?tab=&near=&near_city=&category=&product=&q=&shop=&page=` | – | Live offers feed (`product`: a product type or owner tag, e.g. `biryani`) |
| `GET /o/{code}` · `GET /posters/{id}?size=full\|thumb` | – | Offer detail · poster image (cached 1 day) |
| `GET /shops` · `GET /shops/{code}` · `GET /menu/{id}` | – | Directory · shop page · menu file |
| `POST /events` · `POST /shops/{code}/events` | – | View/share/click and view/call/whatsapp/maps/share counters |
| `GET /votes?ids=` · `PUT /{id}/vote` · `POST /{id}/report` · `PUT /member` | Google | My votes · vote · report · optional mobile number |
| `GET /owner` · `POST/PUT /owner/shops[/{id}]` | Google | Dashboard · shop |
| `POST /owner/shops/{id}/offers` · `PUT/DELETE /owner/offers/{id}` · `POST /owner/offers/{id}/relaunch` · `PUT /owner/offers/{id}/today` | Google | Posters, daily hours (`open_time`/`close_time`) and today's status |
| `POST /owner/shops/{id}/menu` (base64 image) · `POST /owner/shops/{id}/menu/pdf` (raw PDF body) · `DELETE /owner/menu/{id}` | Google | Menu card |
| `POST /owner/packs/order` · `POST /owner/packs/verify` | Google | Razorpay Standard Checkout. The `order.paid` webhook (`notes.rightconnect_offer_pack_id`) activates packs if the browser closes. |
| `GET /spotlight` · `GET /videos` · `GET /video-covers/{id}` · `POST /videos/{id}/play` | – | Big banner · live offer videos · cover · play counter |
| `POST /owner/shops/{id}/videos` · `PUT/DELETE /owner/videos/{id}` | Google | Offer videos (3 per pack) |
| `POST /owner/offers/{id}/images` · `DELETE /owner/offers/{id}/images/{cover\|image id}` · `PUT /owner/offers/{id}/pause` · `GET /offer-images/{id}` | Google | Swipe images (max 3) · turn off/on · image file |
| `GET /qr/{code}` · `POST /qr/{code}/reviews` (optional `bill_no`, `mobile`, `consent`) · `GET /m/{code}` (site root) | – | Table QR page (menu, running draw, last winner) · private review that can also enter the draw and join the customer list · printed QR link |
| `POST /owner/shops/{id}/draws` · `GET /owner/draws/{id}/entries?page=` · `POST /owner/draws/{id}/pick[?redraw=true]` · `POST /owner/draws/{id}/cancel` | Google | Start draw · entries (masked) · pick / re-pick winner · cancel |
| `GET /owner/shops/{id}/contacts?page=&export=` · `DELETE /owner/contacts/{id}` | Google | Customer list (full mobiles, consented) · CSV export · remove |
| `POST /owner/shops/{id}/qr/trial` · `GET /owner/shops/{id}/reviews?page=` · `DELETE /owner/reviews/{id}` | Google | QR trial · owner's reviews · delete review. Buy the plan with `POST /owner/packs/order` `kind: "qr"` |
| `POST /owner/shops/{id}/packs/grant` (`kind: posters\|qr`) · `POST /owner/offers/{id}/banners` · `DELETE /owner/banners/{id}` | Platform admin | Give pack or QR plan (offline payment) · paid PIN-code banner |
| `/api/v1/admin/offers` (`GET`, `GET /summary`, `GET /{id}/poster`, `GET /{id}/reports`, `POST /{id}/status`, `POST /shops/{id}/status`) | Platform admin | Moderation |

Rate limits (`app/core/protection.py`): counters 60/min per IP (instead of the general write limits), poster/cover/menu images 600/min per IP (outside the general 300/min API limit), votes 60 per 10 min per user, reports 10/hour, reviews (and draw entries) 20/hour per IP, uploads 30/hour, checkout 20 per 10 min. Hitting the counter or image limit only answers 429; it never counts toward an IP ban, because many shoppers can share one mobile-carrier IP.

## Code

- Backend: [`backend/app/features/offers/`](../../backend/app/features/offers/):
  - `rules.py`: standard-library rules (abuse filter, phone/link/coupon checks, image sniffing, dates, slots, trending, boosts).
  - `service.py`: database work.
  - `payments.py`: Razorpay.
  - `moderation.py`: optional poster check.
  - `share.py`: `/o/`, `/s/`, `/m/` (table QR) preview pages.
  - `maintenance.py`: hourly cleanup.
- Models: [`backend/app/models/offer.py`](../../backend/app/models/offer.py). Migrations: [`038_local_offers.sql`](../../db/migrations/038_local_offers.sql), [`039_offer_daily_status.sql`](../../db/migrations/039_offer_daily_status.sql) [`040_offer_admin_videos_banners.sql`](../../db/migrations/040_offer_admin_videos_banners.sql) [`041_offer_images_pause.sql`](../../db/migrations/041_offer_images_pause.sql) [`042_offer_free_publishes.sql`](../../db/migrations/042_offer_free_publishes.sql) [`043_offer_qr_reviews.sql`](../../db/migrations/043_offer_qr_reviews.sql) [`044_offer_lucky_draw.sql`](../../db/migrations/044_offer_lucky_draw.sql) and [`045_offer_review_draw_contacts.sql`](../../db/migrations/045_offer_review_draw_contacts.sql) (all in `db/schema/50_offers.sql`, built into `db/schema.sql`).
- Frontend: [`frontend/pages/offers.html`](../../frontend/pages/offers.html) and [`frontend/assets/offers.js`](../../frontend/assets/offers.js). Admin: [`backend/admin/offers.html`](../../backend/admin/offers.html).
- Tests: `PYTHONPATH=backend python3 -B -m unittest discover -s backend/tests -p 'test_offers.py' -v`. These are standard-library only and cover the rules, the rate limits, and migration/schema/ORM agreement.
- End-to-end (Playwright, Node and Python, by role: customer, shop owner, admin, plus live API/security checks): [`e2e/README.md`](../../e2e/README.md).

## App notifications (migration 046)

- The RightOffers Android app sends a daily "🔥 N new offers near you today" notification (9:00 AM India time,
  `PUSH_DIGEST_HOUR_IST`) to each postal district (first 3 PIN digits) with offers that started in the last 24 hours,
  naming up to two shops. Admins send announcements to everyone or one district from the moderation console.
- Firebase Cloud Messaging topics (`everyone`, `area-636`): the app joins them from the area picked on the site
  (`location.js` fires `rc-place-change`; the app bridge forwards it). No device tokens or locations are stored.
- Code: [`backend/app/features/notifications/`](../../backend/app/features/notifications/) (`rules.py` standard-library
  rules, `fcm.py` sender, `service.py`, `digest.py` loop, `router.py` → `GET /api/v1/admin/notifications/status`,
  `POST /api/v1/admin/notifications/broadcast`). Table `push_digest_runs` ([`046_push_digest_runs.sql`](../../db/migrations/046_push_digest_runs.sql),
  `db/schema/60_notifications.sql`). Android: `Push.kt`, `PushService.kt`. Setup: [android/README.md](../../android/README.md#notifications-setup-one-time-about-15-minutes).
- Tests: `python3 -B -m unittest discover -s backend/tests -p 'test_notifications.py' -v`.

## Not done / next

- No end-to-end test with FastAPI + PostgreSQL + Razorpay yet. Run the release checks in [DEPLOYMENT.md](../DEPLOYMENT.md#5-check-after-go-live).
- Festival offers use a fixed festival list. A dated "festival season" banner is still to be built.
- Optional mobile numbers are stored but no offer alerts are sent yet (needs WhatsApp/SMS provider).
- Lucky draw winners are not sent an SMS/WhatsApp automatically; the owner calls them.
- Analytics counts are per API instance in memory until flushed (additive, so several instances are fine); there is no per-visitor de-duplication beyond the browser session.
