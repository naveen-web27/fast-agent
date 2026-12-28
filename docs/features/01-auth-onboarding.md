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
- **Continue with WhatsApp** (December 2026): Supabase phone sign-in (`signInWithOtp({ phone, options: { channel: 'whatsapp' } })`);
  Supabase's **Send SMS hook** calls `POST /api/v1/auth/hooks/send-sms` (Standard Webhooks signature, `SUPABASE_SMS_HOOK_SECRET`),
  which sends the 6-digit code through the WhatsApp Cloud API as an authentication template from a dedicated number
  ([whatsapp.py](../../backend/app/features/auth/whatsapp.py), [whatsapp_otp.py](../../backend/app/features/auth/whatsapp_otp.py)).
  Indian mobiles (+91) only. The dialog is shared by every page: [wa-signin.js](../../frontend/assets/wa-signin.js)
  (`RCWhatsApp.signIn(client)`; `RCWhatsApp.verify(client)` lets a Google user add and verify their number through
  Supabase's phone change). The button shows only when `GET /auth/provider-config` returns `whatsapp_signin: true`.
  The API reads the verified number from Supabase (`phone` + `phone_confirmed_at`) as `AuthIdentity.mobile`
  ([dependencies.py](../../backend/app/security/dependencies.py)). WhatsApp-only accounts have no email, so onboarding
  stores `wa91<number>@phone.rightconnect.app` (unique, not deliverable) and pre-fills the mobile question.
  A Google account and a WhatsApp account with the same person are separate logins; a number already used by a
  WhatsApp login cannot be added to a Google account. Setup: [DEPLOYMENT.md](../DEPLOYMENT.md#3-third-party-settings).
  Tests: `PYTHONPATH=backend python3 -B -m unittest discover -s backend/tests -p 'test_whatsapp_signin.py' -v`.
- `GET /api/v1/auth/identities` — lists all identities (customer, personal expert profile, admin/staff companies) for one auth user.
- `POST /api/v1/auth/identities/expert` — add an expert profile to an already-onboarded account.
- `POST /api/v1/auth/identities/companies` — register a new company; caller becomes first admin.
- `POST /api/v1/auth/identities/companies/domain-otp/send` and `.../verify` — 6-digit email OTP (10 min TTL, 5 attempts, SHA-256 hashed) to prove control of company email domain; sets `organizations.email_domain_verified`.
- `POST /api/v1/auth/interests` / `DELETE /api/v1/auth/interests` — manage customer interest tags.
- Data model: [user.py](../../backend/app/models/user.py), [organization_member.py](../../backend/app/models/organization_member.py), [email_verification.py](../../backend/app/models/email_verification.py).
- Frontend: [auth.html](../../frontend/pages/auth.html) — role picker, Google button, role-specific detail forms, "pending verification" success screen.

## Not Done / To Do

- WhatsApp sign-in needs the Meta setup in [DEPLOYMENT.md](../DEPLOYMENT.md#3-third-party-settings); until then only Google shows.
- Linking a Google login and a WhatsApp login of the same person into one account is not supported.
  - `POST /auth/send-otp { phone }`
  - `POST /auth/verify-otp { phone, code }`
- No account editing: `PATCH /auth/me` to update `full_name`, `phone`, `email` does not exist.
- No password/email recovery flow (relies entirely on Supabase, not verified end-to-end in this repo).
- No onboarding welcome email.
- Session persistence relies on Supabase's refresh token; **Time-box user sessions** must stay disabled in the Supabase dashboard so users aren't forced to re-verify with Google repeatedly (see [backend/README.md](../../backend/README.md)).
