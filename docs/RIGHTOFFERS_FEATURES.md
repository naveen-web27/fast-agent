# RightOffers — all features

RightOffers (rightoffers.in, also `/pages/offers.html` on rightconnect.app and the RightOffers Android app) shows
**today's offers from shops near you**, found by PIN code, without login. Shop owners post offer posters, menus and
videos; customers browse, call, WhatsApp, order and collect loyalty rewards.

Status: ✅ Live · ⏳ Built, waiting for Meta business verification · 🔜 Planned.
Technical details for every item: [features/15-oor-offers.md](features/15-oor-offers.md). Sign-in:
[features/01-auth-onboarding.md](features/01-auth-onboarding.md). WhatsApp setup: [WHATSAPP_SETUP.md](WHATSAPP_SETUP.md).

## Pricing (shop owners)

| Plan | Price | What you get |
|---|---|---|
| First offers | Free | First 3 offers, one at a time, 15 days each, with a results card (views, calls, likes, shares) |
| Offer pack | ₹99 / 30 days | 1 offer card (up to 3 swipe images) + 3 offer videos; menu card unlocked |
| Extend an offer | ₹99 | The same offer runs 30 more days (likes and views kept) |
| Boost | ₹49 / 3 days | Offer shown first in its area |
| Table QR plan | ₹99 / 90 days (30-day free trial) | Private reviews, lucky draws, customer list, loyalty cards |
| Big banner | Set by admin | Paid "Sponsored" banner for a PIN code |

No monthly fee and no auto-renewal. Prices are settings (see [DEPLOYMENT.md](DEPLOYMENT.md)).

## For customers

| Feature | What it does | Status |
|---|---|---|
| Offers feed | Nearest shops first; tabs Trending, Live now, New, Ending soon, Most liked, Festival; big banner and scrolling ticker | ✅ |
| Location | Pick an area or PIN code once; the title becomes "Namma \<town\>-la Offers" | ✅ |
| Filters | Category chips, product types (e.g. Biryani, Grill), search box | ✅ |
| **Deal types** | Buy 1 Get 1, Buy 2 Get 1, buy more get free, % off, flat ₹ off, combo, free gift, special price; **10% / 25% / 50%+ off** filters. Types picked by the owner show as is; detected ones say **AUTO** and "may not be exact" | ✅ |
| Offer viewer | Swipe images, coupon copy, countdown for offers ending today, live/closed state, video, product tags, share, report | ✅ |
| Likes, dislikes, reports | Sign-in needed; 3 reports hide an offer for admin review | ✅ |
| Shops & menus | Directory and shop page: call, WhatsApp, directions, menu (photos or PDF), videos, order online | ✅ |
| **Shop ratings** | ★ average from table-QR reviews, only when the owner chooses to show it (3+ reviews); **⭐ 4+ rated** filter | ✅ |
| ✅ Verified shop | The shop's number is its owner's WhatsApp-verified mobile | ✅ |
| Order on WhatsApp | Pick up, home delivery or table booking message to the shop; 0% commission | ✅ |
| First N customers | "First 100 customers" offers with spots left; claim code for WhatsApp-verified customers | ✅ |
| Loyalty cards | Per-visit or per-spend cards with rewards; **My loyalty cards** page with history | ✅ |
| Table QR (in the shop) | Menu, private rating & review, lucky draw entry, opt-in to the shop's customer list | ✅ |
| **💬 Ask us assistant** | Chat on the site/app: offers by area, product, deal, a shop's menu; "talk to our team" on WhatsApp | ✅ |
| **WhatsApp chatbot** | Message +91 63747 09647: `hi`, a PIN/area, `biryani`, `buy 1 get 1`, `menu <shop>`, `send me offers`, `STOP` | ✅ |
| Continue with WhatsApp (login) | Sign in with a 6-digit code on WhatsApp (own server, no password) | ⏳ needs the approved login template |
| Weekly offer messages | "🔥 N new offers near you this week" on WhatsApp for people who asked | ⏳ needs the approved marketing template |
| App notifications | Android daily "new offers near you" | ✅ (when Firebase is set) |
| Dark mode, install as app | 🌙 Night theme; Android app from Play Store | ✅ |
| Account | Avatar menu (signed in with Google/WhatsApp), delete-account page, privacy, terms, refunds | ✅ |

## For shop owners ("For shops" → Shop owners)

| Feature | What it does | Status |
|---|---|---|
| Add shops | Up to 5 shops per account: contact, address, PIN code, maps, order link, opening details | ✅ |
| Post offers | Up to 3 swipe images, title, discount, details, coupon, end date (≤30 days), daily hours, festival, product types | ✅ |
| **Deal type & discount %** | Pick the deal type (or let it be detected); shown first to shoppers | ✅ |
| Poster maker | Make a poster in the browser (6 styles, photo or icon) or with a ready ChatGPT/Gemini prompt; **📣 Use for new offer** puts it straight into a new offer (no download/upload) | ✅ |
| Free "Create poster" page | Anyone can make a poster; publishing needs sign-in | ✅ |
| Pay at publish | Fill everything first, see the card as shoppers will, then pay ₹99 (or use a free offer) | ✅ |
| Manage offers | Edit, turn off/on, run again, delete, add/remove images, today's status (out of stock, crowded, starts at…), boost, extend | ✅ |
| Offer videos | YouTube Shorts / Instagram Reels links, with plays, likes, shares | ✅ |
| Menu card | Up to 6 photos or a PDF (big PDFs shrunk in the browser) | ✅ |
| Sticky shop bar | New offer · 📊 Analytics · 🎨 Poster maker stay visible while scrolling | ✅ |
| **📊 Analytics** | Last 7/30/90 days: card views, opens, shop visits, calls/WhatsApp/directions (vs previous period), daily chart, funnel, busiest hours, viewer areas, every offer's results (running and past) | ✅ |
| Table QR | Printable QR card (PNG/PDF), scan count, private reviews with rating summary | ✅ |
| Show my star rating | Optional public average stars (review text stays private) | ✅ |
| Lucky draw | Prize draw from reviews with bill number + mobile; random winner; call winner | ✅ |
| Customer list | Consented mobiles from the table QR; WhatsApp/call; CSV export | ✅ |
| Loyalty cards | Set rewards; add visits or bill amounts at the counter; give rewards; undo within 24 h | ✅ |
| First N customers | Limit an offer to the first N; confirm customers by mobile or claim code | ✅ |
| WhatsApp `stats` | Send `stats` from the shop's number to the bot for today's numbers | ✅ |

## For the RightOffers team (admin, `ADMIN_PATH/offers`)

| Feature | What it does | Status |
|---|---|---|
| 🛡️ Moderation | Needs-review list (hidden, reported, disliked, image-check errors), reports, hide/restore offers and shops, 30-day revenue | ✅ |
| Manage any shop | Add a shop for an owner's Gmail, edit posters/menus/videos, give packs paid offline, paid big banners | ✅ |
| 📊 Analytics | Traffic trend, visits by hour, top offers and shops, categories, searches, product and deal taps, visitor areas | ✅ |
| 📣 Marketing | Who opted in per area, preview, send weekly offer messages, past sends | ⏳ sending needs the approved template (screen works now) |
| App notifications | Broadcast to every app or one PIN district; daily digest status | ✅ |

## Trust, safety and scale

- **Moderation:** abuse-word filter (English, Tamil, Tanglish), optional AI image check, report threshold, admin review.
- **Verification:** ✅ Verified shop; WhatsApp-verified mobiles for loyalty cards, lucky draws, claim codes and free offers
  (when WhatsApp login is on).
- **Protection:** per-visitor rate limits, scanner blocking, upload size limits, security headers; database locked to the
  server (row-level security); Meta-signed webhooks only.
- **Privacy:** analytics keep only the postal district and hour (no visitor ids); reviews are private; offer messages only
  to people who asked, with STOP.
- **Scale:** view/click counters are added up in memory and saved every ~20 seconds; posters are cached; feed queries use
  indexes. Recommended: Render Starter+, Supabase Pro, Cloudflare in front ([DEPLOYMENT.md](DEPLOYMENT.md)).

## Waiting / next

| Item | Needs |
|---|---|
| WhatsApp login codes | Meta business verification → Authentication template → `WHATSAPP_OTP_TEMPLATE` ([WHATSAPP_SETUP.md](WHATSAPP_SETUP.md#part-3--login-codes-after-business-verification)) |
| Weekly offer messages | Meta business verification → Marketing template → `WHATSAPP_MARKETING_TEMPLATE` ([WHATSAPP_SETUP.md](WHATSAPP_SETUP.md#part-4--weekly-offer-messages-after-business-verification)) |
| 🔜 Tamil replies in the chatbot | Planned |
| 🔜 AI answers for free-text chat | Planned (rule-based bot first) |
| 🔜 Google sign-in on the own server (RightOffers name on the Google screen) | Planned; Google brand review |
| 🔜 Offer alerts by SMS, festival season banners, automatic winner messages | Backlog ([features/15-oor-offers.md](features/15-oor-offers.md#not-done--next)) |
