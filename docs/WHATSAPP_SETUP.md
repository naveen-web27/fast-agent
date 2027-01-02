# WhatsApp setup (RightOffers number)

One WhatsApp number, **+91 63747 09647**, is used for three things:

| Feature | Needs Meta business verification? | Section |
|---|---|---|
| **Chatbot**: customers message the number and get offers, deals and shop menus back (free replies) | No | [Part 2](#part-2--chatbot-webhook-per-environment) |
| **Login codes**: "Continue with WhatsApp" sends a 6-digit code | Yes (Authentication template) | [Part 3](#part-3--login-codes-after-business-verification) |
| **Weekly offer messages** to people who said "send me offers" (admin 📣 Marketing) | Yes (Marketing template) | [Part 4](#part-4--weekly-offer-messages-after-business-verification) |

Moving to production (new URL) is [Part 5](#part-5--moving-to-production-new-url). Errors we have already met and their fixes
are in [Troubleshooting](#troubleshooting).

## IDs (not secret)

| What | Value | Where to see it |
|---|---|---|
| Business portfolio | `116506854420981` | business.facebook.com address bar (`business_id=`) |
| Meta app "RightOffers" | `1026414503409106` | developers.facebook.com → My Apps |
| WhatsApp Business Account (WABA) "RightOffers" | `4258967027733747` | App → WhatsApp → API Setup (the account card); WhatsApp Manager (`asset_id=` / `waba_id=`) |
| Phone number | `+91 63747 09647` | API Setup, status **Registered** |
| Phone number ID | `1553387297856153` | API Setup, under the number (this goes in `WHATSAPP_PHONE_NUMBER_ID`) |
| Graph API version | `v25.0` | API Setup code sample (`WHATSAPP_API_VERSION`, default `v25.0`) |

Useful pages (app `1026414503409106`):
- App settings → Basic (App secret, privacy URL, icon): https://developers.facebook.com/apps/1026414503409106/settings/basic/
- WhatsApp → Configuration (Callback URL, webhook fields): https://developers.facebook.com/apps/1026414503409106/whatsapp-business/wa-settings/
- Publish: https://developers.facebook.com/apps/1026414503409106/publish/
- Message templates of this number's account: https://business.facebook.com/latest/whatsapp_manager/message_templates/?business_id=116506854420981&asset_id=4258967027733747

## Secrets — rules

- `WHATSAPP_TOKEN` (system-user token) and `WHATSAPP_APP_SECRET` are passwords. Put them **only** in Render (and a password
  manager). Never paste them in chat, screenshots, commit messages or code; hide them (👁) before screenshots of Render.
- In Terminal, load the token with ` read -s WA_TOKEN` (space first, so it is not saved in history) and use `$WA_TOKEN`.
- If one is exposed: **token** → System users → your system user → ⋯ → **Revoke tokens** → generate a new one (below);
  **App secret** → App settings → Basic → App secret → **Reset**. Update Render and wait for the restart.

## Part 1 — One-time Meta account setup

1. **Business portfolio security** (business.facebook.com → Settings):
   - **Two-factor authentication** on (Security Center). Meta refuses permanent tokens without it.
   - **Email verified.** If Meta says "Email verification needed" / "Email verification is required before generating a
     permanent access token": open Business info (https://business.facebook.com/latest/settings/business_info?business_id=116506854420981)
     or your profile's contact info (https://accountscenter.facebook.com/personal_info/contact_points), click **Edit** on
     the email and save — that sends the confirmation mail (from `facebookmail.com`; check spam). Sign out and in again.
2. **App:** developers.facebook.com → Create app → type **Business** → use case **Connect with customers through WhatsApp**.
3. **Number:** App → WhatsApp → API Setup → **Add phone number**. Use a **dedicated SIM that is not on any WhatsApp app**
   (your support number stays in the WhatsApp Business app). Verify by SMS/call, display name **RightOffers**. It must
   show **Registered**.
4. **Payment method:** WhatsApp Manager → Payment methods → add a card. Needed for login codes and offer messages
   (chatbot replies to customers are free).
5. **App details, then publish:** App settings → Basic:
   - Privacy policy URL `https://rightconnect.app/pages/privacy.html`
   - Data deletion instructions URL `https://rightconnect.app/pages/delete-account.html`
   - App icon (RightOffers logo), category Shopping (or Business and pages) → **Save changes**
   - Publish page → **Publish**. It shows **Unpublish** when done. Unpublished apps get **no real webhooks**.
6. **Permanent token (system user):** Business Settings → Users → **System users** → Add (Admin) →
   - **Assign assets**: WhatsApp account **RightOffers** (`4258967027733747`) and app **RightOffers** (`1026414503409106`),
     both **Full control**. (The portfolio has several WhatsApp accounts and apps — pick these exact ones.)
   - **Generate new token**: app **RightOffers**, expiry **Never**, permissions `whatsapp_business_messaging` and
     `whatsapp_business_management`. Save it in a password manager; Meta shows it once.
   - Do **not** use the 24-hour token on the API Setup "Send message" page, and ignore its email popup — that page is only
     Meta's test tool.
7. **Check the token** (Terminal, one command at a time):
   ```bash
    read -s WA_TOKEN
   curl -s "https://graph.facebook.com/v25.0/1553387297856153?fields=display_phone_number,verified_name,name_status" -H "Authorization: Bearer $WA_TOKEN"; echo
   curl -s "https://graph.facebook.com/v25.0/debug_token?input_token=$WA_TOKEN&access_token=$WA_TOKEN"; echo
   ```
   Expect `"display_phone_number":"+91 63747 09647","verified_name":"RightOffers"` and, in the second, `"app_id":"1026414503409106"`
   with `4258967027733747` among the WhatsApp `target_ids`.
8. **Business verification** (Security Center → Start verification): needed for templates (login codes, offer messages).
   Legal name exactly as on the document (GST / Udyam / Shop & Establishment / business PAN), address, a reachable phone,
   and a website that shows the same name and address. Takes a few days. Check status:
   ```bash
   curl -s "https://graph.facebook.com/v25.0/4258967027733747?fields=name,account_review_status,business_verification_status,health_status" -H "Authorization: Bearer $WA_TOKEN"; echo
   ```
   `business_verification_status: "verified"` and no `141010` error in `health_status` means templates can be created.

## Part 2 — Chatbot (webhook), per environment

Works **before** business verification. Meta sends every customer message to the API (the Callback URL); the API answers
in the background. Replies within 24 hours of the customer's message are free.

1. **Render** (the service the webhook should reach) → Environment:
   | Key | Value |
   |---|---|
   | `WHATSAPP_TOKEN` | the permanent token (Part 1.6) |
   | `WHATSAPP_PHONE_NUMBER_ID` | `1553387297856153` |
   | `WHATSAPP_APP_SECRET` | App settings → Basic → App secret → Show (the **real** one; a dummy makes every message fail with `bad signature`) |
   | `WHATSAPP_VERIFY_TOKEN` | text you make up, 16+ characters: `python3 -c "import secrets; print(secrets.token_urlsafe(24))"` |

   Save and wait for **Deploy live** in Events. Check the bot is on (no secrets involved):
   ```bash
   curl -s -o /dev/null -w "%{http_code}\n" -X POST -H 'Content-Type: application/json' -d '{}' https://<your site>/api/v1/whatsapp/webhook
   ```
   **401** = bot on (unsigned test rejected, correct). **404** = off: one of the four values is missing or the verify token is
   shorter than 16 characters. (This test logs `Rejected WhatsApp webhook: bad signature` — expected.)
2. **Meta → WhatsApp → Configuration → Webhook → Edit** (open `https://<your site>/api/v1/health` first; a sleeping Render
   service makes Meta time out):
   - Callback URL `https://<your site>/api/v1/whatsapp/webhook`
   - Verify token = exactly `WHATSAPP_VERIFY_TOKEN` (copy from Render; watch look-alikes such as capital I / small l)
   - **Verify and save** → Render log shows `GET /api/v1/whatsapp/webhook?hub.mode=subscribe… 200 OK`.
3. **Webhook fields** (same page) → **messages** → **Subscribe**.
4. **Connect the app to the WhatsApp account:** App → WhatsApp setup (*Production setup → Register your WhatsApp phone
   number*, the page that says "Add and verify your business phone number") → the **RightOffers** card (Messaging
   Account ID `4258967027733747`) → switch **Subscribe webhooks** on. *This was the missing step when "hi" got
   no reply: without it Meta sends nothing.*
5. **App published** (Part 1.5).
6. **Test** from your own phone (not from +91 63747 09647 itself). Render logs `POST /api/v1/whatsapp/webhook … 200` and
   `WhatsApp webhook: 1 customer message(s)` for each message.

   | Send | Expected reply |
   |---|---|
   | `hi` | Welcome with buttons: 🔥 Offers near me · 🏷️ Best deals · 🔔 Send me offers |
   | a PIN code or area, e.g. `637101` / `idappadi` | Top 5 live offers there (the area is remembered for that number) |
   | `biryani`, `saree` | Matching offers near the remembered area |
   | `buy 1 get 1`, `50% off`, `combo` | Offers of that deal type (detected ones say "(auto)") |
   | `menu <shop name>` | The shop's page link (menu and offers) |
   | `stats` from a shop's own phone/WhatsApp number | Today's views, opens, calls, WhatsApp and directions |
   | `send me offers` | Consent saved; the number appears in Admin → offers → 📣 Marketing |
   | `STOP` | Consent removed |

The website's **💬 Ask us** assistant (`POST /api/v1/offers/bot`) gives the same answers and needs none of this setup.

## Part 3 — Login codes (after business verification)

1. WhatsApp Manager → Message templates (this number's account, link above) → **Create template** → category
   **Authentication** → name `rightoffers_login_code` → language **English (US)** → **Copy code** → tick *Add security
   recommendation* and *Add expiry time* = **10 minutes** (the API's codes last 10 minutes) → Submit. Wait for **Active**.
2. Render: `AUTH_TOKEN_SECRET` (new random value per environment: `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`),
   `WHATSAPP_OTP_TEMPLATE=rightoffers_login_code` (the template's **name**, not an ID), `WHATSAPP_OTP_LANGUAGE=en_US`,
   plus `WHATSAPP_TOKEN` and `WHATSAPP_PHONE_NUMBER_ID`. Migration `052_server_auth.sql` must be applied.
3. `GET /api/v1/auth/provider-config` shows `"whatsapp_signin": true`. RightOffers → Sign in → **Continue with WhatsApp** →
   number → code on WhatsApp → signed in; reload → still signed in.

**Until the template is Active, leave `WHATSAPP_OTP_TEMPLATE` empty.** Otherwise the WhatsApp login button shows but every
code fails (log: `WhatsApp Cloud API refused the sign-in code (…, code 132001)`). Google sign-in is unaffected.

## Part 4 — Weekly offer messages (after business verification)

1. Create template → category **Marketing** → name `rightoffers_weekly` → English (US). Body (variables in this order):
   `🔥 {{2}} new offers near {{1}} this week! Top pick: {{3}}. Tap See offers for all of them. Reply STOP to stop these messages.`
   Samples: `Idappadi`, `7`, `25% OFF · Plum cake at Anbu Bakery`. Buttons: **Visit website** "See offers" →
   `https://rightoffers.in/`, and Meta's **Marketing opt-out** ("Stop promotions"). Wait for **Active**.
2. Render: `WHATSAPP_MARKETING_TEMPLATE=rightoffers_weekly`, `WHATSAPP_MARKETING_LANGUAGE=en_US`. Migration 055 applied.
3. Admin → `ADMIN_PATH/offers?tab=marketing` → pick an area → check the preview → **Send**. Only people who sent
   "send me offers" (and not STOP), at most once every 6 days, only when their area has offers from the last 7 days.
   Meta charges per message.

## Part 5 — Moving to production (new URL)

Meta allows **one Callback URL per app**. Pointing it at production means dev stops receiving WhatsApp messages (the dev
website assistant keeps working). For a permanent dev bot, use a second Meta app with Meta's test number.

1. **Deploy** the latest code to the production service.
2. **Database:** run migrations `051` → `055` on the production database (same as dev).
3. **Render (production) → Environment:**
   - `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET`: same values as dev (same app and number).
   - `WHATSAPP_VERIFY_TOKEN`: a **new** value for production.
   - `AUTH_TOKEN_SECRET`: a **new** value (only if login codes are switched on).
   - `WHATSAPP_OTP_TEMPLATE`, `WHATSAPP_MARKETING_TEMPLATE`: empty until those templates are Active.
   - `APP_BASE_URL=https://rightconnect.app` — type it, no trailing space or Enter (the API trims them, but keep it clean).
   - `OFFERS_DOMAINS=rightoffers.in,www.rightoffers.in` so bot links point to rightoffers.in.
   Save → wait for **Deploy live** → the 401 check from Part 2.1 against the production URL.
4. **Meta → WhatsApp → Configuration → Webhook → Edit:** Callback URL `https://rightconnect.app/api/v1/whatsapp/webhook`
   (or `https://rightoffers.in/api/v1/whatsapp/webhook` if that domain points to the same service), production verify
   token → **Verify and save**. **messages** stays subscribed; **Subscribe webhooks** on the account stays on.
5. **Test** with `hi` from your phone; the production Render log shows `POST /api/v1/whatsapp/webhook … 200`.
6. Dev: keep or remove its `WHATSAPP_APP_SECRET` / `WHATSAPP_VERIFY_TOKEN` — it no longer receives webhooks either way.

## Troubleshooting

| What you see | Cause | Fix |
|---|---|---|
| "hi" gets no reply and **no** `/whatsapp/webhook` line in the log | Meta is not sending | **Subscribe webhooks** switch on the account (Part 2.4), **messages** field subscribed, app published; not sending from the business number itself |
| `POST /api/v1/whatsapp/webhook … 401` + `bad signature` | Wrong/dummy `WHATSAPP_APP_SECRET` | Copy the real App secret of app 1026414503409106 |
| Meta "Verify and save" fails; log `GET …/webhook?hub.mode=subscribe… 403` | Verify token differs, is shorter than 16, a bot setting is missing, or Render not restarted | Fix in Render, wait for Deploy live, try again (wake the server first) |
| `POST … 200` then `WhatsApp webhook for phone_number_id … ignored` | Message for a different number | `WHATSAPP_PHONE_NUMBER_ID=1553387297856153` |
| `WhatsApp Cloud API refused a … message (…, code 100 …)` / Terminal: *Object … does not exist, cannot be loaded due to missing permissions* | Token cannot reach this WhatsApp account | Part 1.6: assign account 4258967027733747 + app 1026414503409106, new token |
| Terminal: `(#200) Provide valid app ID` | Token made for another app, or empty `$WA_TOKEN` | Regenerate for app **RightOffers**; reload with ` read -s WA_TOKEN` |
| Terminal: *Object with ID '+91…' does not exist* | Used the phone number instead of its ID | Use `1553387297856153` |
| Terminal: *Tried accessing nonexisting field (message_templates)* | Used the phone number ID instead of the WABA ID | Use `4258967027733747` |
| Terminal: *requires … Business Solution Provider* | Asked for a partner-only field | Leave that field out; not needed |
| `refused the sign-in code (404, code 132001)` *Template name does not exist in the translation* | `WHATSAPP_OTP_TEMPLATE` is not an Active template's **name** (e.g. an ID), or language differs | Template name from the list, `WHATSAPP_OTP_LANGUAGE=en_US`; or leave it empty until approved |
| "This WhatsApp Business account does not have permission to create message template" | Business not verified (`health_status` error `141010`) or no payment method | Part 1.8 and 1.4 |
| "Email verification needed" popup | Meta's account check | Part 1.1 |
| Links in bot replies contain a line break | `APP_BASE_URL` pasted with a trailing Enter | Retype it in Render (the API now trims it) |
