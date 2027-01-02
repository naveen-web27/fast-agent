git # Deploying RightConnect (dev and production)

Two separate environments, each with its own Render service and Supabase project:

| | Dev (existing) | Production (new) |
|---|---|---|
| Render service | `rightconnect-staging`, Oregon | new service, **Singapore** |
| Supabase project | current project, `ap-northeast-1` (Tokyo) | new project, **`ap-southeast-1` (Singapore)** |
| Data | test data, `db/seed.sql` allowed | real users only, never run `seed.sql` |
| Razorpay | Test mode keys | Live mode keys |

## Why region matters

Every API call does 5–15 database queries, each costing at least one network round trip between Render and Supabase.

| Setup | Server ↔ DB round trip | Opening a chat |
|---|---|---|
| Render Oregon + Supabase Tokyo (dev today) | ~170 ms | ~3.5 s |
| Render Singapore + Supabase Singapore (prod) | ~1–2 ms | < 0.5 s |

Users are in India, so Singapore is also the closest region to them (~50 ms vs ~250 ms to Oregon). **Render and Supabase must always be in the same region.** Neither can change region later; a move means a new service/project.

---

## 1. Supabase (production project)

1. **New project** → Region **Southeast Asia (Singapore) – ap-southeast-1**. Save the database password in a password manager.
   - Plan: Free works, but free projects **pause after 7 days without traffic** and have no daily backups. Use **Pro** for production.
2. **Create the schema** (SQL Editor → New query):
   1. Paste and run all of `db/schema.sql`. It contains the current schema through the latest migration (044), including RLS and image storage, so no migration files are needed on a new database. It is generated from the area files in `db/schema/` (see **Database changes** below).
   2. Do **not** run `db/seed.sql` (demo profiles and fake reviews).
3. **Connection string** (Project Settings → Database → Connection string → **Session pooler**):
   - Use the **session pooler, port `5432`**: `postgresql://postgres.<ref>:<password>@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres`
   - Do not use the direct `db.<ref>.supabase.co` host (IPv6-only, Render cannot reach it).
   - Session mode allows `DB_STATEMENT_CACHE=true` (one round trip per query instead of two).
4. **Authentication → Providers → Google**: enable, paste the Google OAuth Client ID and Secret.
   - In **Google Cloud Console → APIs & Services → Credentials → your OAuth client → Authorized redirect URIs**, add the new project's callback: `https://<new-ref>.supabase.co/auth/v1/callback`.
   - **OAuth consent screen**: status **In production** (not Testing), app name/logo/privacy URL filled in, or only test users can sign in.
5. **Authentication → URL Configuration**:
   - Site URL: `https://rightconnect.app` (your production domain).
   - Redirect URLs: one wildcard per origin so every page can return to itself after Google sign-in: `https://rightconnect.app/**` (dev: `https://whatsapp-agent-x3u6.onrender.com/**`; local: `http://127.0.0.1:8000/**`).
6. **Authentication → Sessions**: leave **Time-box user sessions** and **Inactivity timeout** off (otherwise users must sign in with Google again).
7. **Project Settings → API**: copy the **Project URL** and the **publishable (anon) key** for Render.

## 2. Render (production web service)

1. **New → Web Service** → connect the same GitHub repo.
   - Name: `rightconnect-prod` · **Region: Singapore** · Branch: `production` (see section 6) · Runtime: Python.
   - Build command: `pip install -r backend/requirements.txt`
   - Start command: `uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT --no-server-header`
   - **Health check path**: `/api/v1/health`
   - Plan: **Starter or higher**. The free plan sleeps after 15 minutes idle and the next visitor waits 30–60 s.
2. **Environment variables**:

| Key | Production value |
|---|---|
| `PYTHON_VERSION` | `3.12.8` |
| `DATABASE_URL` | session pooler URL from Supabase step 3 (port 5432) |
| `DB_STATEMENT_CACHE` | `true` (only because the URL uses port 5432; keep `false` on 6543) |
| `SUPABASE_URL` | `https://<new-ref>.supabase.co` |
| `SUPABASE_PUBLISHABLE_KEY` | publishable/anon key of the new project |
| `CORS_ORIGINS` | `https://rightconnect.app` (plus the onrender.com URL while testing) |
| `APP_BASE_URL` | `https://rightconnect.app` (no trailing slash) |
| `RESEND_API_KEY` | Resend API key (company email verification codes) |
| `RESEND_FROM_EMAIL` | `RightConnect <no-reply@rightconnect.app>` (domain verified in Resend) |
| `AUTH_TOKEN_SECRET` | WhatsApp sign-in (runs on this API, not Supabase): at least 32 random characters that sign sign-in tokens, e.g. `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`. Different per environment; never share or commit it. To rotate: set `new|old`, redeploy, remove `old` after 1 hour. Changing it without `|old` signs every WhatsApp user out |
| `WHATSAPP_APP_SECRET` / `WHATSAPP_VERIFY_TOKEN` | WhatsApp chatbot (works before business verification): the Meta app's **App secret** (App settings → Basic) that signs webhook calls, and a random verify token of 16+ characters you type into Meta's Callback URL form. With `WHATSAPP_TOKEN` + `WHATSAPP_PHONE_NUMBER_ID` these switch the bot on |
| `WHATSAPP_MARKETING_TEMPLATE` / `WHATSAPP_MARKETING_LANGUAGE` | Weekly offer messages (admin **📣 Marketing**): the approved **Marketing** template's name and language (default `en_US`). Empty = sending off (needs Meta business verification first) |
| `WHATSAPP_DAILY_CODE_LIMIT` | optional, default `2000`: most WhatsApp sign-in codes sent per day in total (cost cap) |
| `WHATSAPP_API_VERSION` | optional, default `v25.0`: Graph API version for WhatsApp calls (match the version in WhatsApp → API Setup's code sample) |
| `WHATSAPP_TOKEN` / `WHATSAPP_PHONE_NUMBER_ID` | WhatsApp sign-in: permanent System User token and the Cloud API phone number ID of the dedicated sign-in number (section 3) |
| `WHATSAPP_OTP_TEMPLATE` / `WHATSAPP_OTP_LANGUAGE` | WhatsApp sign-in: approved **Authentication** template name (e.g. `rightoffers_login_code`) and its language (`en`). WhatsApp sign-in and every "verified mobile" rule stay off until all of `AUTH_TOKEN_SECRET`, `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID` and `WHATSAPP_OTP_TEMPLATE` are set |
| `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` | **Live** keys |
| `RAZORPAY_WEBHOOK_SECRET` | secret of the live webhook (section 3), different from dev |
| `RAZORPAY_PRO_AMOUNT_PAISE` / `RAZORPAY_ENTERPRISE_AMOUNT_PAISE` | prices in paise, e.g. `49900` = ₹499 |
| `RAZORPAY_KATTAM_REPORT_AMOUNT_PAISE` | optional, one-time Kattam porutham PDF price; default `9900` = ₹99 |
| `RAZORPAY_PORUTHAM_PACK_AMOUNT_PAISE` / `PORUTHAM_PACK_REPORTS` / `PORUTHAM_PACK_DAYS` | optional porutham/jathagam pack; defaults `29900` (₹299), `20` reports, `90` days |
| `RAZORPAY_OFFER_PACK_AMOUNT_PAISE` / `OFFER_PACK_POSTERS` / `OFFER_PACK_DAYS` | optional Namma Ooru Offers pack; defaults `9900` (₹99), `1` offer card (up to 3 images each), `30` days |
| `RAZORPAY_OFFER_BOOST_AMOUNT_PAISE` / `OFFER_BOOST_DAYS` | optional offer boost; defaults `4900` (₹49), `3` days |
| `RAZORPAY_OFFER_QR_AMOUNT_PAISE` / `OFFER_QR_DAYS` / `OFFER_QR_TRIAL_DAYS` | optional Namma Ooru Offers table-QR plan (private reviews); defaults `9900` (₹99), `90` days, `30` free trial days once per shop phone / owner account |
| `OFFER_FREE_PUBLISHES` / `OFFER_FREE_DAYS` / `OFFER_FREE_VIDEOS` | optional Namma Ooru Offers free offers; defaults `3` free offers per shop phone or owner account (one at a time), `15` days, `1` video. `0` turns free offers off |
| `OFFER_PACK_VIDEOS` / `OFFER_SPOTLIGHT_SIZE` | optional; defaults `3` live videos per pack, `5` big-banner slides |
| `OFFER_DEFAULT_DAYS` / `OFFER_MAX_DAYS` / `OFFER_REPORT_HIDE_THRESHOLD` | optional; defaults `15`, `30`, `3` reports |
| `OFFER_BLOCKED_WORDS` | optional comma-separated words blocked in offer text, on top of the built-in list |
| `OFFER_MODERATION_API_KEY` | optional OpenAI API key for the free poster image check (`omni-moderation-latest`); unset = check skipped, reports still hide posters |
| `PORUTHAM_HISTORY_LIMIT` / `PORUTHAM_ADMIN_HISTORY_LIMIT` | optional saved results per account; defaults `30` / `200` |
| `ADMIN_PATH` | long random path, e.g. `/ops-8f2k9q` |
| `ADMIN_BASIC_USER` / `ADMIN_BASIC_PASSWORD` | strong, unique credentials |
| `ADMIN_EMAILS` | comma-separated emails allowed to use the admin APIs |
| `ANDROID_PACKAGE_NAME` | `app.rightconnect.twa` |
| `ANDROID_SHA256_FINGERPRINTS` | from Play Console → App signing (comma-separated) |
| `TRUSTED_PROXY_HOPS` | optional, default `1` (Render's proxy). Set `2` only if you put Cloudflare (proxied) in front of Render; never `0` on Render, or every visitor shares one rate limit. |
| `RATE_LIMITS_ENABLED` | optional, default `true`; `false` is an emergency switch if legitimate users are being blocked |
| `OFFERS_DOMAINS` | optional, e.g. `rightoffers.in,www.rightoffers.in`: these domains open RightOffers (the offers page) at `/`, and share links / WhatsApp previews made there use that domain. Keep `APP_BASE_URL` on the RightConnect domain (Razorpay checks it) |
| `FIREBASE_SERVICE_ACCOUNT` | optional, secret: Firebase service-account JSON (or base64 of it) for RightOffers app notifications. Empty = off. Setup: [android/README.md](../android/README.md#notifications-setup-one-time-about-15-minutes) |
| `PUSH_DIGEST_HOUR_IST` | optional, default `9`: India hour of the daily "new offers near you" app notification |
| `MAX_REQUEST_BODY_BYTES` | optional, default `1048576` (1 MB); images go straight to Supabase Storage, so API bodies are small. Only the Namma Ooru Offers menu PDF upload (`POST /api/v1/offers/owner/shops/{id}/menu/pdf`) may send up to 2 MB |
| `API_DOCS_ENABLED` | leave unset (`false`) in production so `/docs` and `/openapi.json` don't list every endpoint |

3. **Custom domain** (Settings → Custom Domains): add `rightconnect.app`, create the DNS records Render shows, wait for the certificate. Move the domain off the old service first if it is attached there.

## 3. Third-party settings

- **WhatsApp sign-in (Meta only, one-time, about an hour plus Meta's review):** the API makes, sends and checks the
  6-digit code itself and issues its own session (no Supabase Auth, no hook). Use a **new dedicated number** (a fresh
  SIM that is not on any WhatsApp app); your support number stays in the WhatsApp Business app.
  1. **Meta:** business.facebook.com → verify the business (Business Settings → Security Center). developers.facebook.com →
     Create app → type **Business** → add **WhatsApp**. WhatsApp → API Setup → **Add phone number** → the new SIM →
     verify by SMS/call. Set the display name `RightOffers` (Meta reviews it). **Configure Webhooks is not needed**
     (nothing comes back from Meta); leave it empty. App settings → Basic → privacy policy
     `https://rightconnect.app/pages/privacy.html`, then switch the app to **Live**.
  2. **Template:** WhatsApp Manager → Message templates → Create → category **Authentication** → name
     `rightoffers_login_code`, language English (`en`) → **Copy code** button, tick the security recommendation, code
     expires in 10 minutes → submit. Authentication templates are usually approved within minutes.
  3. **Token:** Business Settings → Users → System users → Add (Admin) → Assign assets: the app and the WhatsApp account
     (full control) → Generate token with `whatsapp_business_messaging` and `whatsapp_business_management`, no expiry.
     Put it in `WHATSAPP_TOKEN`; the **Phone number ID** (API Setup) goes in `WHATSAPP_PHONE_NUMBER_ID`.
  4. **Payment:** WhatsApp Manager → Payment methods → add a card ("Add payment to send business-initiated messages").
     Authentication messages are charged per message at Meta's India authentication rate. The API caps codes per number
     (1 per 30 s, 5/hour, 10/day), per IP and per day (`WHATSAPP_DAILY_CODE_LIMIT`).
  5. Apply migration `052_server_auth.sql` (dev first, then production).
  6. Render: set `AUTH_TOKEN_SECRET` (new random value per environment), `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`,
     `WHATSAPP_OTP_TEMPLATE=rightoffers_login_code`, `WHATSAPP_OTP_LANGUAGE=en`; redeploy.
     `GET /api/v1/auth/provider-config` then shows `"whatsapp_signin": true`.
     Test: RightOffers → Sign in → **Continue with WhatsApp** → your number → the code arrives on WhatsApp from RightOffers →
     enter it → signed in; reload (still signed in); Sign out. Check Render logs for `WhatsApp Cloud API refused` if it
     does not arrive (wrong template name/language, token without permissions, or no payment method). Supabase's Phone
     provider and Send SMS hook are not used; if you set them up earlier, turn the hook off.

- **WhatsApp chatbot (Meta webhook, about 15 minutes, no business verification needed):** customers message the
  RightOffers number (+91 63747 09647) and get offers, deals and shop menus back; replies within 24 hours are free.
  1. Render: set `WHATSAPP_APP_SECRET` (Meta app → App settings → Basic → App secret → Show) and `WHATSAPP_VERIFY_TOKEN`
     (`python3 -c "import secrets; print(secrets.token_urlsafe(24))"`), plus `WHATSAPP_TOKEN` and `WHATSAPP_PHONE_NUMBER_ID`;
     redeploy. Apply migration `054_whatsapp_bot.sql` first.
  2. Meta app → WhatsApp → **Configuration** → Webhook → **Edit**: Callback URL `https://<your site>/api/v1/whatsapp/webhook`,
     Verify token = `WHATSAPP_VERIFY_TOKEN` → **Verify and save**. Then under Webhook fields, **Subscribe** to `messages`.
  3. App settings → Basic: privacy policy `https://rightconnect.app/pages/privacy.html`, app icon and category; switch the
     app to **Live** (unpublished apps only get test webhooks).
  4. Test: from your phone send "hi" to +91 63747 09647 → welcome with buttons; "636101" → offers near there; "biryani";
     "buy 1 get 1"; "menu <shop name>"; from a shop's own number "stats"; "send me offers" then "STOP". Render logs show
     `Rejected WhatsApp webhook: bad signature` when the App secret is wrong, and `WhatsApp Cloud API refused a chatbot
     reply` with Meta's reason when a reply fails.
  5. The website's **💬 Ask us** button opens the same assistant (`POST /api/v1/offers/bot`) and needs no Meta setup.

- **Weekly offer messages (after Meta business verification):** WhatsApp Manager → Message templates → Create →
  category **Marketing**, name `rightoffers_weekly`, English (US). Body:
  `🔥 {{2}} new offers near {{1}} this week! Top pick: {{3}}. Tap See offers for all of them. Reply STOP to stop these messages.`
  (samples: Idappadi, 7, 25% OFF · Plum cake at Anbu Bakery). Buttons: **Visit website** "See offers" →
  `https://rightoffers.in/`, and Meta's **Marketing opt-out** quick reply ("Stop promotions"). When it is **Active**, set
  `WHATSAPP_MARKETING_TEMPLATE=rightoffers_weekly` in Render. Admin → `ADMIN_PATH/offers?tab=marketing` → pick an area →
  check the preview → **Send**. Each number gets at most one message every 6 days, only when its area has offers from the
  last 7 days; Meta charges per message.

- **Razorpay** (Live mode): Settings → Webhooks → add `https://rightconnect.app/api/v1/payments/webhook`, event `order.paid`, same secret as `RAZORPAY_WEBHOOK_SECRET`. Keep `payment_link.paid` subscribed for legacy links. Enable automatic payment capture and complete KYC before switching on live keys. Apply migration 017 to existing databases before deploying Standard Checkout. See [backend payment setup](../backend/README.md#payment-setup-and-testing).
- **Shared live Razorpay account (optional)**: dev can also use live keys, but dev payments charge real money. Create a second live webhook pointing to the dev service, with a different webhook secret. `APP_BASE_URL` must be unique and correct in each service: provider notes use it to route events to the owning environment. Refunds do not automatically revoke plan access.
- **Resend**: verify the `rightconnect.app` sending domain (SPF/DKIM DNS records).
- **Admin account**: after you sign up once on production, make yourself admin in the SQL Editor:
  `UPDATE users SET role = 'platform_admin' WHERE email = 'you@example.com';` and include that email in `ADMIN_EMAILS`. The console is at `https://rightconnect.app<ADMIN_PATH>`.
- **Android app (TWA)**: `https://rightconnect.app/.well-known/assetlinks.json` must list the fingerprint once `ANDROID_SHA256_FINGERPRINTS` is set.
- **RightOffers Android app (WebView, `android/`)**: add `in.rightoffers.app://**` to Supabase → Auth → URL Configuration → Redirect URLs in every project the app signs in against (prod, and dev if used). Without it, Google sign-in from the app falls back to the Site URL and opens the rightconnect.app marketplace in the sign-in tab instead of returning to the app. Build, signing and test steps: [android/README.md](../android/README.md).
- **RightOffers app notifications**: apply `046_push_digest_runs.sql` before deploying (the daily notification loop logs an error until it runs), then set `FIREBASE_SERVICE_ACCOUNT`. Test from the admin offers console → **📣 App notifications** with your own PIN code. Full setup: [android/README.md](../android/README.md#notifications-setup-one-time-about-15-minutes).

## 4. Moving existing data (optional)

Production normally starts empty. To copy real users from dev instead (needs `pg_dump`/`psql` 15+ locally; use the session pooler URLs, port 5432):

```bash
# 1. App data (public schema) – data only; the new project already has the schema.
pg_dump "$DEV_DB_URL" --data-only --schema=public --no-owner --disable-triggers -f public.sql
# 2. Logins, so existing users keep the same account ids.
pg_dump "$DEV_DB_URL" --data-only --table=auth.users --table=auth.identities --no-owner -f auth.sql
# 3. Load logins first, then app data.
psql "$PROD_DB_URL" -f auth.sql
psql "$PROD_DB_URL" -f public.sql
```

Afterwards everyone signs in once more (the new project issues new tokens). Remove seeded demo rows if dev ever ran `seed.sql`.

## 5. Check after go-live

- **Video showcases:** existing databases must apply `022_video_showcases.sql` before this release (dev first, then production). Confirm image-storage migration `018` is already applied. Test a free provider's third post is rejected, an active Pro/Enterprise profile can publish 10 but not 11, and customers/company staff cannot write. Check horizontal scrolling, View all pagination, Instagram manual cover upload, YouTube preview failure fallback, and editing/removal. See [showcase workflow and retention notes](features/02-discover-marketplace.md#video-showcases-november-2026).
- **Company claims:** existing databases must apply `023_company_claims.sql` before this release (dev first, then production); every endpoint that loads organizations fails until it runs. `RESEND_API_KEY` must be set for claim codes. Test: add a business from the admin console, confirm it shows "Unclaimed" in Discover and "Send request" is replaced by "Claim it", claim it with a second account, approve it in the Claims tab, then confirm the claimant can edit the profile and receive requests. See [claim workflow](features/06-company-features.md#unclaimed-listings--ownership-claims-november-2026).
- **Workforce hub:** existing databases must apply `024_workforce_hub.sql` (adds the `worker` user role and the worker, hire, review, experience and job tables, and lets the admin audit log record `organization` and `worker` actions; without it, adding a business, approving a company claim, and every admin worker action fail) before this release, dev first, then production. Test: sign up as a worker, set the light to busy with a date, add a past job against a company, confirm it as that company's admin and check the skill shows ✓ (only once the company is verified), send a hire request from another account, accept it and check phone numbers appear, mark it completed and leave a review, post a job and apply, and add a worker from the admin console and claim it with the code. See [workforce hub](features/12-workforce-hub.md).
- **Location (PIN codes):** apply `025_location_pincodes.sql` after 024 (dev first, then production); every endpoint that loads users, profiles, workers or jobs fails until it runs. Test: enter a PIN in Discover and check same-area, same-district and same-state profiles come first with badges, a profile without a PIN shows "Location not added", a provider without a PIN sees the "Location missing" alert, and signup requires a PIN for experts, companies and workers. See [location](features/13-location.md).
- **Direct contact:** apply `028_direct_contact.sql` (adds `show_contact` to workers and `contact_phone`/`show_contact` to job posts) before deploying. Test: with sharing on, a signed-in user taps Call/WhatsApp on a worker and a job card; with it off, no buttons show and the contact endpoint answers 403.
- **Worker links:** apply `029_worker_links.sql` (adds `access_key_hash`, `access_key_created_at` to `worker_profiles`) before deploying; worker endpoints fail until it runs. Test: in the admin console open Workers → **Worker link** on a worker, open the link on a phone, switch the light to busy, accept a hire request, then use **Connect Google account** and check the same profile (not a new one) appears under My work profile.
- **Worker contact log, limits and merge:** apply `030_worker_contact_views.sql` (adds `worker_profiles.contact_email` and the `worker_contact_views` table) before deploying; View contact and the admin Workers tab fail until it runs. Test: as a Free user tap **View contact** on a worker (shows phone, WhatsApp, email and "9 of 10 left today"), tap it again on the same worker (count unchanged), and check the worker sees you under **Who viewed your number**; report the view and find it under admin Workers → **Reported callers**; under **To merge**, merge an admin-added worker into a worker account with the same phone.
- **Expert/company View contact and work mode:** apply `031_profile_contact_and_work_mode.sql` (adds `profiles.contact_phone|contact_email|show_contact` (on by default), the `profile_contact_views` table, `worker_profiles.work_mode|preferred_location` and `job_posts.work_mode`) before deploying; marketplace and worker endpoints fail until it runs. Test: as a Free user tap **📇 Contact** on an expert card (phone, WhatsApp, email and the shared "N of 10 left today"), then **View contact** on a worker and check the count went down again; as the expert, open your profile and see yourself under **Who viewed your contact**; turn contact off in Edit profile and check the button disappears. Pick **Workers** and **Jobs** pills on Discover and check cards open workers.html. Post a Remote job and set Hybrid on a work profile and filter by them.
- **Worker pay range:** apply `027_worker_pay_range.sql` (adds `rate_max`, `rate_hidden` to `worker_profiles`) before deploying; worker endpoints fail until it runs. Test: save ₹500 to 1000 per day and see "₹500–1,000/day" on the card; tick *Hide my pay* and see "Pay: discuss" in another browser.
- **PIN code directory:** apply `026_pincode_directory.sql` after 025 (it enables `pg_trgm`), then restart or redeploy the API: it loads the bundled place names automatically when `pincode_areas` is empty (check the logs for "Loaded … PIN code areas"). To refresh the data manually: `PYTHONPATH=backend python3 db/scripts/import_pincodes.py`. Test: the location chip shows "Set your location"; typing "Edappadi" lists Idappadi 637101 and Edappadi taluk areas, "Salem" lists Salem district areas, picking one updates the chip and re-sorts results without leaving the page.
- `/` shows the public introduction for guests; a restored signed-in session continues to the marketplace. Direct marketplace, service, and authentication URLs still work.
- `/downloads/rightconnect.apk` downloads the Android TWA release, copied from `marketing/RightConnect - Google Play package/RightConnect.apk` (package `app.rightconnect.twa`), not the Median WebView APK. Replace it with signed TWA updates using the same signing identity. This package cannot update the separate Median app in place. Do not publish the source archive or signing material.
- **TWA domain verification:** set `ANDROID_PACKAGE_NAME=app.rightconnect.twa` and include the direct-download APK's certificate fingerprint in `ANDROID_SHA256_FINGERPRINTS`: `F6:2C:40:8D:D4:A9:F5:DA:7A:B6:31:A0:F0:7D:35:D9:7D:C1:EF:B2:49:F9:A3:15:71:93:09:6D:7E:E7:1E:3A`. Retain the Play App Signing fingerprint as a separate comma-separated entry so Play installs remain verified. On 2026-11-02 the production asset-links response listed only a different fingerprint; adding this APK's fingerprint remains a release prerequisite. Confirm `https://rightconnect.app/.well-known/assetlinks.json` returns both fingerprints, then test on Android. Without matching domain verification the app may open with browser UI instead of a trusted full-screen experience. Recheck the certificate whenever replacing the APK.
- On Android browsers, check the optional download suggestion; on iOS, check Safari Home Screen guidance. Dismiss the suggestion and confirm it stays dismissed after navigation/reload. Native/standalone app launches should not show it. Test APK installation and updates on a real Android device before sharing publicly.
- `https://rightconnect.app/api/v1/health` → `{"status":"ok"}`.
- `https://rightconnect.app/api/v1/health/db` responds in well under 300 ms (dev takes ~1.2 s).
- **Leads:** apply `032_leads.sql` (adds the `leads` table) before deploying; the admin Leads tab fails until it runs. Test: in the admin console open **Leads**, paste 3 rows copied from a Google Sheet (one with a phone already used by a RightConnect account), check the preview columns, import, and confirm that lead shows **✓ Profile** and the others **No profile yet**; paste again and check nothing is duplicated; click **WhatsApp** on a New lead (it becomes Contacted); **Download for Excel** and open the file.
- **Marketing leads:** apply `033_marketing_leads.sql` (adds `marketing_leads` and `marketing_lead_activities`) before deploying; the page fails until it runs. Test: open `ADMIN_PATH/marketing-leads` (or **Marketing leads ↗** in the admin console), add a lead with a number typed as `98765 43210`, tap **WhatsApp** (it opens with a message and the lead moves to Called), drag it to Interested, log a **Payment** of part of the quoted price (it becomes Converted and shows the pending amount), set a follow-up for today and check **Follow-ups**, then mark it Completed and save a rating. Open `/pages/digital-marketing.html` on a phone and a desktop and check the scroll animations and that every WhatsApp button opens `+91 63825 95243`.
- **Namma Ooru Offers pay at publish (no migration):** test on a phone with Razorpay test keys:
  1. With a shop that has no plan, tap **+ New offer poster**, add 2 images and the details, then **Publish**.
  2. Check the **Check your offer** preview, then **Pay ₹99 & publish** and pay.
  3. Check the offer goes live with both images, without filling anything again.
  4. Close the Razorpay window once and check **Pay** works again.
- **RightOffers domain (rightoffers.in):**
  1. Render (production service) → Settings → Custom Domains: add `rightoffers.in`. Render also adds `www.rightoffers.in`.
  2. Hostinger DNS for rightoffers.in: set the `@` **A** record to Render's IP (`216.24.57.1`, the same as rightconnect.app) and the `www` **CNAME** to the service's `*.onrender.com` host. Delete the old parking A record. Keep the MX/TXT email records.
  3. Wait for Render to show **Verified** and the certificate.
  4. Add `OFFERS_DOMAINS=rightoffers.in,www.rightoffers.in` and redeploy.
  5. Add `https://rightoffers.in/**` and `https://www.rightoffers.in/**` to Supabase → Auth → URL Configuration → Redirect URLs, and `rightoffers.in` to the Google OAuth consent screen's authorized domains.
  6. Check:
     - `https://rightoffers.in` opens the offers page.
     - Google sign-in returns to rightoffers.in.
     - A shared `/o/…` link from there previews with the rightoffers.in URL.
     - `https://rightconnect.app` still shows the RightConnect home.
- **Namma Ooru Offers WhatsApp orders + loyalty card:** apply `047_offer_orders_loyalty.sql` after 046 (adds order settings and the loyalty card to `offer_shops`, `offer_loyalty_cards` + `offer_loyalty_entries`, and video likes/shares: `offer_videos.like_count|share_count` + `offer_video_likes`) before deploying; every offers endpoint fails until it runs. Test:
  1. Open a shop page on a phone → **🛍️ Order on WhatsApp** → type an order → **Send on WhatsApp**: WhatsApp opens with the message to the shop's number. As the owner, turn on home delivery and table booking in Edit shop and check those choices appear (address, date/time/people).
  2. Owner: QR panel → **🎟️ Loyalty card → Set up** → Per spend, ₹500 → Dessert, ₹1,000 → Gift.
  3. Customer (another Google account): shop page or table QR → **🎟️ Loyalty card** → sign in → mobile + name → card created. Try the same mobile from a third account (refused).
  4. Owner: **Customer cards** → search the last 4 digits → add ₹300 and ₹350 → **🎁 Give Dessert** → balance ₹150 and "A reward was already given today". **↩ Undo** the last entry.
  5. Customer: top bar **🎟️ My cards** shows the card, the next reward, the monthly chart and the entries.
  6. A shop with a video but no poster: its video shows as a card on the Trending tab; like it (signed in) and share it — the WhatsApp link (`/v/…`) opens and plays the video.
  7. With a plan ending this month, edit a video/offer: the date note says the plan ends; buy a new pack, then pick a date next month and save (it moves to the new pack).
  8. On a running offer ending within 10 days, tap **⏩ Extend 30 days · ₹99** and pay (test keys): the toast shows the new end date (about 30 days from today), likes/views are unchanged, and a free poster slot appears on the old plan.
- **Namma Ooru Offers product types:** apply `048_offer_tags.sql` after 047 (adds `offers.tags`, up to 8 product-type tags, with a GIN index) before deploying; every offers endpoint fails until it runs. Test:
  1. Owner: new offer for a Restaurant shop → tap **Biryani** and **Grill** under Product types, type `mutton biryani` in the other-types box → publish. Edit it: the same chips are pressed and `mutton biryani` is in the box.
  2. Offers page → **🍛 Restaurant**: a second row of product chips appears → **Biryani** shows the tagged offer first, then older offers whose title or details mention biryani/briyani. Scroll: every loaded page stays filtered.
  3. Open the offer: its `#Biryani` `#Grill` tags show; tapping one closes the viewer and filters the feed by it.
  4. Type `biryani` in the search box with no category: tagged offers are found too.
- **RightOffers analytics:** apply `051_offer_analytics.sql` after 050 (new tables `offer_stats_daily`, `offer_shop_stats_daily`, `offer_shop_reach`, `offer_search_stats`, `offer_results`; safe to run twice) **before** deploying: the owner-dashboard, delete-offer and hourly-cleanup code uses them. View/click/call counters are now added up in the API's memory and written every ~20 s (and on shutdown), so a counter request never waits for the database. Test once deployed:
  1. Open the offers page, scroll, open an offer, tap Call on a shop. Wait 30 s.
  2. Owner → **📊 Analytics** on that shop: today's bar, the funnel, the hour and your district show. Switch 7/30/90 days.
  3. `ADMIN_PATH/offers` → **📊 Analytics**: traffic, top offers/shops, searches and areas load without an error.
  4. Delete an ended test offer: it stays in the owner's analytics as **Deleted** with its numbers.
- **Weekly offer messages screen:** apply `055_whatsapp_marketing.sql` after 054 (adds `whatsapp_contacts.last_marketing_at` and `marketing_campaigns`; safe to run twice) before deploying. Test without sending: from your phone send "send me offers" then "636101" to the WhatsApp bot → `ADMIN_PATH/offers?tab=marketing` shows you under 636xxx, with the preview; Send stays greyed out until `WHATSAPP_MARKETING_TEMPLATE` is set.
- **WhatsApp chatbot + website assistant:** apply `054_whatsapp_bot.sql` after 053 (adds `whatsapp_contacts`, `whatsapp_inbound`; safe to run twice) before deploying. The website assistant works right away; the WhatsApp side needs the webhook setup in section 3.
- **Deal types, discount filter and public ratings:** apply `053_offer_deals_and_ratings.sql` after 052 (adds `offers.deal_type|deal_source|discount_pct`, `offer_shops.show_rating|rating_avg|rating_count` (filled from existing reviews) and allows `deal` in `offer_search_stats`; safe to run twice) before deploying. Existing offers are classified automatically within an hour of the deploy. Test: tap **🍱 Combo** / **25%+ off** on the offers page; create an offer with **Deal type = Buy 1 Get 1** (badge shows without "auto"); create one left on automatic with "Flat ₹100 off" in the title (badge shows "💸 Flat ₹ off · AUTO" and the viewer shows the may-not-be-exact note).
- **WhatsApp sign-in on our own server:** apply `052_server_auth.sql` after 051 (adds `auth_logins`, `auth_codes`, `auth_sessions`; safe to run twice) before deploying, and replace `SUPABASE_SMS_HOOK_SECRET` with `AUTH_TOKEN_SECRET` in Render. Google sign-in keeps working unchanged. Test:
  1. Continue with WhatsApp → code → signed in; reload → still signed in; a second tab stays signed in too; Sign out → the other tab signs out.
  2. Ask for a code twice within 30 s → "Please wait … seconds". Enter a wrong code 5 times → "Too many wrong tries".
  3. Signed in with Google: a feature that needs a verified mobile (loyalty card) → **Verify your WhatsApp number** → code → done; `GET /api/v1/auth/whatsapp/me` returns the number. The same number cannot be linked to a second account.
  4. First WhatsApp login → onboarding on `/pages/auth.html` finishes with the mobile pre-filled.
- **WhatsApp sign-in + verified mobiles:** apply `050_whatsapp_verified.sql` after 049 (adds `offer_shops.phone_verified_at` and claim codes on `offer_redemptions`) before deploying; every offers endpoint fails until it runs. Then do the WhatsApp setup in section 3. Until all WhatsApp env vars are set nothing changes for users (no WhatsApp button, typed mobiles still work). Test once it is on:
  1. `/pages/auth.html#sign-in` and RightOffers → Sign in: both **Continue with Google** and **Continue with WhatsApp** show. Sign in with WhatsApp on a new number → a new RightConnect account starts onboarding with the number filled in.
  2. Signed in with Google: open a shop's table QR → 🎟️ Loyalty card → join → "Verify your WhatsApp number" opens → after the code the card is created with that number.
  3. Lucky draw: enter with a bill number → verify on WhatsApp the first time → the entry uses the verified number; a second entry with the same account is refused.
  4. First-N offer: as a customer tap **🎯 Get my code** → a 6-digit code shows (WhatsApp mode: **Book my spot** sends it to the shop). As the owner open **🎯 Customers** → enter the code → count +1, the row shows "✅ code"; the same code again is refused.
  5. Owner whose shop phone is their WhatsApp number: verify it (Owners tab → **✅ Verify my WhatsApp**) → the shop shows "✅ Verified shop" there and on its public page. Change the shop phone → the badge goes. A shop that is not verified cannot start a free offer (paid ones still work).
- **Namma Ooru Offers first N customers:** apply `049_offer_redemptions.sql` after 048 (adds `offers.redeem_limit|redeem_mode|redeem_count` and `offer_redemptions`) before deploying; every offers endpoint fails until it runs. Test:
  1. Owner: Edit a running offer → tick **Only for the first 3 customers** → **📲 Booked on WhatsApp** → Save. The owner card shows "🎯 0 of 3 claimed · 3 left".
  2. Visitor: the card shows "🎯 3 left"; open it → progress bar and **📲 Book my spot on WhatsApp** opens WhatsApp to the shop with the offer named.
  3. Owner: **🎯 Customers** → add a mobile with an email → "1 of 3"; add the same mobile again (refused with its date); add two more → "All 3 claimed" and the form hides.
  4. Visitor: the offer shows "🎯 All 3 claimed", is dimmed and is not on the **Live now** tab. Owner: Edit → set the limit to 2 (refused), 5 (saved, 2 left). ✕ an entry → count goes down.
- **Namma Ooru Offers review → lucky draw + customer list:** apply `045_offer_review_draw_contacts.sql` after 044 (links entries to reviews, one entry per mobile per draw, adds `offer_shop_contacts`) before deploying. Test:
  1. With a draw running, open the table QR. Check there is a Lucky draw banner and only Menu + Rate & review buttons.
  2. Rate, write a review, add a bill and mobile, tick consent, and send. Check "You are in the lucky draw".
  3. Try the same mobile with another bill and check it is refused.
  4. With no draw running, leave only a mobile.
  5. Owner: **📲 Customers** lists both numbers; **Download CSV** works.
- **Namma Ooru Offers lucky draw:** apply `044_offer_lucky_draw.sql` after 043 (adds `offer_draws` and `offer_draw_entries`) before deploying; every offers endpoint fails until it runs. Test:
  1. **📱 Table QR → 🎁 Start a lucky draw** with a prize and an end date.
  2. Scan the table QR on a phone, open **⭐ Rate & review**, give stars and a review, enter a bill number + mobile + tick consent. Check the same bill is refused.
  3. Owner: **👥 Entries** shows masked mobiles; **🏆 Pick winner** shows one winner with the full number; the QR page shows the winner line.
- **Namma Ooru Offers table QR & reviews:** apply `043_offer_qr_reviews.sql` after 042 (allows pack kind `qr`, adds `offer_shops.scan_count`, `google_review_url`, `reviews_seen_at` and the `offer_reviews` table) before deploying; every offers endpoint fails until it runs. Test:
  1. **Shop owners → 📱 Table QR → 🎁 Start 30 days free**, then **⬇️ Download table QR**; print or show it on screen and scan it with a phone camera — it opens `/m/<code>` and the shop's menu.
  2. On the phone (not signed in), tap **⭐ Rate & review**, send 4 stars; check a second review from the same phone is refused, and the owner sees it under **⭐ Reviews** with a NEW badge.
  3. Add a Google review link in Edit shop details and check a 4–5 star review offers "Also review us on Google".
  4. Buy the plan with Razorpay test keys (`₹99 · 90 days`) and check the end date extends.
- **Namma Ooru Offers first 3 offers free:** apply `042_offer_free_publishes.sql` after 041 (adds `offer_packs.free_phone`, allows `source = 'free'` at ₹0) before deploying; every offers endpoint fails until it runs. Test:
  1. With a new shop, publish an offer: the button says **🎁 Publish free (offer 1 of 3)** and no payment opens.
  2. Try a second offer while the first is running: it asks for ₹99. Check **📊 Your results so far** shows views and calls with **Continue for ₹99**.
  3. Add another shop with the same phone number from a different Gmail and check it gets no extra free offers beyond 3 in total.
- **Namma Ooru Offers swipe images and turn off/on:** apply `041_offer_images_pause.sql` after 040 (adds `offers.paused_at` and `offer_images`) before deploying; every offers endpoint fails until it runs. Test:
  1. Create an offer with 3 images, swipe them on the card and in the viewer, then delete the first image and check the second becomes the poster.
  2. Turn the offer off and check it disappears from the feed and its share link, then turn it back on.
- **Namma Ooru Offers admin shops, videos and banners:** apply `040_offer_admin_videos_banners.sql` after 039 (owner email on shops, admin-given packs with video slots, `offer_videos`, `offer_banners`) before deploying. Test:
  1. As a platform admin open **Shop owners**, **+ Add shop for an owner** with a test Gmail, and **🎁 Give pack** (₹0).
  2. Add a poster and a YouTube Shorts video. Sign in with that Gmail in another browser and check the shop appears there.
  3. Add a **📣 Big banner** for your PIN and check it shows first, marked Sponsored, on the offers page for that PIN only.
  4. Check the **Offer videos** tab shows only shop videos.
- **Namma Ooru Offers daily hours / today's status:** apply `039_offer_daily_status.sql` after 038 (adds `open_time`, `close_time`, `today_status`, `today_status_date`, `today_starts_at` to `offers`) before deploying; every offers endpoint fails until it runs. Test: set an offer to 12 PM–10 PM and check the card says "Starts 12:00 PM" before noon and "Closed · back tomorrow 12:00 PM" after 10 PM; mark it Out of stock and check it is greyed out and drops below live offers, then check it is Live again the next morning without touching it.
- **Namma Ooru Offers:** apply `038_local_offers.sql` (adds `offer_shops`, `offer_packs`, `offers`, `offer_votes`, `offer_reports`, `offer_menu_pages`, `offer_members`) before deploying, dev first, then production. The Razorpay webhook needs no change (same `order.paid` event). Test on a phone: open `/pages/offers.html` without logging in, set a PIN, then **For shop owners** → sign in → add a shop → pay ₹99 (test keys on dev) → publish an offer with 3 images and check a 2nd offer is refused until the first is deleted; set an end date past 30 days and check it is refused. Add a menu image and a PDF. Share an offer: the link is copied and WhatsApp opens; paste the `/o/…` link in WhatsApp and check the poster preview. Like with a second account (count +1), dislike (count not shown publicly), report it from 3 accounts and check it disappears and shows under **Needs review** in `ADMIN_PATH/offers` with the dislikes; restore it. Try a title with an abusive word (refused). Boost an offer for ₹49 and check it moves to the top. See [Namma Ooru Offers](features/15-oor-offers.md).
- **Thirumana Thagaval Maiyam:** apply `034_matrimony.sql` (adds `matrimony_profiles`, `matrimony_photos`, `matrimony_proposals`) and then `035_matrimony_dosham_source.sql` (records whether each dosham was entered or calculated) before deploying; the form and console fail until it runs. Test: on a phone, fill `/pages/thirumanam.html` with a birth time and place (e.g. Trichy) and a photo, note the TM code, then open `ADMIN_PATH/matrimony` (or **Thirumanam ↗** in the admin console): the profile is in **Review queue** with a calculated natchathiram and the photo; **Verify** it, open **⚡ Matches** on it, open the top match (12 porutham, age gap, score breakdown), **Add to proposals**, move it to Nichayathartham and check both profiles show Engaged. **Copy biodata** must not contain the family's phone number. A profile registered with birth time but dosham left as "Don't know" must show `Chevvai?` and "May be — confirm with astrologer", never a plain Yes.
- **API protection** ([protection.py](../backend/app/core/protection.py)): `curl -sI https://rightconnect.app/api/v1/health` shows `x-content-type-options: nosniff`, `strict-transport-security` and no `server: uvicorn`; `https://rightconnect.app/docs` is 404; `https://rightconnect.app/.env` is 404. **Check the real client IP is detected:** from your phone on mobile data, send 6 company OTP or claim codes within an hour; the 6th must say "Too many requests" while your laptop on Wi-Fi can still send one. If both are blocked, the app sees every visitor as Render's proxy: check `TRUSTED_PROXY_HOPS` (Render logs show `rightconnect.security ... ip=` on every block). Limits (balanced): search 120/min per IP, all API calls 300/min per IP, writes 60/min per IP and 30/min per user, email codes 5/hour, code guesses 10 per 10 min, sign-up 10/hour per IP, new requests 20/hour, job posts 10/hour, hire requests 30/hour. An IP with 20 blocked or scanner requests in 10 minutes is blocked for 15 minutes. Counters are in memory: they reset on deploy, and need Redis before running 2+ instances.
- Google sign-in works and lands on the marketplace.
- Create a test request, chat, accept, mark done, rate.
- A Razorpay Test Mode payment on dev activates Pro through verified Standard Checkout or `order.paid`. Confirm captured status, webhook HTTP 200, cancellation/failure handling, and duplicate delivery without double extension. Use a controlled real payment for production checks; do not lower public prices just to test.
- Admin console opens at `ADMIN_PATH` and asks for the Basic-auth password.
- In the browser console, `fetch('<SUPABASE_URL>/rest/v1/users?select=id', {headers:{apikey:'<publishable key>'}})` returns `[]` (RLS on).

## 6. Day-to-day workflow

- Branches: `main` → dev service (auto-deploy). `production` → prod service (auto-deploy). Release with `git checkout production && git merge main && git push`.
- **Database changes**:
  1. Add a numbered file in `db/migrations/` (safe to run twice: `IF NOT EXISTS`, `DROP CONSTRAINT IF EXISTS` before `ADD CONSTRAINT`).
  2. Make the same change in the area file in `db/schema/`:
     - `00_common.sql`: users, profiles, requests, payments, showcases, claims, PIN codes
     - `10_ai_reports.sql`: AI reports, Porutham
     - `20_workforce.sql`: the workforce hub
     - `30_leads_marketing.sql`: leads and RightConnect Marketing
     - `40_thirumanam.sql`: Thirumanam
     - `50_offers.sql`: Namma Ooru Offers
     - `90_security_storage.sql`: RLS and storage
     - For a new area, add a numbered file before `90_`.
  3. Run `python3 db/scripts/build_schema.py` to rebuild `db/schema.sql`. Never edit `db/schema.sql` by hand.
  4. Check with `PYTHONPATH=backend python3 -B -m unittest discover -s backend/tests -p 'test_schema_files.py'`. It fails if `schema.sql` is out of date or a migration's table or column is missing from `db/schema/`.
  5. Run the migration on **dev first**, then on **prod before** merging to `production`. New ORM columns cause errors on every endpoint until their migration has run.
- Keep dev and prod secrets separate (different Supabase projects, Razorpay test vs live keys, different admin passwords).

## Other performance and reliability settings

| Setting | Why |
|---|---|
| Same region for Render + Supabase | Biggest single speed-up (round trip ~170 ms → ~1 ms). |
| Session pooler (5432) + `DB_STATEMENT_CACHE=true` | Reuses prepared statements: one round trip per query instead of two. |
| Render paid plan (no sleep) | Removes the 30–60 s cold start after idle time. On the free plan, an uptime pinger hitting `/api/v1/health` every 10 minutes does the same but uses free hours. |
| Supabase Pro | No 7-day pause, daily backups, more pooler connections. |
| Health check path `/api/v1/health` | Render only switches traffic to a new deploy once it is healthy (zero-downtime deploys). |
| Render log streams / alerts | Get notified about 5xx errors and failed deploys. |
