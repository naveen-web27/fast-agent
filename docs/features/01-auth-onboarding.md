# 1. Authentication & Onboarding

Status: 🟡 Partial

## Workflow

```mermaid
flowchart TD
    A[Visitor opens auth.html] --> B{Choose sign-in method}
    B -->|Google OAuth| C[Supabase Google sign-in]
    B -->|WhatsApp code| D[Supabase phone OTP, delivered on WhatsApp]
    C --> E[Choose role: customer / expert / company]
    E --> F[Fill role-specific form]
    F --> G[POST /api/v1/auth/onboarding]
    G --> H[users row created]
    H --> I{Role}
    I -->|customer| J[Ready immediately]
    I -->|expert| K[profiles row, verification=pending]
    I -->|company| L[organizations + organization_members row, verification=pending]
    K --> M[Admin verifies later]
    L --> N[Admin verifies later + domain OTP]
```

## Completed

- `GET /api/v1/auth/provider-config` — exposes Supabase public config ([backend/app/features/auth/router.py](../../backend/app/features/auth/router.py)).
- `POST /api/v1/auth/onboarding` — creates `users` row plus role-specific `profiles`/`organizations` row in one call ([service.py](../../backend/app/features/auth/service.py)). A mobile number or email already used by another active account returns 409 with `detail: {code: "phone_taken"|"email_taken", field, message}`; a login that already finished onboarding returns 409 with a string detail. Names are not unique.
- `POST /api/v1/auth/phone-check` — `{phone}` → `{available, message}`; the signup wizard calls it when the user taps Next on the mobile-number step so duplicates are reported there, not at the end. Regression: `PYTHONPATH=backend python3 -B -m unittest discover -s backend/tests -p 'test_signup_conflicts.py' -v`.
- `GET /api/v1/auth/me` — returns current user's profile, 404 if not onboarded.
- **Continue with WhatsApp — on RightConnect's own server** (January 2027, migration 052). No Supabase Auth: the API
  makes the 6-digit code, sends it through the WhatsApp Cloud API (authentication template, dedicated number), checks it
  and issues its own session, so logins live in our own tables and move with the database.
  - `POST /api/v1/auth/whatsapp/code` `{mobile, purpose: "login"|"verify"}` → 204. Per number: one code per 30 s, 5 an
    hour, 10 a day; plus per-IP limits and a daily total (`WHATSAPP_DAILY_CODE_LIMIT`, default 2000). A new code cancels
    the previous one.
  - `POST /api/v1/auth/whatsapp/verify` `{mobile, code, purpose}`. `login` → a session (same shape as a Supabase session:
    `access_token`, `refresh_token`, `expires_at`, `user.id`, `user.phone`); the first login of a number creates a new
    account id. `verify` (needs a Google token) links the number to that account → `{mobile}`. Codes last 10 minutes
    and allow 5 tries.
  - `POST /api/v1/auth/session/refresh` `{refresh_token}` rotates the refresh token (the previous one still works for
    60 s so two tabs do not sign out; an older one ends the session as stolen). `POST /api/v1/auth/session/logout` ends
    the device's session. `GET /api/v1/auth/whatsapp/me` → the account's verified mobile.
  - Access tokens: HS256 JWTs signed with `AUTH_TOKEN_SECRET` (32+ characters; `new|old` while rotating), valid 1 hour,
    checked locally (no network call) plus "session not revoked" and "account not blocked" (cached 60 s). Supabase
    tokens (Google) are still accepted ([dependencies.py](../../backend/app/security/dependencies.py)).
  - Tables ([auth_login.py](../../backend/app/models/auth_login.py)): `auth_logins` (provider `whatsapp` + mobile →
    `auth_user_id`; `google` reserved for moving Google sign-in here), `auth_codes` (HMAC hash only, deleted after 2
    days), `auth_sessions` (SHA-256 of the refresh token only; 60 days sliding). One number per account and one account
    per number. Deleting an account removes its number and signs out every device.
  - The verified mobile (`AuthIdentity.mobile`) always comes from `auth_logins`, for WhatsApp and Google accounts alike.
  - WhatsApp-only accounts have no email: onboarding must use `wa91<number>@phone.rightconnect.app` (enforced by the
    API), and the wizard pre-fills the mobile question.
  - Browser: [rc-auth.js](../../frontend/assets/rc-auth.js) (loaded right after supabase-js on every page) keeps the
    session in `localStorage` (`rc-wa-session`), refreshes it a minute before it expires and wraps
    `supabase.createClient`, so each page's `getSession` / `onAuthStateChange` / `signOut` / `refreshSession` also see
    WhatsApp sessions. Google sign-in on the same device replaces a WhatsApp session. The dialog is
    [wa-signin.js](../../frontend/assets/wa-signin.js) (`RCWhatsApp.signIn(client)`, `RCWhatsApp.verify(client)`).
  - The button shows when `GET /auth/provider-config` returns `whatsapp_signin: true` (secret + WhatsApp settings set).
    Code: [server_tokens.py](../../backend/app/features/auth/server_tokens.py) (standard-library rules),
    [login_service.py](../../backend/app/features/auth/login_service.py),
    [whatsapp.py](../../backend/app/features/auth/whatsapp.py). Setup: [WHATSAPP_SETUP.md](../WHATSAPP_SETUP.md#part-3--login-codes-after-business-verification).
  - Tests: `PYTHONPATH=backend python3 -B -m unittest discover -s backend/tests -p 'test_whatsapp_signin.py' -v`;
    browser flow: `e2e/node/tests/customer/whatsapp-sign-in.spec.js`.
  - Limits for WhatsApp-only accounts while Google stays on Supabase: marketplace profile/showcase photos go to Supabase
    Storage, which needs a Supabase login, so `uploadProfileImage` asks them to use Google for photos (RightOffers posters,
    menus and covers upload through the API and work). Admin-added shops are claimed by Google email only. Razorpay
    checkout is pre-filled with the verified mobile.
  - Next: move Google sign-in to the server the same way (`auth_logins` provider `google`, keeping existing account ids).
- `GET /api/v1/auth/identities` — lists all identities (customer, personal expert profile, admin/staff companies) for one auth user.
- `POST /api/v1/auth/identities/expert` — add an expert profile to an already-onboarded account.
- `POST /api/v1/auth/identities/companies` — register a new company; caller becomes first admin.
- `POST /api/v1/auth/identities/companies/domain-otp/send` and `.../verify` — 6-digit email OTP (10 min TTL, 5 attempts, SHA-256 hashed) to prove control of company email domain; sets `organizations.email_domain_verified`.
- `POST /api/v1/auth/interests` / `DELETE /api/v1/auth/interests` — manage customer interest tags.
- Data model: [user.py](../../backend/app/models/user.py), [organization_member.py](../../backend/app/models/organization_member.py), [email_verification.py](../../backend/app/models/email_verification.py).
- Frontend: [auth.html](../../frontend/pages/auth.html) — role picker, Google button, role-specific detail forms, "pending verification" success screen.

## Not Done / To Do

- WhatsApp sign-in needs the Meta setup in [WHATSAPP_SETUP.md](../WHATSAPP_SETUP.md); until then only Google shows.
- Linking a Google login and a WhatsApp login of the same person into one account is not supported.
  - `POST /auth/send-otp { phone }`
  - `POST /auth/verify-otp { phone, code }`
- No account editing: `PATCH /auth/me` to update `full_name`, `phone`, `email` does not exist.
- No password/email recovery flow (relies entirely on Supabase, not verified end-to-end in this repo).
- No onboarding welcome email.
- Session persistence relies on Supabase's refresh token; **Time-box user sessions** must stay disabled in the Supabase dashboard so users aren't forced to re-verify with Google repeatedly (see [backend/README.md](../../backend/README.md)).
