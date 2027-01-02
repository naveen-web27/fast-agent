# RightConnect API

## Layout

- `app/features/<feature>/`: each product feature owns its route, schemas, and service.
- `app/features/router.py`: one registry of feature routers, imported only by `main.py`.
- `app/models/`: SQLAlchemy ORM models.
- `app/db/`: database base and async sessions.
- `app/core/` and `app/security/`: shared configuration and cross-feature authentication.
- Tamil AI reports are an isolated, disabled-by-default feature. Setup, module boundaries, guest access and optional saved family members: [Tamil AI report workflow](../docs/features/11-tamil-ai-reports.md).

## Local Setup

For setting up a new dev or production environment on Render + Supabase (regions, env vars, auth, payments), see [docs/DEPLOYMENT.md](../docs/DEPLOYMENT.md).

1. Use Python 3.12.8 (pinned in the repository's `.python-version`).
2. Create `backend/.env` from `backend/.env.example` and add the real Supabase database URL.
3. Install dependencies: `python3 -m pip install -r backend/requirements.txt`.
4. Run `db/schema.sql` against your database (or `db/migrations/002_subscription_tier.sql` if the schema already existed). It is built from `db/schema/*.sql` by `python3 db/scripts/build_schema.py`; every migration must also change the matching area file there. Then optionally run `db/seed.sql` for sample marketplace profiles.
5. Start the API: `python3 -m uvicorn app.main:app --app-dir backend --reload`.
6. Open `http://127.0.0.1:8000/docs` (set `API_DOCS_ENABLED=true` in `backend/.env` first; the docs are off by default so production doesn't list every endpoint).

## Authentication Boundary

The `/api/v1/auth/onboarding` endpoint requires a Supabase access token and derives `auth_user_id` from Supabase's authenticated `/auth/v1/user` response. It never accepts an auth identity from the request body.

Public account creation is Google OAuth through Supabase Auth. WhatsApp OTP is disabled. A dedicated `/pages/auth.html?review=1` route supports email/password sign-in for review accounts provisioned by an operator in Supabase; it does not create accounts or bypass API authentication. Enable the Supabase Email provider, create and confirm the reviewer user, then sign in on the deployed review URL and finish onboarding before sharing the credentials in Play Console. Do not hard-code reviewer passwords in the repository. Keep the review account free of MFA challenges reviewers cannot complete, and never give reviewers a personal Google account or its credentials.

### Session persistence

There is no custom JWT code in this backend — access tokens are issued and verified by Supabase Auth (`get_current_auth_user_id` just calls Supabase's `/auth/v1/user`). Do **not** enable **Time-box user sessions** in the Supabase dashboard (Authentication → Sessions) — that forces every user to sign in with Google again once the box expires. Leave it disabled so `supabase-js`'s refresh token keeps the session alive indefinitely between visits; users only re-authenticate if they explicitly sign out or revoke access.

## Troubleshooting: 500 error / connection failure on Render

If requests that touch the database fail with a 500 and the traceback ends inside `asyncpg`'s SSL `create_connection` (no clear app error), `DATABASE_URL` is pointing at Supabase's **direct** host (`db.PROJECT.supabase.co`). That host is IPv6-only, and Render does not support outbound IPv6, so the connection just hangs/fails.

Fix: in Supabase, go to **Settings -> Database -> Connection pooling** and copy the pooler connection string instead (`aws-0-<region>.pooler.supabase.com`, port `6543` for transaction mode or `5432` for session mode). Update the `DATABASE_URL` env var on Render to that value and redeploy.

## Marketplace profiles

`GET /api/v1/profiles?q=&city=&kind=` searches the `profiles` table (joined with `services`) and is what `frontend/pages/marketplace.html` now calls for live discover results, replacing the old hardcoded cards. Seed data for local testing lives in `db/seed.sql`.

## Subscriptions

The standalone plans page offers one-time Pro and Enterprise passes for 30 days, not recurring subscriptions. Pro applies to the buyer's expert profile; Enterprise applies to the company they administer. Razorpay Standard Checkout opens a payment modal. Prices come exclusively from server configuration, never from a browser-provided amount.

- `POST /api/v1/payments/create-order?plan=pro|enterprise`: requires a Supabase Bearer token, persists an order for that identity, and returns `order_id`, `amount`, `currency`, the public `key_id`, description, and prefill details.
- `POST /api/v1/payments/verify-payment`: requires the same buyer's Bearer token and JSON containing `razorpay_order_id`, `razorpay_payment_id`, and `razorpay_signature`. Verifies HMAC-SHA256 using the stored order ID and the server secret, then fetches the payment to check its order, amount, currency, and captured status. Only captured payments activate access. An authorized payment returns `status: pending` without granting access.
- `POST /api/v1/payments/webhook`: verifies the raw-body webhook signature and reconciles `order.paid` if the browser closes before confirmation. Legacy `/checkout` Payment Links and their `payment_link.paid` events remain supported.

Both confirmation paths lock the payment and target identity; duplicate delivery never extends access twice. A new paid order extends the identity's existing expiry by 30 days.

### Payment Setup And Testing

1. Apply only missing migrations to an existing database, including `008`, `012`, and the new `db/migrations/017_razorpay_standard_checkout.sql`. For a fresh database use the current `db/schema.sql` instead. Apply dev first, then prod before deploying the new ORM model.
2. Set `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_PRO_AMOUNT_PAISE`, and `RAZORPAY_ENTERPRISE_AMOUNT_PAISE` in `backend/.env` locally or Render Environment settings. Local settings load from either the repo root or backend working directory. Amounts are in paise: `100` is INR 1; zero disables a plan. The API calls Razorpay directly with the existing async `httpx` dependency; no Razorpay SDK is required.
3. In the Razorpay dashboard, enable automatic capture. Create a webhook for `order.paid` at `https://YOUR_HOST/api/v1/payments/webhook`; retain `payment_link.paid` for existing links. Put its secret in `RAZORPAY_WEBHOOK_SECRET`. Webhooks are recommended for reliable recovery even though browser verification can activate captured payments without a configured webhook.
4. Set `APP_BASE_URL` to each environment's unique public HTTPS origin. If dev and prod share the same live account/key pair, create two live webhooks with different webhook secrets. Orders and new links carry the origin in notes; each webhook ignores the other environment's events. Keep this origin stable while payments are pending. Both environments charge real money with live keys.
5. Start the backend from the repo root: `python3 -m uvicorn app.main:app --app-dir backend --reload`. Open `http://127.0.0.1:8000/pages/plans.html`, sign in with Google, and use an expert profile for Pro or a company administrator for Enterprise. Supabase must allow your local auth redirect, and local DB/auth variables must also be configured.
6. Use Test Mode keys for simulated payments. Choose a test netbanking method and use its mock success/failure screen, or use Razorpay's documented test card/UPI options. Check cancellation, failure, successful activation, company activation, duplicate verification/webhook delivery, and a second purchase extending expiry.

Run isolated payment regressions from the repo root with `PYTHONPATH=backend python3 -B -m unittest discover -s backend/tests -p 'test_payments.py' -v`. These execute payment function bodies with stubbed HTTP/database boundaries; they do not replace a FastAPI/PostgreSQL/Razorpay end-to-end test.

Keep secrets in Render or ignored `.env` files, never frontend code. Rotate any secret shared in chat. Refunds and recurring billing are not automated yet and must be managed manually in Razorpay and the corresponding identity's access.

## Video showcases

Providers can publish external YouTube Shorts/video and Instagram Reel links with a title, description, and cover. No video bytes or scraped metadata are stored.

- `GET /api/v1/showcases?page=1&page_size=12&profile_id=<optional UUID>`: public, paginated listing (maximum page size 30).
- `POST /api/v1/showcases/preview`: authenticated link validation/canonicalization and a generated YouTube thumbnail URL; Instagram requires a manual cover.
- `GET /api/v1/profiles/{profile_id}/showcases/manage`: owner/company-admin posts, current limit, and paid-plan status.
- `POST /api/v1/profiles/{profile_id}/showcases`: publish; body `{source_url, title, description, cover_url}`. Title: 2-120 characters; description: 2-600. A missing YouTube cover uses its generated thumbnail; Instagram must use an authenticated showcase upload.
- `PUT /api/v1/profiles/{profile_id}/showcases/{showcase_id}`: replace the post's metadata.
- `DELETE /api/v1/profiles/{profile_id}/showcases/{showcase_id}`: remove the post, not the external video or stored cover.

Free quota: **2 per profile**. An active Pro (expert) or Enterprise (company) plan permits **10**. Parent-row locking serializes writes; canonical links are unique within each profile. Expiry prevents new posts at/over the free quota without unpublishing existing posts.

Apply migration `022` before deployment, and ensure image-storage migration `018` is present. Fresh projects use `db/schema.sql`. Run focused regressions with `python3 -B -m unittest discover -s backend/tests -p 'test_showcases.py' -v`. See [full workflow and release checks](../docs/features/02-discover-marketplace.md#video-showcases-november-2026).

## Multi-role identities (customer + expert + company, same login)

One auth identity (one `users` row) can act as a customer, have one personal expert profile, and admin any number of companies at the same time:

- `GET /api/v1/auth/identities` — returns the base account plus `expert_profile` (or null) and `companies` (list with each `member_role`/`verification`).
- `POST /api/v1/auth/identities/expert` — adds a personal expert profile to an already-onboarded account.
- `POST /api/v1/auth/identities/companies` — registers a new company and makes the caller its first admin (`organization_members`, `member_role='admin'`).
- The initial `/auth/onboarding` call still creates the base account, and now also creates the matching `profiles`/`organizations` row for whichever role was picked first (previously this data was silently discarded).
- `frontend/pages/marketplace.html` has a workspace switcher (sidebar, under the logo) that lists Customer / Expert profile / each company, and modals to add an expert profile or a new company without leaving the page.

Run `db/migrations/003_multi_role_identities.sql` against an existing database (adds `organization_members`, `email_verifications`, `organizations.email_domain_verified`).

## Location (PIN codes)

People pick their location by place name (`/api/v1/locations/search`, India Post directory loaded automatically at startup after migration 026; refresh with `PYTHONPATH=backend python3 db/scripts/import_pincodes.py`). Lists rank nearest first using 6-digit PIN codes (same area, district, state, region) via `near`/`near_city` query params; logic is in `app/core/location.py`. Apply `db/migrations/025_location_pincodes.sql` before deploying. Run `PYTHONPATH=backend python3 -B -m unittest discover -s backend/tests -p 'test_location.py' -v`. Details: [location](../docs/features/13-location.md).

## Workforce hub (workers / service partners)

Workers sign up with `role=worker` or create a profile on `/pages/workers.html`; employers search, hire, review and post jobs under `/api/v1/workers`. Skills become employer-verified when a verified company confirms the worker's history. Admins add workers and issue claim codes via `/api/v1/admin/workers`. Apply `db/migrations/024_workforce_hub.sql` before deploying. Run `PYTHONPATH=backend python3 -B -m unittest discover -s backend/tests -p 'test_workforce_hub.py' -v`. Details: [workforce hub](../docs/features/12-workforce-hub.md).

## Thirumana Thagaval Maiyam (marriage bureau)

Families register a bride or groom on `/pages/thirumanam.html` (`POST /api/v1/matrimony/applications`, photos with the returned one-time upload token); brokers verify, search, match and track proposals at `ADMIN_PATH/matrimony` (`/api/v1/admin/matrimony`, platform admins only). Matching reuses the porutham engine: star details are calculated from birth date, time and place, and the match score combines the 12 porutham checks, age gap, dosham, location and each family's expectations. Apply `db/migrations/034_matrimony.sql` and `035_matrimony_dosham_source.sql` before deploying. A dosham calculated from birth details is always shown as "may be — confirm with astrologer"; only a hand-entered Yes/No is shown as definite. Run `PYTHONPATH=backend python3 -B -m unittest discover -s backend/tests -p 'test_matrimony.py' -v`. Details: [marriage bureau](../docs/features/14-thirumana-thagaval-maiyam.md).

## Namma Ooru Offers (local shop offers)

Visitors browse live offer posters by PIN code on `/pages/offers.html` without logging in (`GET /api/v1/offers`, `/offers/shops`); likes, dislikes and reports need Google sign-in. Shop owners use the same page's business tab: `/api/v1/offers/owner/*` for shops, posters and menu cards, and `/offers/owner/packs/order` + `/verify` for the ₹99 poster pack and ₹49 boost (Razorpay Standard Checkout; the existing `order.paid` webhook activates packs via `notes.rightconnect_offer_pack_id`). Admins moderate at `ADMIN_PATH/offers` (`/api/v1/admin/offers`). `/o/<code>` and `/s/<code>` are share links with WhatsApp preview tags. An hourly task deletes ended posters after 7 days. Offers are live all day unless the owner sets daily hours (India time). `PUT /offers/owner/offers/{id}/today` sets today's status (out of stock, crowded, ending soon, starts at), which resets by itself the next day. Platform admins manage any shop through the same owner endpoints. They can add a shop for an owner's Google email (it moves to that owner when they sign in with it), give packs paid offline, and place paid PIN-code big banners. Owners add offer videos (3 per pack, `GET /offers/videos`); the big banner is `GET /offers/spotlight`. A pack gives one offer card with up to 3 swipe images (`/offers/owner/offers/{id}/images`); offers can be turned off/on (`/pause`). A shop's first 3 offers are free (one at a time, counted by shop phone or owner account; `free_used`/`free_left`/`free_running` on the owner shop). Each shop gets one table QR (`/m/<code>` → `GET /offers/qr/{code}`): menu always, private reviews (`POST /offers/qr/{code}/reviews`, no login) while its ₹99/90-day QR plan or 30-day trial runs. The same review form runs the shop's lucky draw (rating + review + bill number + mobile with consent: one entry per mobile and per bill; the owner picks a random winner) and builds the shop's customer list (`GET /offers/owner/shops/{id}/contacts`). Apply `db/migrations/038_local_offers.sql` through `055_whatsapp_marketing.sql` before deploying (053: deal types, discount filter, owner-approved ratings; 054: WhatsApp chatbot and the website assistant, `POST /offers/bot`, webhook `/whatsapp/webhook`; 055: weekly offer messages, `/admin/offers/marketing`) (052: WhatsApp sign-in on our own server — codes, sessions and `AUTH_TOKEN_SECRET`; see [auth](../docs/features/01-auth-onboarding.md)). View/click/call counters and feed searches are buffered in memory and written in batches every ~20 s (`analytics.py`, `analytics_service.py`); owners get `GET /offers/owner/shops/{id}/analytics?days=7|30|90`, admins `GET /admin/offers/analytics`. Offers can carry up to 8 product-type tags; `GET /offers?product=biryani` filters by tag or matching words. "First N customers" offers: owners record each customer's mobile or claim code at `/offers/owner/offers/{id}/redemptions` and the feed shows spots left. Once WhatsApp sign-in is set up (apply `050_whatsapp_verified.sql`), loyalty cards, lucky-draw entries, claim codes (`POST /offers/{id}/redeem-code`) and free offers use the WhatsApp-verified mobile; endpoints answer 428 until the person verifies it. Prices, limits and the optional poster image check (`OFFER_MODERATION_API_KEY`) are in [deployment settings](../docs/DEPLOYMENT.md). Run `PYTHONPATH=backend python3 -B -m unittest discover -s backend/tests -p 'test_offer*.py' -v`. Details: [Namma Ooru Offers](../docs/features/15-oor-offers.md).

## Unclaimed company listings and claims

Admins add real businesses with `POST /api/v1/admin/companies` (console: **+ Add business**). They appear in Discover as **Unclaimed** and cannot receive requests. Owners claim them on `/pages/claim.html` by proving a business email with a one-time code; admins approve or reject claims in the console's **Claims** tab, and approval makes the claimant the company admin. Apply `db/migrations/023_company_claims.sql` before deploying. Run `PYTHONPATH=backend python3 -B -m unittest discover -s backend/tests -p 'test_company_claims.py' -v`. Details: [company features](../docs/features/06-company-features.md#unclaimed-listings--ownership-claims-november-2026).

### Company email/domain verification

Company `verification` starts `pending` (same manual-review flag used for expert credentials). Additionally, `organizations.email_domain_verified` can be set via a one-time email code:

1. `POST /api/v1/auth/identities/companies/domain-otp/send` — emails a 6-digit code to a company email address (caller must be an admin of that organization). Requires `RESEND_API_KEY` to be set (see `.env.example`); returns 503 if not configured.
2. `POST /api/v1/auth/identities/companies/domain-otp/verify` — checks the code (10 minute expiry, 5 attempts) and sets `email_domain_verified = true` on success.

This only proves the admin can receive mail at that address — it is a real but partial signal, not full business verification. Companies without a matching domain email (e.g. a startup using a personal Gmail) can still register and go through manual document review instead; they simply stay `email_domain_verified = false` until they either verify a domain email or a platform admin manually verifies their `verification` status from uploaded business registration documents.